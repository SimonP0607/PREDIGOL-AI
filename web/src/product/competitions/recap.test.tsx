/// <reference types="bun" />
/** «Así quedó la fecha» (UX-625): the match day of the Premier League of 28 to 30 December 2026, as it was, and the ones it was not. */
import { afterEach, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import {
  RouterProvider,
  createMemoryHistory,
  createRootRoute,
  createRouter,
} from "@tanstack/react-router";
import type { TeamRef } from "@/lib/api/v1/types";
import type {
  RecapLead,
  RecapMatch,
  RecapPlayer,
  RoundRecap,
} from "@/lib/api/v1/types_round_recap";
import { setLocale } from "@/lib/i18n";
import { competitionTabs, chosenTab } from "./model";
import { RecapTab, headline } from "./RecapTab";
import { dayOf, hitsOf, inOrder, kindOf, leadOf, linesOf, movesOf, toldOf } from "./recapModel";

const team = (id: number, name: string): TeamRef => ({
  id,
  name,
  provider_team_id: id,
  logo_url: null,
});

type Row = [string, string, number, number, ("home" | "draw" | "away")?, number?];
/** Hull City 0-5 Leeds, and what was said: «Leeds, 54 %». */
const REAL: Row[] = [
  ["Aston Villa", "Liverpool", 2, 5, "away", 0.39],
  ["Ipswich", "Chelsea", 0, 4, "away", 0.58],
  ["Coventry", "Brentford", 1, 3, "away", 0.55],
  ["Crystal Palace", "Bournemouth", 0, 2, "away", 0.48],
  ["Fulham", "Arsenal", 1, 2, "away", 0.62],
  ["Newcastle", "Nottingham Forest", 2, 2, "home", 0.48],
  ["Manchester United", "Sunderland", 2, 0, "home", 0.63],
  ["Everton", "Manchester City", 0, 0, "away", 0.59],
  ["Hull City", "Leeds", 0, 5, "away", 0.54],
  ["Tottenham", "Brighton", 1, 1, "away", 0.4],
];

function match([home, away, gh, ga, top, p]: Row, i: number): RecapMatch {
  const rest = p === undefined ? 0 : (1 - p) / 2;
  return {
    id: 100 + i,
    home: team(10 + i, home),
    away: team(50 + i, away),
    score: {
      home: gh,
      away: ga,
      outcome_1x2: gh > ga ? "Home" : gh < ga ? "Away" : "Draw",
    },
    forecast:
      top && p !== undefined
        ? {
            home: top === "home" ? p : rest,
            draw: top === "draw" ? p : rest,
            away: top === "away" ? p : rest,
            calibration: "CALIBRATED",
            known_at: "2026-12-28T10:00:00Z",
          }
        : null,
  } as unknown as RecapMatch;
}

const ARSENAL = team(4, "Arsenal");
const CITY = team(16, "Manchester City");
const LEAD: RecapLead = {
  leader: ARSENAL,
  points: 41,
  second: CITY,
  gap: 6,
  before: ARSENAL,
  gap_before: 4,
  stage_over: false,
  champion: false,
};

function recap(over: Partial<RoundRecap> = {}): RoundRecap {
  return {
    version: "round-recap-v1",
    competition: { id: 1, name: "Premier League", country: "England" },
    season: 2026,
    round: "Regular Season - 18",
    matchday: 18,
    first_at: "2026-12-28T15:00:00Z",
    last_at: "2026-12-30T20:00:00Z",
    matches: REAL.map(match),
    moved: 0,
    moves: [
      { team: team(13, "Aston Villa"), before: 5, after: 8 },
      { team: team(1, "Bournemouth"), before: 12, after: 10 },
      { team: team(11, "Hull City"), before: 9, after: 11 },
      { team: team(15, "Manchester United"), before: 17, after: 15 },
      { team: team(20, "Leeds"), before: 6, after: 5 },
      { team: team(9, "Brentford"), before: 7, after: 6 },
      { team: team(6, "Tottenham"), before: 11, after: 12 },
    ],
    lead: LEAD,
    eleven: null,
    next: {
      round: "Regular Season - 19",
      matchday: 19,
      first_at: "2027-01-02T15:00:00Z",
      matches: 10,
    },
    ...over,
  };
}
const said = (r: RoundRecap) => headline(r, dayOf(r.matches));
const day = (...rows: Array<[number, number]>) =>
  dayOf(rows.map(([a, b], i) => match(["A", "B", a, b], i)));

async function html(
  data: RoundRecap,
  tabs = competitionTabs(ALL),
  current = 2026,
): Promise<string> {
  const router = createRouter({
    routeTree: createRootRoute({
      component: () => <RecapTab recap={data} current={current} tabs={tabs} onTab={() => {}} />,
    }),
    history: createMemoryHistory({ initialEntries: ["/competitions/1"] }),
  });
  await router.load();
  return renderToStaticMarkup(<RouterProvider router={router} />);
}
const ALL = { recap: true, table: true, outlook: false, leaders: true, format: true };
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

describe("what it came to", () => {
  test("its goals, who won and the widest score", () => {
    const d = dayOf(recap().matches);
    expect({ ...d, biggest: d.biggest?.home.name }).toEqual({
      played: 10,
      goals: 33,
      home: 1,
      away: 6,
      draws: 3,
      biggest: "Hull City",
    });
    expect(day([1, 1], [0, 0]).biggest).toBeNull();
    expect(day([4, 0], [5, 1], [1, 0]).biggest?.id).toBe(101); // four of margin both: the one with more goals
  });

  test("seven of ten came true, five were to be expected, and the three that failed ended level", () => {
    const told = recap().matches.map(toldOf);
    expect(hitsOf(told)).toEqual({ hits: 7, count: 10, expected: 5, missedByDraw: 3 });
    expect(inOrder(told).map((x) => x.hit)).toEqual([
      ...Array.from({ length: 7 }, () => true),
      ...Array.from({ length: 3 }, () => false),
    ]);
    expect(
      inOrder(told)
        .map((x) => x.match.id)
        .slice(0, 5),
    ).toEqual([100, 101, 102, 103, 104]);
  });

  test("a match nobody forecast is told without a verdict and goes last; with two there is no count", () => {
    const told = [
      match(["A", "B", 1, 0], 0),
      ...REAL.slice(0, 2).map((r, i) => match(r, i + 1)),
    ].map(toldOf);
    expect(told.map((x) => x.hit)).toEqual([null, true, true]);
    expect(inOrder(told).map((x) => x.hit)).toEqual([true, true, null]);
    expect(hitsOf(told)).toBeNull();
  });

  test("a preliminary number is nobody's word: it does not count", () => {
    const m = match(REAL[0]!, 0);
    m.forecast = { ...m.forecast!, calibration: "UNCALIBRATED" };
    expect(toldOf(m)).toMatchObject({ said: null, hit: null });
  });
});

describe("the sentence", () => {
  test("the real one, in both languages", () => {
    expect(said(recap())).toBe(
      "Fecha de visitantes: ganaron seis de los diez, y Arsenal se escapó a seis puntos",
    );
    setLocale("en");
    expect(said(recap())).toBe(
      "A round for the visitors: they won six of the ten, and Arsenal pulled six points clear",
    );
  });

  test("what kind of match day it was", () => {
    expect(kindOf(day([1, 0], [2, 0], [3, 1], [0, 1])).key).toBe("home");
    expect(kindOf(day([0, 1], [2, 3], [3, 1], [2, 1])).key).toBe("away");
    expect(kindOf(day([1, 1], [0, 0], [3, 1], [0, 1])).key).toBe("draws");
    expect(kindOf(day([4, 1], [3, 2], [1, 3], [2, 2], [2, 1], [0, 1]))).toEqual({
      key: "goals",
      n: 22,
    });
    expect(kindOf(day([1, 0], [0, 1], [0, 0], [2, 1], [0, 1]))).toEqual({ key: "few", n: 6 });
    expect(kindOf(day([1, 0], [0, 2], [1, 1], [2, 1], [2, 1]))).toEqual({ key: "plain", n: 11 });
    // three matches make no kind
    expect(kindOf(day([0, 1], [0, 1], [0, 1])).key).toBe("plain");
  });

  test("what it did at the top of the table", () => {
    const lead = (over: Partial<RecapLead>, at = 18) => leadOf({ ...LEAD, ...over }, at);
    expect(lead({})).toEqual({ key: "away", count: 6 });
    expect(lead({ gap: 4 })).toEqual({ key: "still", count: 4 });
    expect(lead({ gap: 1 })).toEqual({ key: "near", count: 1 });
    expect(lead({ gap: 0 })).toEqual({ key: "caught", count: 0 });
    expect(lead({ before: CITY })).toEqual({ key: "new", count: 6 });
    expect(lead({}, 3)).toBeNull();
    expect(leadOf(null, 18)).toBeNull();
    expect(lead({ stage_over: true })).toEqual({ key: "ends", count: 6 });
    expect(lead({ stage_over: true, champion: true }, 2)).toEqual({ key: "champion", count: 6 });
  });

  test("each of them reads as a sentence, and none says a gender the club may not have", () => {
    const lead = (over: Partial<RecapLead>) => said(recap({ lead: { ...LEAD, ...over } }));
    expect(lead({ gap: 1, gap_before: 0 })).toEndWith(
      "y Arsenal le saca un punto a Manchester City",
    );
    expect(lead({ gap: 1 })).toEndWith("y Manchester City quedó a un punto de Arsenal");
    expect(lead({ gap: 2 })).toEndWith("y Manchester City quedó a dos puntos de Arsenal");
    expect(lead({ gap: 0 })).toEndWith("y Manchester City alcanzó a Arsenal en puntos");
    expect(lead({ gap: 15 })).toEndWith("y Arsenal se escapó a 15 puntos");
    expect(lead({ gap: 4 })).toEndWith("y Arsenal sigue en el primer lugar");
    expect(lead({ before: CITY })).toEndWith("y Arsenal pasa al primer lugar");
    expect(lead({ stage_over: true })).toBe(
      "Arsenal termina en el primer lugar. Fecha de visitantes: ganaron seis de los diez",
    );
    expect(lead({ stage_over: true, champion: true })).toStartWith("Arsenal gana el título. ");
    expect(said(recap({ lead: null }))).toBe("Fecha de visitantes: ganaron seis de los diez");
  });
});

describe("who moved, and the eleven", () => {
  test("the three that rose and the three that fell the most, in the order of the table", () => {
    const { up, down } = movesOf(recap().moves!, 3);
    expect(up.map((m) => m.team.name)).toEqual(["Leeds", "Bournemouth", "Manchester United"]);
    expect(down.map((m) => m.team.name)).toEqual(["Aston Villa", "Hull City", "Tottenham"]);
  });

  test("a pitch looked at from the goal: forwards above, and the best of each line in its middle", () => {
    const p = (id: number, position: RecapPlayer["position"], rating: number) =>
      ({ player_id: id, position, rating }) as RecapPlayer;
    const lines = linesOf([
      p(1, "Goalkeeper", 8),
      p(2, "Defender", 9),
      p(3, "Defender", 8),
      p(4, "Defender", 7),
      p(5, "Midfielder", 9),
      p(6, "Midfielder", 8),
      p(7, "Attacker", 9),
    ]);
    expect(lines.map((l) => l.map((x) => x.player_id))).toEqual([[7], [6, 5], [3, 2, 4], [1]]);
  });
});

describe("the tab", () => {
  test("it is the first one where there is a match day to tell, and nowhere else", () => {
    expect(competitionTabs(ALL)[0]).toBe("recap");
    expect(chosenTab(undefined, competitionTabs(ALL))).toBe("recap");
    expect(chosenTab("table", competitionTabs(ALL))).toBe("table");
    expect(competitionTabs({ ...ALL, recap: false })).not.toContain("recap");
  });

  test("the whole of it, with each match a way in", async () => {
    const page = await html(recap());
    const words = text(page);
    expect(words).toContain("Así quedó la fecha 18");
    expect(words).toContain("0-5");
    expect(words).toContain("Hull City – Leeds");
    expect(words).toContain("7 de 10");
    expect(words).toContain("Dijimos Leeds, 54 %");
    expect(words).toContain("Esperábamos acertar cinco.");
    expect(words).toContain("Los tres que fallamos terminaron en empate.");
    expect(words).toContain("5.º → 8.º");
    expect(words).toContain("Sigue la fecha 19");
    for (let i = 0; i < 10; i++) expect(page).toContain(`href="/matches/${100 + i}"`);
    expect(page.match(/data-hit="true"/g)).toHaveLength(7);
    expect(page.match(/data-hit="false"/g)).toHaveLength(3);
  });

  test("what is not known is not drawn", async () => {
    const bare = await html(
      recap({
        moves: null,
        lead: null,
        next: null,
        matches: REAL.map(([h, a, x, y], i) => match([h, a, x, y], i)),
      }),
    );
    for (const part of ["recap-moves", "recap-eleven", "recap-next"])
      expect(bare).not.toContain(part);
    expect(text(bare)).not.toContain("acertó PrediGol");
    expect(text(bare)).toContain("Sin pronóstico");
    expect(text(await html(recap({ moves: [] })))).toContain("Nadie cambió de puesto.");
    expect(text(await html(recap({ moved: 1 })))).toContain(
      "Queda un partido de esta fecha por jugar.",
    );
    // no table to go to: no way to it
    expect(text(await html(recap(), ["recap", "calendar"]))).not.toContain("Ver la tabla");
  });

  test("two clubs that rise to the same place are of two groups, and it says so", async () => {
    const twoGroups = [
      { team: team(1, "Bucaramanga"), before: 2, after: 1 },
      { team: team(2, "Santa Fe"), before: 2, after: 1 },
      { team: team(3, "América de Cali"), before: 1, after: 2 },
    ];
    expect(text(await html(recap({ moves: twoGroups })))).toContain("cada uno en su grupo");
    expect(text(await html(recap()))).not.toContain("cada uno en su grupo");
  });

  test("a tournament of the season says its name", async () => {
    // and its season, when the page is already of the next one (UX-628)
    const before = text(
      await html(
        recap({ round: "Clausura - Quadrangular - 6", matchday: 6 }),
        competitionTabs(ALL),
        2027,
      ),
    );
    expect(before).toContain("Temporada 2026 · Clausura · Cuadrangular · Así quedó la fecha 6");
    expect(text(await html(recap({ round: "Clausura - 11", matchday: 11 })))).toContain(
      "Clausura · Así quedó la fecha 11",
    );
  });
});
