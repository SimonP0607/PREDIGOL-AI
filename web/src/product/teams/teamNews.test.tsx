/// <reference types="bun" />
/**
 * «Noticias» of a team (UX-511): only its own, never the rival's, by match and in the order the feed gives them; each player once; who
 * plays in one list and then the rest; the rumours folded, unless they are all there is; a way to the match's own Noticias.
 */
import { beforeEach, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import {
  RouterProvider,
  createMemoryHistory,
  createRootRoute,
  createRouter,
} from "@tanstack/react-router";
import type { NewsStatus, TodayNewsItem } from "@/lib/api/v1/types_news";
import { setLocale } from "@/lib/i18n";
import { setTimeZone } from "@/lib/time";
import { TeamNewsView, teamNewsByMatch } from "./TeamNewsTab";

const AT = "2026-12-26T05:10:00Z";
const NOW = Date.parse("2026-12-26T08:00:00Z");

function item(
  id: string,
  over: {
    fixture?: number;
    side?: "home" | "away";
    player?: string | null;
    status?: NewsStatus;
    text?: string;
    assertion?: "out" | "doubtful" | "available" | "starts" | "info";
  } = {},
): TodayNewsItem {
  const side = over.side ?? "home";
  return {
    match: {
      fixture_id: over.fixture ?? 7900,
      kickoff_at: "2026-12-27T17:30:00Z",
      status_group: "scheduled",
      home: "Atlético Cordillera",
      away: "Real Altiplano",
      competition: "Liga Andina",
    },
    item: {
      id,
      kind: "injury",
      status: over.status ?? "PROBABLE",
      relevance: "medium",
      team: { id: side === "home" ? 1 : 2, name: side, side },
      player: over.player === undefined ? "J. Ramírez" : over.player,
      claims: [
        {
          text: over.text ?? `Resumen de ${id}.`,
          lang: "es",
          assertion: over.assertion ?? "out",
          sources: [
            {
              name: "Diario Ejemplo",
              tier: "media",
              url: "https://example.com/a",
              published_at: AT,
              published_day_only: false,
            },
          ],
        },
      ],
      published_at: AT,
      published_day_only: false,
      seen_at: AT,
    },
  } as TodayNewsItem;
}

async function draw(items: readonly TodayNewsItem[]): Promise<string> {
  const router = createRouter({
    routeTree: createRootRoute({
      component: () => <TeamNewsView items={items} teamId={1} now={NOW} />,
    }),
    history: createMemoryHistory({ initialEntries: ["/teams/1"] }),
  });
  await router.load();
  return renderToStaticMarkup(<RouterProvider router={router} />);
}

beforeEach(() => {
  setLocale("es");
  setTimeZone("America/Bogota");
});

describe("which news are the team's", () => {
  test("its own and not the rival's, by match, in the feed's order", () => {
    const groups = teamNewsByMatch(
      [
        item("a", { player: "J. Ramírez" }),
        item("b", { side: "away", player: "L. Ortega" }),
        item("c", { fixture: 7950, player: "M. Duarte" }),
        item("d", { player: "P. Solano" }),
      ],
      1,
    );
    expect(groups.map((g) => [g.match.fixture_id, g.items.map((e) => e.item.id)])).toEqual([
      [7900, ["a", "d"]],
      [7950, ["c"]],
    ]);
    expect(teamNewsByMatch([], 1)).toEqual([]);
  });

  test("a player told twice in the same match is there once", () => {
    const [group] = teamNewsByMatch(
      [item("a", { player: "J. Ramírez" }), item("b", { player: "J. Ramírez" })],
      1,
    );
    expect(group?.items).toHaveLength(1);
  });
});

describe("the tab", () => {
  test("each match with its competition, its hour here and a way to its Noticias; who misses it", async () => {
    const out = await draw([item("a"), item("b", { side: "away", player: "L. Ortega" })]);
    expect(out.match(/data-testid="team-news-match"/g)).toHaveLength(1);
    expect(out).toContain('href="/matches/7900#news"');
    expect(out).toContain("Liga Andina");
    expect(out).toContain("12:30");
    expect(out).toContain("J. Ramírez");
    expect(out).not.toContain("L. Ortega");
    expect(out).not.toContain('data-testid="team-news-rumours"');
  });

  test("the rumours are folded under the rest, and open when there is nothing else", async () => {
    const both = await draw([
      item("a"),
      item("r", { status: "RUMOR", player: "M. Duarte", assertion: "doubtful" }),
    ]);
    expect(both).toContain('data-testid="team-news-rumours"');
    expect(both).not.toMatch(/<details[^>]* open[^>]*data-testid="team-news-rumours"/);
    expect(both.indexOf("J. Ramírez")).toBeLessThan(both.indexOf("team-news-rumours"));
    const alone = await draw([
      item("r", { status: "RUMOR", player: "M. Duarte", assertion: "doubtful" }),
    ]);
    expect(alone).toMatch(/<details[^>]*open=""[^>]*data-testid="team-news-rumours"/);
  });
});
