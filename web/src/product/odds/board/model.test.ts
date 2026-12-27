/// <reference types="bun" />
/**
 * Cuotas as a reader sees it (UX-514): the markets of a day joined match by match, the leagues in the order of Partidos, the hours, what a
 * search and the filters leave, and the prices above their fair one - never one that is late nor one too far above to be trusted.
 */
import { describe, expect, test } from "bun:test";
import type { FollowSet } from "@/product/favorites/follow";
import { BOOKMAKERS, COMPETITIONS, FAKE_NOW, fakeRows, MARKETS } from "../data/fake";
import type { OddsBoardPage, OddsMarketInfo } from "../data/model";
import {
  aboveFair,
  byHour,
  byLeague,
  filterLines,
  joinDay,
  MAIN_MARKETS,
  mainOf,
  openHours,
  payingBookmakers,
  type OddsLine,
} from "./model";
import { DEFAULT_ODDS_STATE, NO_FILTERS, withMarket } from "./state";

const market = (key: string): OddsMarketInfo =>
  Object.values(MARKETS)
    .flat()
    .find((m) => m.key === key)!;

const page = (key: string, line = "main"): OddsBoardPage => ({
  market: market(key),
  period: "FT",
  rows: fakeRows(key, "FT", line),
  total: 5,
  next_cursor: null,
  competitions: COMPETITIONS,
  bookmakers: BOOKMAKERS,
  generated_at: new Date(FAKE_NOW).toISOString(),
});

const KEYS = MAIN_MARKETS.map((m) => m.key);
const day = joinDay(
  MAIN_MARKETS.map((m) => ({
    key: m.key,
    pages: [page(m.key, m.line)],
    selections: m.selections,
  })),
);
const ids = (lines: readonly OddsLine[]) => lines.map((l) => l.id);
const follow = (o: Partial<FollowSet>): FollowSet => ({
  teams: new Set(),
  leagues: new Map(),
  playerTeams: new Map(),
  suggested: false,
  ...o,
});

describe("the market on show", () => {
  test("the page as it opens is who wins; the goals are the main ones at 2.5; anything else is another market", () => {
    expect(mainOf(DEFAULT_ODDS_STATE)).toBe("result.1x2");
    expect(mainOf(withMarket(DEFAULT_ODDS_STATE, "goals.total", { line: "2.5" }))).toBe(
      "goals.total",
    );
    expect(mainOf(withMarket(DEFAULT_ODDS_STATE, "goals.total", { line: "3.5" }))).toBeNull();
    expect(mainOf(withMarket(DEFAULT_ODDS_STATE, "goals.btts"))).toBe("goals.btts");
    expect(mainOf(withMarket(DEFAULT_ODDS_STATE, "result.1x2", { period: "1H" }))).toBeNull();
    expect(mainOf(withMarket(DEFAULT_ODDS_STATE, "corners.total"))).toBeNull();
  });
});

describe("the day", () => {
  test("a match once, with its prices in the order of the columns; a price nobody has is a hole, not another selection", () => {
    expect(new Set(ids(day.lines)).size).toBe(day.lines.length);
    const line = day.lines.find((l) => l.id === 7820)!;
    expect(line.cells["result.1x2"]?.prices.map((p) => p?.selection)).toEqual([
      "Home",
      "Draw",
      "Away",
    ]);
    expect(line.cells["goals.btts"]?.prices.map((p) => p?.selection)).toEqual(["Yes", "No"]);
    const x12 = page("result.1x2");
    const without = {
      ...x12,
      rows: x12.rows.map((r) => ({
        ...r,
        selections: r.selections.filter((s) => s.selection !== "Draw"),
      })),
    };
    const [first] = joinDay([
      { key: "result.1x2", pages: [without], selections: ["Home", "Draw", "Away"] },
    ]).lines;
    expect(first?.cells["result.1x2"]?.prices.map((p) => p?.selection ?? null)).toEqual([
      "Home",
      null,
      "Away",
    ]);
  });

  test("a match one of the markets does not have is still there, without a cell for it", () => {
    const all = joinDay([
      { key: "result.1x2", pages: [page("result.1x2")] },
      { key: "goals.total", pages: [page("goals.total", "4.5")] },
    ]);
    expect(all.lines).toHaveLength(5);
    expect(all.lines.filter((l) => !l.cells["goals.total"])).toHaveLength(3);
  });

  test("the newest reading is the day's; without prices there is none", () => {
    const x12 = page("result.1x2");
    const again = new Date(FAKE_NOW - 60_000).toISOString();
    const read = {
      ...x12,
      rows: x12.rows.map((r, i) => (i === 1 ? { ...r, checked_at: again } : r)),
    };
    expect(joinDay([{ key: "result.1x2", pages: [read] }]).readAt).toBe(FAKE_NOW - 60_000);
    expect(joinDay([{ key: "result.1x2", pages: undefined }])).toMatchObject({
      lines: [],
      readAt: null,
    });
  });

  test("by league, in the order of Partidos and not the alphabet's; inside, the hour", () => {
    const groups = byLeague([...day.lines].reverse(), "es");
    expect(groups.map((g) => g.competition.name)).toEqual([
      "Primera A",
      "UEFA Champions League",
      "Premier League",
      "La Liga",
    ]);
    expect(ids(groups[2]!.items)).toEqual([7819, 7822]);
  });

  test("an API older than the page does not say what places a league: they go by name", () => {
    const old = day.lines.map((l) => {
      const { provider_league_id: _n, priority_group: _g, ...competition } = l.competition;
      return { ...l, competition };
    });
    const names = byLeague(old, "es").map((g) => g.competition.name);
    expect(names).toEqual([...names].sort((a, b) => a.localeCompare(b, "es")));
  });

  test("by hour, the next ones first; the first hours open until there is enough to read", () => {
    const hours = byHour([...day.lines].reverse());
    expect(hours.flatMap((h) => ids(h.items))).toEqual([7819, 7820, 7821, 7822, 7823]);
    const many = Array.from({ length: 6 }, (_, h) => ({
      id: h,
      at: "",
      items: Array.from({ length: 4 }, () => day.lines[0]!),
    }));
    expect([...openHours(many)]).toEqual([0, 1, 2]);
  });
});

