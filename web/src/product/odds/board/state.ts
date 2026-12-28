/**
 * What Cuotas is showing, as it lives in the URL (UX-514): the day, the market with its period and its line, the order and the filters.
 * One serializable object, short keys, the defaults left out: a bare /odds is today, by league, with the main markets. Reading is
 * lenient: a value that does not read is its default, never an error, so a link written for the page before (its families and its «Por
 * mercado») still opens on its market. Pure.
 */
import type { DayKey } from "../data/model";

export const DAY_KEYS: readonly DayKey[] = ["today", "tomorrow", "day_after"];
const PERIODS = ["FT", "1H", "2H", "INTERVAL"];

/** Matches by league, as in Partidos, or by the hour they start. */
export type OddsOrder = "league" | "time";

export interface OddsFilters {
  /** Part of a team's, a league's or a country's name. */
  q: string;
  /** Only the reader's teams and leagues. */
  mine: boolean;
  /** Only the matches where this bookmaker pays the most for something. */
  bookmaker: number | null;
  /** Only the matches with a price in this range: decimals as text ("1.5"). */
  oddsMin: string | null;
  oddsMax: string | null;
}

export interface OddsState extends OddsFilters {
  day: DayKey;
  /** A market's key; null: the main ones (a phone shows who wins). */
  market: string | null;
  period: string | null;
  /** "main" (each match at its own main line) or a decimal: "2.5", "-0.25". */
  line: string;
  order: OddsOrder;
  /** «Las mías»: what the reader's houses and markets pay, in place of the best of all (UX-568). */
  houses: "all" | "mine";
}

export const NO_FILTERS: OddsFilters = {
  q: "",
  mine: false,
  bookmaker: null,
  oddsMin: null,
  oddsMax: null,
};

export const DEFAULT_ODDS_STATE: OddsState = {
  ...NO_FILTERS,
  day: "today",
  market: null,
  period: null,
  line: "main",
  order: "league",
  houses: "all",
};

/** A URL value as a router hands it: text, a number or a boolean (JSON search), or a list (a repeated key). */
function scalar(value: unknown): string | null {
  const v = Array.isArray(value) ? value[0] : value;
  if (typeof v === "string") return v;
  if (typeof v === "number" && Number.isFinite(v)) return String(v);
  if (typeof v === "boolean") return v ? "1" : "0";
  return null;
}

function positiveInt(value: unknown, max = 1e9): number | null {
  const s = scalar(value);
  if (s === null || !/^\d+$/.test(s)) return null;
  const n = Number(s);
  return n >= 1 && n <= max ? n : null;
}

function flag(value: unknown): boolean {
  const s = scalar(value);
  return s === "1" || s === "true";
}

/** A line: a multiple of 0.25 under 1000 either way, as its shortest text ("2.5", "-0.25", "0"); null otherwise. */
export function normalizeLine(value: unknown): string | null {
  const s = scalar(value);
  if (s === null || s.trim() === "") return null;
  const n = Number(s);
  if (!Number.isFinite(n) || Math.abs(n) >= 1000 || Math.round(n * 4) !== n * 4) return null;
  return String(n === 0 ? 0 : n);
}

/** A price bound: above 1 and up to 1000, to two decimals ("1.5"); null otherwise. */
export function normalizeOdds(value: unknown): string | null {
  const s = scalar(value);
  if (s === null || s.trim() === "") return null;
  const n = Number(s.replace(",", "."));
  if (!Number.isFinite(n) || n <= 1 || n > 1000) return null;
  return String(Math.round(n * 100) / 100);
}

/** The URL's search -> the state. Anything unknown or malformed reads as its default. */
export function parseOddsSearch(search: Readonly<Record<string, unknown>>): OddsState {
  const market = scalar(search["m"])?.trim().slice(0, 80) ?? "";
  const period = scalar(search["p"]);
  const day = scalar(search["h"]) as DayKey | null;
  let oddsMin = normalizeOdds(search["min"]);
  let oddsMax = normalizeOdds(search["max"]);
  if (oddsMin !== null && oddsMax !== null && Number(oddsMin) > Number(oddsMax)) {
    [oddsMin, oddsMax] = [oddsMax, oddsMin];
  }
  return {
    day: day !== null && DAY_KEYS.includes(day) ? day : "today",
    market: /^[a-z0-9_.]+$/.test(market) ? market : null,
    period: period !== null && PERIODS.includes(period) ? period : null,
    line: normalizeLine(search["l"]) ?? "main",
    order: scalar(search["sort"]) === "time" ? "time" : "league",
    houses: flag(search["casas"]) ? "mine" : "all",
    q: (scalar(search["q"]) ?? "").slice(0, 80),
    mine: flag(search["mine"]),
    bookmaker: positiveInt(search["bk"]),
    oddsMin,
    oddsMax,
  };
}

/** The state -> the URL's search: short keys, the defaults left out (an empty object is the page as it opens). */
export function serializeOddsState(state: OddsState): Record<string, string> {
  const out: Record<string, string> = {};
  if (state.market) out["m"] = state.market;
  if (state.market && state.period) out["p"] = state.period;
  const line = normalizeLine(state.line);
  if (state.market && line !== null) out["l"] = line;
  if (state.day !== "today") out["h"] = state.day;
  if (state.order !== "league") out["sort"] = state.order;
  if (state.houses === "mine") out["casas"] = "1";
  if (state.q.trim()) out["q"] = state.q.trim();
  if (state.mine) out["mine"] = "1";
  if (state.bookmaker !== null) out["bk"] = String(state.bookmaker);
  if (state.oddsMin) out["min"] = state.oddsMin;
  if (state.oddsMax) out["max"] = state.oddsMax;
  return out;
}

/** How many filters are on: what «Filtros» counts. The day, the market and the order are not filters. */
export function activeFilters(f: OddsFilters): number {
  return (
    (f.q.trim() ? 1 : 0) +
    (f.mine ? 1 : 0) +
    (f.bookmaker !== null ? 1 : 0) +
    (f.oddsMin !== null || f.oddsMax !== null ? 1 : 0)
  );
}

/** Another market: at its own first period and its main line. */
export function withMarket(
  state: OddsState,
  market: string | null,
  at: { period?: string | null; line?: string | undefined } = {},
): OddsState {
  return { ...state, market, period: at.period ?? null, line: at.line ?? "main" };
}

/** Rows per answer: a whole day in one, so that a league's count, a search and a filter are of all of it. */
export const DAY_ROWS = 200;
/** A market with a hundred prices a match (the exact score, the goalscorers) comes in short pages, as the reader asks for more. */
export const LONG_ROWS = 20;
