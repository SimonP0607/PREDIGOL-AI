/** UX-629: who won the last final of a competition, with the real ones of December 2026. */
import { afterEach, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import type { TeamRef } from "@/lib/api/v1/types";
import type { Champion } from "@/lib/api/v1/types_champion";
import type { RecapMatch } from "@/lib/api/v1/types_round_recap";
import { setLocale } from "@/lib/i18n";
import { ChampionBlock } from "./ChampionBlock";
import { tournamentOf, wayOf } from "./championModel";

const team = (id: number, name: string): TeamRef => ({
  id,
  name,
  provider_team_id: id,
  logo_url: null,
});
const SANTA_FE = team(1139, "Santa Fe");
const BUCARAMANGA = team(1131, "Bucaramanga");

function match(
  id: number,
  kickoff_at: string,
  home: TeamRef,
  away: TeamRef,
  [a, b]: [number, number],
  shares: [number, number, number] | null,
  extra: Partial<RecapMatch["score"]> = {},
): RecapMatch {
  return {
    id,
    kickoff_at,
    home,
    away,
    score: {
      home: a,
      away: b,
      et_home: null,
      et_away: null,
      pen_home: null,
      pen_away: null,
      outcome_1x2: a > b ? "Home" : a < b ? "Away" : "Draw",
      ...extra,
    },
    forecast: shares && {
      home: shares[0],
      draw: shares[1],
      away: shares[2],
      calibration: "CALIBRATED",
      known_at: kickoff_at,
    },
  } as unknown as RecapMatch;
}

/** The Clausura 2026 of Colombia: 0-2 at home, 3-1 away and 4-3 on penalties. */
function clausura(over: Partial<Champion> = {}): Champion {
  return {
    version: "champion-v1",
    competition: { id: 49, name: "Primera A", country: "Colombia" },
    season: 2026,
    round: "Clausura - Final",
    champion: SANTA_FE,
    runner_up: BUCARAMANGA,
    decided_by: "penalties",
    goals: { champion: 3, runner_up: 3 },
    shootout: { champion: 4, runner_up: 3 },
    matches: [
      match(1, "2026-12-13T20:00:00Z", SANTA_FE, BUCARAMANGA, [0, 2], [0.49, 0.3, 0.21]),
      match(2, "2026-12-16T20:00:00Z", BUCARAMANGA, SANTA_FE, [1, 3], [0.44, 0.28, 0.28], {
        pen_home: 3,
        pen_away: 4,
      }),
    ],
    next: null,
    ...over,
  };
}

async function html(told: Champion, last = true): Promise<string> {
  const router = createRouter({
    routeTree: createRootRoute({
      component: () => <ChampionBlock told={told} last={last} onMatches={() => {}} />,
    }),
    history: createMemoryHistory({ initialEntries: ["/competitions/49"] }),
  });
  await router.load();
  return renderToStaticMarkup(<RouterProvider router={router} />);
}
const text = (markup: string) => {
  let out = "";
  new HTMLRewriter()
    .on("*", {
      text(t) {
        out += t.text;
        if (t.lastInTextNode) out += " ";
      },
    })
    .transform(markup);
  return out.replaceAll("&nbsp;", " ").replace(/\s+/g, " ");
};

afterEach(() => setLocale("es"));

describe("how it was won", () => {
  const one = [clausura().matches[0]] as RecapMatch[];
  const ways: Array<[string, Partial<Champion>, string, string]> = [
    [
      "the two legs and the penalties",
      {},
      "Le ganó la final a Bucaramanga en penaltis, 4-3, después de un 3-3 en el global.",
      "Beat Bucaramanga in the final on penalties, 4-3, after a 3-3 draw on aggregate.",
    ],
    [
      "the two legs added up",
      { decided_by: "aggregate", goals: { champion: 3, runner_up: 1 }, shootout: null },
      "Le ganó la final a Bucaramanga, 3-1 en el global.",
      "Beat Bucaramanga 3-1 on aggregate in the final.",
    ],
    [
      "away goals",
      { decided_by: "away_goals", goals: { champion: 2, runner_up: 2 }, shootout: null },
      "Le ganó la final a Bucaramanga por gol de visitante, después de un 2-2 en el global.",
      "Beat Bucaramanga in the final on away goals, after a 2-2 draw on aggregate.",
    ],
    [
      "one match",
      {
        decided_by: "normal_time",
        goals: { champion: 2, runner_up: 0 },
        shootout: null,
        matches: one,
      },
      "Le ganó la final a Bucaramanga, 2-0.",
      "Beat Bucaramanga 2-0 in the final.",
    ],
    [
      "one match and its extra time",
      {
        decided_by: "extra_time",
        goals: { champion: 2, runner_up: 1 },
        shootout: null,
        matches: one,
      },
      "Le ganó la final a Bucaramanga tras el tiempo extra, 2-1.",
      "Beat Bucaramanga 2-1 in the final after extra time.",
    ],
    [
      "one match and the penalties",
      {
        decided_by: "penalties",
        goals: { champion: 0, runner_up: 0 },
        shootout: { champion: 4, runner_up: 2 },
        matches: one,
      },
      "Le ganó la final a Bucaramanga en penaltis, 4-2, después de un 0-0.",
      "Beat Bucaramanga in the final on penalties, 4-2, after a 0-0 draw.",
    ],
    [
      "a series, or a title given at a desk: no score is made up",
      { decided_by: "series", goals: null, shootout: null },
      "Le ganó la final a Bucaramanga.",
      "Beat Bucaramanga in the final.",
    ],
  ];
  for (const [name, over, es, en] of ways)
    test(name, async () => {
      expect(text(await html(clausura(over)))).toContain(es);
      setLocale("en");
      expect(text(await html(clausura(over)))).toContain(en);
    });

  test("penalties nobody wrote down are not told with an empty score", () => {
    expect(wayOf(clausura({ shootout: null })).key).toBe("plain");
  });
});

describe("the card", () => {
  test("the tournament it is the title of, the club and its two matches with what was said", async () => {
    const page = await html(clausura());
    const words = text(page);
    expect(words).toContain("Campeón · Clausura 2026 Santa Fe");
    expect(words).toContain("Ida · 13 dic");
    expect(words).toContain("Vuelta · 16 dic");
    expect(words).toContain("Dijimos Santa Fe, 49 %");
    expect(words).toContain("Dijimos Bucaramanga, 44 %");
    expect(page.match(/data-hit="false"/g)).toHaveLength(2);
    for (const way of ["/teams/1139", "/matches/1", "/matches/2"])
      expect(page).toContain(`href="${way}"`);
  });

  test("a final of the season says the season, and one that went on says its score is the one of the ninety", async () => {
    const words = text(
      await html(
        clausura({
          round: "Final",
          decided_by: "extra_time",
          goals: { champion: 2, runner_up: 1 },
          shootout: null,
          matches: [
            match(3, "2026-12-13T20:00:00Z", SANTA_FE, BUCARAMANGA, [1, 1], null, {
              et_home: 1,
              et_away: 0,
            }),
          ],
        }),
      ),
    );
    expect(words).toContain("Campeón · Temporada 2026 Santa Fe");
    expect(words).toContain("13 dic · marcador a los 90 minutos");
    expect(words).not.toContain("Ida");
    expect(tournamentOf("Final")).toBeNull();
    expect(tournamentOf("Apertura - Final")).toBe("Apertura");
  });

  test("what comes next is said once: by the match day under it when there is one", async () => {
    const next = {
      round: "Apertura - 1",
      matchday: 1,
      first_at: "2027-01-16T20:00:00Z",
      matches: 10,
    };
    expect(text(await html(clausura({ next })))).toContain("Sigue Apertura · Fecha 1");
    expect(text(await html(clausura({ next }), false))).not.toContain("Sigue");
    expect(text(await html(clausura()))).not.toContain("Sigue");
  });
});
