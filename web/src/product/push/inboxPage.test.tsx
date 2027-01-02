/// <reference types="bun" />
/**
 * A notice in «Avisos» (UX-517): the mark of how what it tells ended, its words, the dot while it is new, and the page it opens. And a match with
 * everything that was told of it (UX-594): how it stands, and under it each thing with its minute or its hour.
 */
import { afterEach, beforeEach, describe, expect, test } from "bun:test";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import type { InboxItem, InboxMatch } from "@/lib/api/v1/types_inbox";
import { setLocale } from "@/lib/i18n";
import { setTimeZone } from "@/lib/time";
import { MatchNotices, Notice } from "./InboxPage";

beforeEach(() => {
  setLocale("es");
  setTimeZone("America/Bogota");
});
afterEach(() => setTimeZone("UTC"));

async function draw(node: ReactNode): Promise<string> {
  const router = createRouter({
    routeTree: createRootRoute({ component: () => <ul>{node}</ul> }),
    history: createMemoryHistory({ initialEntries: ["/inbox"] }),
  });
  await router.load();
  return renderToStaticMarkup(<RouterProvider router={router} />);
}

const item = (patch: Partial<InboxItem> = {}): InboxItem => ({
  id: 1,
  category: "result",
  title: "Ganado · Más de 2,5 goles",
  body: "Nacional 3–1 Junior.",
  outcome: "WIN",
  url: "/my-picks#parlay-12",
  at: new Date(Date.now() - 2 * 3_600_000).toISOString(),
  read: false,
  match_id: null,
  moment: null,
  line: null,
  ...patch,
});
const words = (html: string) =>
  html
    .replace(/<[^>]+>/g, " ")
    .replace(/&#x27;/g, "'")
    .replace(/[\s\u00a0]+/g, " ")
    .trim();

describe("a notice in the list", () => {
  test("a result wears its mark and opens its own parlay; new, a dot that says so", async () => {
    const html = await draw(<Notice item={item()} isNew />);
    expect(html).toContain('data-outcome="WIN"');
    expect(html).toContain('href="/my-picks#parlay-12"');
    expect(html).toContain("bg-positive");
    // when it came, by the hour of the day this test runs at: «hace 2 h», or its hour
    expect(words(html)).toMatch(/^Ganado · Más de 2,5 goles .+ nuevo Nacional 3–1 Junior\.$/);
    // what kind of notice it is, said by its drawing and its title: never a line more
    expect(words(html)).not.toContain("Resultado");
  });

  test("a loss is not drawn as a win, and a read one has no dot", async () => {
    const html = await draw(
      <Notice
        item={item({ title: "Perdido · Tu parlay «Domingo»", outcome: "LOSS" })}
        isNew={false}
      />,
    );
    expect(html).toContain('data-new="false"');
    expect(html).not.toContain("bg-positive");
    expect(html).toContain("text-negative");
    expect(words(html)).not.toContain("nuevo");
  });

  test("the other kinds, and a result from an API of before, wear the icon of their kind", async () => {
    const { outcome: _, ...old } = item();
    for (const n of [old, item({ category: "digest", outcome: null })]) {
      const html = await draw(<Notice item={n} isNew={false} />);
      expect(html).not.toContain("data-outcome");
      expect(html).toContain("bg-elevated");
    }
  });
});

describe("a match with everything that was told of it", () => {
  const match = (patch: Partial<InboxMatch> = {}): InboxMatch => ({
    fixture_id: 77,
    home: { id: 1, name: "Junior", logo_url: null, is_national: false },
    away: { id: 2, name: "Nacional", logo_url: null, is_national: false },
    status_group: "live",
    status_short: "2H",
    kickoff_at: "2026-12-30T20:20:00Z",
    goals_home: 2,
    goals_away: 0,
    ...patch,
  });
  const told = [
    item({
      id: 3,
      category: "goals",
      match_id: 77,
      moment: "61'",
      line: "Gol de Junior: José Enamorado",
    }),
    item({
      id: 2,
      category: "goals",
      match_id: 77,
      moment: "23'",
      line: "Gol de Junior: Guillermo Paiva",
    }),
    item({
      id: 1,
      category: "lineup",
      match_id: 77,
      line: "Ya hay alineaciones",
      at: "2026-12-30T19:21:00Z",
    }),
  ];
  const draw77 = (patch: Partial<InboxMatch> = {}, isNew = true) =>
    draw(<MatchNotices match={match(patch)} items={told} isNew={isNew} />);

  test("how it stands, each thing with its minute, or its hour before it began, and the way to the match", async () => {
    const html = await draw77();
    expect(words(html)).toBe(
      "Junior 2–0 Nacional En juego nuevo 61' Gol de Junior: José Enamorado 23' Gol de Junior: Guillermo Paiva " +
        "14:21 Ya hay alineaciones Ver el partido",
    );
    expect(html).toContain('href="/matches/77"');
    expect(html.match(/data-testid="inbox-line"/g)?.length).toBe(3);
  });

  test("over, to come or put off: its own words, and no score before it is played", async () => {
    expect(words(await draw77({ status_group: "finished" }, false))).toStartWith(
      "Junior 2–0 Nacional Terminó 61'",
    );
    const to_come = { status_group: "scheduled", goals_home: null, goals_away: null };
    expect(words(await draw77(to_come, false))).toStartWith("Junior – Nacional ");
    expect(words(await draw77({ ...to_come, status_group: "postponed" }, false))).toStartWith(
      "Junior – Nacional Aplazado 61'",
    );
  });
});
