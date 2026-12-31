import { describe, expect, test } from "bun:test";
import type { PlayerMatch, PlayerSeason } from "@/lib/api/v1/types_center";
import { squadGroups } from "./model";
import {
  formPoints,
  formSummary,
  heightLabel,
  latestSeasonRows,
  moves,
  playedMatches,
  ratingOf,
  feeLabel,
  transferType,
  trophyPlace,
  trophyRows,
} from "./playerModel";
import { parsePlayerTab, positionKey } from "./playerTabs";

function m(
  id: number,
  day: string,
  minutes: number | null,
  extra: Partial<PlayerMatch> = {},
): PlayerMatch {
  return {
    fixture_id: id,
    kickoff_at: `2026-11-${day}T20:00:00Z`,
    competition: "Liga",
    team: "Cordillera",
    opponent: `Rival ${id}`,
    minutes,
    rating: null,
    goals: null,
    assists: null,
    substitute: false,
    ...extra,
  };
}

function s(season: number, competition: string, minutes: number | null, apps = 10): PlayerSeason {
  return {
    competition,
    season,
    team: "Cordillera",
    apps,
    starts: apps,
    minutes,
    goals: 1,
    assists: 0,
    yellow_cards: 0,
    red_cards: 0,
    avg_rating: "7.1",
  };
}

describe("player profile tabs (UX-327)", () => {
  test("a tab that is not one of the four opens Resumen", () => {
    expect(parsePlayerTab("matches")).toBe("matches");
    expect(parsePlayerTab("career")).toBe("career");
    expect(parsePlayerTab("squad")).toBe("summary");
    expect(parsePlayerTab(undefined)).toBe("summary");
  });
});

describe("positions: the provider's word or letter read the same", () => {
  test("letters of a line-up and words of a profile", () => {
    expect(positionKey("F")).toBe("Attacker");
    expect(positionKey("g")).toBe("Goalkeeper");
    expect(positionKey("D")).toBe("Defender");
    expect(positionKey("M")).toBe("Midfielder");
    expect(positionKey("Attacker")).toBe("Attacker");
    expect(positionKey("midfielder")).toBe("Midfielder");
    expect(positionKey("Forward")).toBe("Attacker");
  });

  test("anything else is not guessed", () => {
    expect(positionKey("Coach")).toBeNull();
    expect(positionKey("")).toBeNull();
    expect(positionKey(null)).toBeNull();
  });

  test("a squad given with letters no longer falls into «Otros»", () => {
    const p = (id: number, position: string | null, minutes: number) =>
      ({ id, name: `P${id}`, position, minutes }) as never;
    const g = squadGroups([p(1, "F", 90), p(2, "G", 900), p(3, "Attacker", 500), p(4, null, 1)]);
    expect(g.map((x) => [x.group, x.players.map((y: { id: number }) => y.id)])).toEqual([
      ["Goalkeeper", [2]],
      ["Attacker", [3, 1]],
      ["Other", [4]],
    ]);
  });
});

describe("height", () => {
  test("in metres, with the reader's decimal sign", () => {
    expect(heightLabel(182, "es")).toBe("1,82 m");
    expect(heightLabel(182, "en")).toBe("1.82 m");
    expect(heightLabel(190, "es")).toBe("1,90 m");
  });

  test("missing or impossible: nothing", () => {
    expect(heightLabel(null, "es")).toBeNull();
    expect(heightLabel(0, "es")).toBeNull();
    expect(heightLabel(18, "es")).toBeNull();
  });
});

describe("season figures", () => {
  test("the newest season only, most minutes first", () => {
    const rows = latestSeasonRows([
      s(2025, "Liga", 2000),
      s(2026, "Copa", 214, 4),
      s(2026, "Liga", 1512, 19),
    ]);
    expect(rows.map((r) => `${r.season} ${r.competition}`)).toEqual(["2026 Liga", "2026 Copa"]);
  });

  test("without how many matches he played, most goals first (UX-385)", () => {
    const unknown = (competition: string, goals: number) => ({
      ...s(2026, competition, 0, 0),
      apps: null,
      starts: null,
      minutes: null,
      goals,
    });
    expect(
      latestSeasonRows([unknown("Copa", 1), unknown("Liga", 17)]).map((r) => r.competition),
    ).toEqual(["Liga", "Copa"]);
  });

  test("the season he is in, not the highest number: a cup of next year is played this one (UX-502)", () => {
    const rows = latestSeasonRows([
      { ...s(2027, "Clasificación a la Copa Africana", 336, 3), national: true, current: true },
      { ...s(2026, "Champions", 486, 3), current: true },
      { ...s(2026, "Premier League", 1195, 9), current: true },
      { ...s(2025, "Bundesliga", 1037, 8), current: false },
    ]);
    expect(rows.map((r) => `${r.season} ${r.competition}`)).toEqual([
      "2026 Premier League",
      "2026 Champions",
      "2027 Clasificación a la Copa Africana",
    ]);
  });

  test("his club before his country: the qualifiers of a World Cup last three years (UX-502)", () => {
    const rows = latestSeasonRows([
      { ...s(2026, "Clasificación al Mundial", 1333, 1), national: true, current: true },
      { ...s(2026, "Premier League", 870, 4), current: true },
    ]);
    expect(rows.map((r) => r.competition)).toEqual(["Premier League", "Clasificación al Mundial"]);
  });

  test("no rows, nothing to choose", () => {
    expect(latestSeasonRows([])).toEqual([]);
  });
});

