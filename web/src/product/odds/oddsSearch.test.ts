/// <reference types="bun" />
/**
 * The URL of Cuotas (plan Cuotas, UX-069; UX-514): the page's state as short keys, numbers as numbers so the router writes `l=2.5` and
 * not `l="2.5"`, the defaults left out, only the page's keys kept, a link of the page before still on its market, and the route free of
 * the page's code.
 */
import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import {
  activeFilters,
  DEFAULT_ODDS_STATE,
  normalizeLine,
  normalizeOdds,
  parseOddsSearch,
  serializeOddsState,
  withMarket,
  type OddsState,
} from "./board/state";
import { ODDS_SEARCH_KEYS, validateOddsSearch } from "./oddsSearch";

const FULL: OddsState = {
  day: "tomorrow",
  market: "goals.total",
  period: "1H",
  line: "-0.25",
  order: "time",
  q: "Madrid",
  mine: true,
  houses: "mine",
  bookmaker: 8,
  oddsMin: "1.5",
  oddsMax: "3",
};

const url = (state: OddsState) => validateOddsSearch(serializeOddsState(state));

describe("the URL of Cuotas", () => {
  test("the page as it opens is an empty search: a link to /odds carries nothing", () => {
    expect(url(DEFAULT_ODDS_STATE)).toEqual({});
    expect(validateOddsSearch({})).toEqual({});
    expect(parseOddsSearch({})).toEqual(DEFAULT_ODDS_STATE);
  });

  test("numbers travel as numbers and words as words", () => {
    expect(url(FULL)).toEqual({
      m: "goals.total",
      p: "1H",
      l: -0.25,
      h: "tomorrow",
      sort: "time",
      q: "Madrid",
      mine: 1,
      casas: 1,
      bk: 8,
      min: 1.5,
      max: 3,
    });
  });

  test("what the router hands back is the same state", () => {
    expect(parseOddsSearch(url(FULL))).toEqual(FULL);
    const goals = withMarket(DEFAULT_ODDS_STATE, "goals.total", { line: "2.5" });
    expect(parseOddsSearch(url(goals))).toEqual(goals);
  });

  test("a search that looks like a number stays text", () => {
    expect(url({ ...DEFAULT_ODDS_STATE, q: "2026" })).toEqual({ q: "2026" });
    expect(parseOddsSearch({ q: 2026 }).q).toBe("2026");
  });

  test("a period or a line without its market says nothing", () => {
    expect(url({ ...DEFAULT_ODDS_STATE, period: "1H", line: "2.5" })).toEqual({});
  });

  test("a link of the page before opens on its market; what is gone changes nothing", () => {
    const search = validateOddsSearch({
      v: "mercado",
      f: "corners",
      m: "corners.total",
      h: "48",
      comp: "140",
      c: "Spain",
      nb: 3,
      fair: true,
      l: "zz",
      sort: "edge",
      utm_source: "x",
    });
    expect(search).toEqual({ m: "corners.total", h: "48", l: "zz", sort: "edge" });
    expect(parseOddsSearch(search)).toEqual({ ...DEFAULT_ODDS_STATE, market: "corners.total" });
    expect(validateOddsSearch({ q: "x".repeat(500), l: Number.NaN })).toEqual({});
  });

  test("every key the page writes is one the route keeps", () => {
    expect(Object.keys(serializeOddsState(FULL)).sort()).toEqual([...ODDS_SEARCH_KEYS].sort());
  });

  test("the route's helper stays out of the page's code (it runs in the app's first bundle)", () => {
    const text = readFileSync(join(import.meta.dir, "oddsSearch.ts"), "utf8");
    expect(text).not.toMatch(/^import /m);
  });
});

describe("reading a value", () => {
  test("a line is a multiple of a quarter; a price is above 1; a range written backwards is turned round", () => {
    expect([
      normalizeLine("2.50"),
      normalizeLine(-0.25),
      normalizeLine("0"),
      normalizeLine("-0"),
    ]).toEqual(["2.5", "-0.25", "0", "0"]);
    expect([normalizeLine("2.3"), normalizeLine("x"), normalizeLine("")]).toEqual([
      null,
      null,
      null,
    ]);
    expect([
      normalizeOdds("1,5"),
      normalizeOdds(2.0),
      normalizeOdds("1"),
      normalizeOdds("9999"),
    ]).toEqual(["1.5", "2", null, null]);
    const s = parseOddsSearch({ min: "3", max: "1.5" });
    expect([s.oddsMin, s.oddsMax]).toEqual(["1.5", "3"]);
  });

  test("a market's key is a key: anything else is the page as it opens", () => {
    expect(parseOddsSearch({ m: "<b>" }).market).toBeNull();
    expect(parseOddsSearch({ m: ["corners.total", "x"] }).market).toBe("corners.total");
    expect(parseOddsSearch({ h: "yesterday", bk: "-3", p: "3H" })).toEqual(DEFAULT_ODDS_STATE);
  });

  test("the filters it counts: the range is one, the day, the market and the order are none", () => {
    expect(activeFilters(DEFAULT_ODDS_STATE)).toBe(0);
    expect(activeFilters(FULL)).toBe(4);
    const elsewhere: OddsState = { ...DEFAULT_ODDS_STATE, day: "tomorrow", order: "time" };
    expect(activeFilters(elsewhere)).toBe(0);
    expect(activeFilters({ ...DEFAULT_ODDS_STATE, q: "  " })).toBe(0);
  });

  test("another market opens at its own first period and its main line", () => {
    const s = withMarket(FULL, "corners.total");
    expect([s.market, s.period, s.line]).toEqual(["corners.total", null, "main"]);
    expect(s.q).toBe("Madrid");
  });
});
