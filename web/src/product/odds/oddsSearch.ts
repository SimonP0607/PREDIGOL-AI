/**
 * The URL of Cuotas (plan Cuotas, UX-069; UX-514): the day, the market, its period and its line, the filters and the order as short keys,
 * written by `serializeOddsState` and read by `parseOddsSearch` (board/state.ts). The route runs in the app's first bundle, so this file
 * stays free of the page's code.
 */

/** The page's keys, as `serializeOddsState` writes them. A link of the page before may carry others: they are dropped, its market stays. */
export const ODDS_SEARCH_KEYS = [
  "m",
  "p",
  "l",
  "h",
  "sort",
  "q",
  "mine",
  "casas",
  "bk",
  "min",
  "max",
] as const;

export type OddsSearchKey = (typeof ODDS_SEARCH_KEYS)[number];
export type OddsSearch = Partial<Record<OddsSearchKey, string | number>>;

const NUMERIC: ReadonlySet<string> = new Set(["l", "mine", "casas", "bk", "min", "max"]);
const MAX_TEXT = 120;

function value(key: string, v: unknown): string | number | null {
  if (typeof v === "number") return Number.isFinite(v) ? v : null;
  if (typeof v === "boolean") return v ? 1 : 0;
  if (typeof v !== "string" || v.length > MAX_TEXT) return null;
  const n = Number(v);
  return NUMERIC.has(key) && v.trim() !== "" && Number.isFinite(n) ? n : v;
}

/**
 * The page's keys and nothing else, each a word or a number: the router writes a number as `l=2.5`, a text that reads as one as `q="48"`.
 * Used both ways: the route's `validateSearch`, and what the page writes back. The page reads the values again (`parseOddsSearch`), so one
 * it cannot read changes nothing, and its first choice writes a clean URL.
 */
export function validateOddsSearch(search: Readonly<Record<string, unknown>>): OddsSearch {
  const out: OddsSearch = {};
  for (const key of ODDS_SEARCH_KEYS) {
    const v = value(key, search[key]);
    if (v !== null) out[key] = v;
  }
  return out;
}