describe("form and matches", () => {
  const matches = [
    m(1, "03", 77, { goals: 1 }),
    m(2, "18", 90),
    m(3, "11", 24, { substitute: true }),
    m(4, "15", 82, { goals: 1 }),
    m(5, "07", 90),
    m(6, "20", null, { substitute: true }),
    m(7, "21", 0, { substitute: true }),
  ];

  test("only the matches he played, newest first; also the one nobody wrote his minutes of (UX-385)", () => {
    expect(playedMatches(matches).map((x) => x.fixture_id)).toEqual([6, 2, 4, 3, 5, 1]);
  });

  test("the last n, oldest first, with the bench marked", () => {
    const pts = formPoints(matches, 3);
    expect(pts.map((p) => p.fixtureId)).toEqual([4, 2, 6]);
    expect(pts.map((p) => p.bench)).toEqual([false, false, true]);
    expect(pts.map((p) => p.minutes)).toEqual([82, 90, null]);
  });

  test("the line under the title adds them up", () => {
    expect(formSummary(formPoints(matches, 10))).toEqual({
      played: 6,
      starts: 4,
      minutes: 363,
      goals: 2,
    });
  });
});

describe("the provider's words", () => {
  test("a rating of 0 is «not rated»", () => {
    expect(ratingOf("7.4")).toBe(7.4);
    expect(ratingOf("0")).toBeNull();
    expect(ratingOf(null)).toBeNull();
  });

  test("transfer kinds are translated; a fee stays; other English is left out", () => {
    expect(transferType("Loan")).toBe("loan");
    expect(transferType("Free")).toBe("free");
    expect(transferType("Back from Loan")).toBe("backFromLoan");
    expect(transferType("€ 3.5M")).toBe("fee");
    expect(transferType("N/A")).toBeNull();
    expect(transferType("Transfer")).toBeNull();
  });

  test("a fee is written as the reader writes it (UX-612)", () => {
    expect(feeLabel("€ 3.5M", "es")).toBe("3,5\u00a0M\u00a0€");
    expect(feeLabel("€ 222M", "es")).toBe("222\u00a0M\u00a0€");
    expect(feeLabel("€ 800K", "es")).toBe("800\u00a0mil\u00a0€");
    expect(feeLabel("€ 3.5M", "en")).toBe("€3.5M");
    expect(feeLabel("$ 2M", "es")).toBe("$ 2M");
  });

  test("a move written twice within a month is one; a loan of the next season is another (UX-558)", () => {
    const row = (transfer_date: string | null, type: string | null, to = "Terengganu") => ({
      transfer_date,
      type,
      team_in: to,
      team_out: "Gangneung City",
    });
    expect(moves([row("2025-07-05", "Free agent"), row("2025-07-04", "Free agent")])).toEqual([
      row("2025-07-04", "Free agent"),
    ]);
    // the day it was first written, with what is known of it
    expect(moves([row("2025-07-20", "€ 3.5M"), row("2025-07-04", "N/A")])).toEqual([
      row("2025-07-04", "€ 3.5M"),
    ]);
    const two = [row("2025-07-04", "Loan"), row("2024-07-01", "Loan")];
    expect(moves(two)).toEqual(two);
    const others = [
      row("2025-07-05", "Free"),
      row("2025-07-04", "Free", "Selangor"),
      row(null, null),
    ];
    expect(moves(others)).toEqual(others);
  });

  test("honours: winner and runner-up only", () => {
    expect(trophyPlace("Winner")).toBe("winner");
    expect(trophyPlace("2nd Place")).toBe("second");
    expect(trophyPlace("3rd Place")).toBeNull();
  });

  test("the honours: the newest first, what he won before what he lost, and no year at the end", () => {
    const h = (league: string | null, season: string | null, place = "Winner") => ({
      league,
      country: null,
      season,
      place,
    });
    const rows = trophyRows([
      h("Liga", "2018/2019"),
      h("Copa", null),
      h("Supercopa", "2024", "2nd Place"),
      h("Nations League", "2022/2024"),
      h("Euro", "2024 Germany"),
      h(null, "2025"),
      h("Liga", "2025/2026", "2nd Place"),
    ]);
    expect(rows.map((x) => `${x.league} ${x.season}`)).toEqual([
      "Liga 2025/2026",
      "Nations League 2022/2024",
      "Euro 2024 Germany",
      "Supercopa 2024",
      "Liga 2018/2019",
      "Copa null",
    ]);
  });
});