describe("what a search and the filters leave", () => {
  const left = (f: Partial<typeof NO_FILTERS>, who: FollowSet | null = null) =>
    ids(filterLines(day.lines, { ...NO_FILTERS, ...f }, who, KEYS));

  test("a team, a league or a country, in any order of words and without its accents", () => {
    expect(left({ q: "atletico nacional" })).toEqual([7821]);
    expect(left({ q: "arsenal premier" })).toEqual([7822]);
    expect(left({ q: "españa" })).toEqual([7820]);
    expect(left({ q: "zzz" })).toEqual([]);
  });

  test("a women's side by the words of the reader, though it is stored as «W» (UX-549)", () => {
    const [first, ...rest] = day.lines;
    const women = { ...first!, home: { ...first!.home, name: "Arsenal W" } };
    const found = filterLines(
      [women, ...rest],
      { ...NO_FILTERS, q: "arsenal femenino" },
      null,
      KEYS,
    );
    expect(ids(found)).toEqual([women.id]);
  });

  test("a range of prices and the bookmaker that pays the most, both of the same price", () => {
    const [first] = day.lines;
    const price = first!.cells["result.1x2"]!.prices[0]!;
    const only = {
      bookmaker: price.bookmaker_id,
      oddsMin: price.best_odds,
      oddsMax: price.best_odds,
    };
    expect(left(only)).toContain(first!.id);
    expect(left({ oddsMin: "900" })).toEqual([]);
    expect(left({ bookmaker: 999 })).toEqual([]);
  });

  test("«Solo mis equipos y ligas»: without knowing whose they are, everything", () => {
    expect(left({ mine: true }, follow({ leagues: new Map([[239, 0]]) }))).toEqual([7821]);
    expect(left({ mine: true }, null)).toHaveLength(day.lines.length);
  });
});

describe("«Pagan más de lo justo»", () => {
  const above = aboveFair(day.lines, KEYS);

  test("the furthest first, from 1 % on", () => {
    const by = above.map((a) => a.above);
    expect(by).toEqual([...by].sort((a, b) => b - a));
    expect(by.every((x) => x >= 0.01)).toBe(true);
  });

  test("never an outlier nor a price that is late", () => {
    expect(above.some((a) => a.price.outlier)).toBe(false);
    expect(above.some((a) => a.cell.row.state === "stale")).toBe(false);
    // Arsenal's home price is far above the rest: it is said in its row, not here
    const arsenal = day.lines.find((l) => l.id === 7822)!.cells["result.1x2"]!.prices[0]!;
    expect(arsenal.outlier).toBe(true);
    expect(Number(arsenal.price_edge)).toBeGreaterThan(0.01);
  });
});

test("the filter offers the bookmakers that pay the most for something, by name", () => {
  const offered = payingBookmakers(day.lines, KEYS, day.bookmakers).map((b) => b.label);
  expect(offered.length).toBeGreaterThan(1);
  expect(offered).toEqual([...offered].sort((a, b) => a.localeCompare(b)));
});
