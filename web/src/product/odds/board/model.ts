/**
 * Cuotas as a reader sees it (UX-514): the day's matches with the prices of the markets on show, league by league in the order of
 * Partidos or by the hour they start, what a search and the filters leave, and the prices above their fair one. It joins what the API
 * said, it computes no price. Pure: no React here.
 */
import { fold } from "@/lib/fold";
import { toNumber } from "@/lib/i18n/format";
import { countryLabel } from "@/product/matches/country";
import { placeOf } from "@/product/matches/order";
import { reasonOf, type FollowSet } from "@/product/favorites/follow";
import type {
  OddsBoardPage,
  OddsBoardRow,
  OddsCompetition,
  OddsMarketInfo,
  OddsSelectionPrice,
  TeamBadge,
} from "../data/model";
import { rowReadAt } from "../data/rows";
import { sameLine } from "../data/rows";
import type { OddsFilters, OddsState } from "./state";

/** The three markets most readers come for: the columns of a wide screen, a chip each on a phone. */
export const MAIN_MARKETS = [
  { key: "result.1x2", line: "main", word: "result", selections: ["Home", "Draw", "Away"] },
  { key: "goals.total", line: "2.5", word: "goals", selections: ["Over", "Under"] },
  { key: "goals.btts", line: "main", word: "btts", selections: ["Yes", "No"] },
] as const;

export type MainKey = (typeof MAIN_MARKETS)[number]["key"];

/** The main market on show, whole match and at its own line; null for any other: another period, another line, another market. */
export function mainOf(state: Pick<OddsState, "market" | "period" | "line">): MainKey | null {
  if (state.market === null) return MAIN_MARKETS[0].key;
  if (state.period !== null && state.period !== "FT") return null;
  const m = MAIN_MARKETS.find((x) => x.key === state.market);
  if (!m) return null;
  const same = m.line === "main" ? state.line === "main" : sameLine(m.line, state.line);
  return same ? m.key : null;
}

/** The prices of a match in one market. */
export interface Cell {
  info: OddsMarketInfo;
  period: string;
  row: OddsBoardRow;
  /** One per column, in its order; null where no bookmaker has it. */
  prices: readonly (OddsSelectionPrice | null)[];
}

/** A match with its prices in the markets on show. */
export interface OddsLine {
  id: number;
  kickoff_at: string;
  competition: OddsCompetition;
  home: TeamBadge;
  away: TeamBadge;
  cells: Partial<Record<string, Cell>>;
}

export interface DayBoard {
  lines: OddsLine[];
  bookmakers: ReadonlyMap<number, string>;
  /** The newest reading among them (ms); null without prices. */
  readAt: number | null;
}

/** One market's answer: its pages, and its columns in order (none: the selections as they come). */
export interface MarketPages {
  key: string;
  pages: readonly OddsBoardPage[] | undefined;
  selections?: readonly string[] | undefined;
}

/** The markets on show, joined match by match. A match that a market does not have simply has no cell there. */
export function joinDay(markets: readonly MarketPages[]): DayBoard {
  const byId = new Map<number, OddsLine>();
  const bookmakers = new Map<number, string>();
  let readAt: number | null = null;
  for (const { key, pages, selections } of markets) {
    for (const page of pages ?? []) {
      const competitions = new Map(page.competitions.map((c) => [c.id, c]));
      for (const b of page.bookmakers) bookmakers.set(b.id, b.name);
      for (const row of page.rows) {
        const competition = competitions.get(row.competition_id);
        if (!competition) continue;
        const cell: Cell = {
          info: page.market,
          period: page.period,
          row,
          prices: selections
            ? selections.map((s) => row.selections.find((p) => p.selection === s) ?? null)
            : row.selections,
        };
        readAt = Math.max(readAt ?? 0, Date.parse(rowReadAt(row)) || 0) || null;
        const known = byId.get(row.fixture_id);
        if (known) known.cells[key] = cell;
        else
          byId.set(row.fixture_id, {
            id: row.fixture_id,
            kickoff_at: row.kickoff_at,
            competition,
            home: row.home,
            away: row.away,
            cells: { [key]: cell },
          });
      }
    }
  }
  return { lines: [...byId.values()], bookmakers, readAt };
}

const byKickoff = (a: OddsLine, b: OddsLine) =>
  Date.parse(a.kickoff_at) - Date.parse(b.kickoff_at) || a.id - b.id;

/** What places a league among the others; an API older than the page does not say it. */
function rankedOf(c: OddsCompetition): { provider_league_id: number; priority_group?: number } {
  return {
    provider_league_id: c.provider_league_id ?? -1,
    ...(c.priority_group === undefined ? {} : { priority_group: c.priority_group }),
  };
}

export interface LeagueGroup {
  id: number;
  /** As the lists of a day read it (`matches/open.ts`). */
  competition: OddsCompetition & { provider_league_id: number };
  items: OddsLine[];
}

/** The day by league, in the order of Partidos; inside, the hour. */
export function byLeague(lines: readonly OddsLine[], locale: string): LeagueGroup[] {
  const groups = new Map<number, LeagueGroup>();
  for (const line of lines) {
    const c = line.competition;
    const g = groups.get(c.id);
    if (g) g.items.push(line);
    else groups.set(c.id, { id: c.id, competition: { ...c, ...rankedOf(c) }, items: [line] });
  }
  for (const g of groups.values()) g.items.sort(byKickoff);
  return [...groups.values()].sort(
    (a, b) =>
      placeOf(a.competition) - placeOf(b.competition) ||
      a.competition.name.localeCompare(b.competition.name, locale) ||
      (a.competition.country ?? "").localeCompare(b.competition.country ?? "", locale) ||
      a.id - b.id,
  );
}

export interface HourGroup {
  id: number;
  at: string;
  items: OddsLine[];
}

/** The day by the hour its matches start, the next ones first. */
export function byHour(lines: readonly OddsLine[]): HourGroup[] {
  const groups = new Map<number, HourGroup>();
  for (const line of [...lines].sort(byKickoff)) {
    const at = Date.parse(line.kickoff_at);
    const g = groups.get(at);
    if (g) g.items.push(line);
    else groups.set(at, { id: at, at: line.kickoff_at, items: [line] });
  }
  return [...groups.values()];
}

/** With fewer matches than this in sight the next hours open too; the rest wait, one line each. */
const ENOUGH = 10;

/** The hours that open by themselves: the first ones, until there is enough to read. */
export function openHours(groups: readonly HourGroup[]): ReadonlySet<number> {
  const open = new Set<number>();
  let seen = 0;
  for (const g of groups) {
    if (seen >= ENOUGH) break;
    open.add(g.id);
    seen += g.items.length;
  }
  return open;
}

/** The match is the reader's: a team, a player's team or a league they follow. */
export function isOwn(line: OddsLine, follow: FollowSet | null): boolean {
  return reasonOf(line, follow) !== null;
}

function cellsOf(line: OddsLine, keys: readonly string[]): Cell[] {
  return keys.flatMap((k) => line.cells[k] ?? []);
}

/** The matches that a search and the filters leave; `keys`: the markets on show, the ones a price filter reads. */
export function filterLines(
  lines: readonly OddsLine[],
  f: OddsFilters,
  follow: FollowSet | null,
  keys: readonly string[],
): OddsLine[] {
  const words = fold(f.q.trim()).split(/\s+/).filter(Boolean);
  const min = toNumber(f.oddsMin);
  const max = toNumber(f.oddsMax);
  return lines.filter((line) => {
    if (f.mine && follow && !isOwn(line, follow)) return false;
    if (words.length > 0) {
      const c = line.competition;
      const hay = fold(
        `${line.home.name} ${line.away.name} ${c.name} ${countryLabel(c.country, null) ?? ""}`,
      );
      if (!words.every((w) => hay.includes(w))) return false;
    }
    if (f.bookmaker === null && min === null && max === null) return true;
    return cellsOf(line, keys).some((cell) =>
      cell.prices.some((p) => {
        if (!p) return false;
        const odds = toNumber(p.best_odds);
        return (
          odds !== null &&
          (f.bookmaker === null || (p.bookmaker_id === f.bookmaker && !p.outlier)) &&
          (min === null || odds >= min) &&
          (max === null || odds <= max)
        );
      }),
    );
  });
}

/** A price is said to pay more than the fair one from here: under 1 %, it is the rounding of two decimals. */
export const ABOVE_FAIR = 0.01;

export interface AbovePrice {
  line: OddsLine;
  cell: Cell;
  price: OddsSelectionPrice;
  /** How far above the market's fair price: 0.022 is 2.2 %. */
  above: number;
}

/**
 * The prices above the market's fair one, the furthest first: a comparison between bookmakers, never PrediGol's own forecast. Without the
 * ones too far above to be trusted (the API's outliers) nor the ones that are late.
 */
export function aboveFair(lines: readonly OddsLine[], keys: readonly string[]): AbovePrice[] {
  const found: AbovePrice[] = [];
  for (const line of lines) {
    for (const cell of cellsOf(line, keys)) {
      if (cell.row.state === "stale") continue;
      for (const price of cell.prices) {
        if (!price || price.outlier) continue;
        const above = toNumber(price.price_edge);
        if (above !== null && above >= ABOVE_FAIR) found.push({ line, cell, price, above });
      }
    }
  }
  return found.sort((a, b) => b.above - a.above || byKickoff(a.line, b.line));
}

/** The bookmakers that pay the most for something in the markets on show, by name: what the filter offers. */
export function payingBookmakers(
  lines: readonly OddsLine[],
  keys: readonly string[],
  names: ReadonlyMap<number, string>,
): { key: string; label: string }[] {
  const ids = new Set<number>();
  for (const line of lines)
    for (const cell of cellsOf(line, keys))
      for (const p of cell.prices) if (p && !p.outlier) ids.add(p.bookmaker_id);
  return [...ids]
    .flatMap((id) => {
      const label = names.get(id);
      return label ? [{ key: String(id), label }] : [];
    })
    .sort((a, b) => a.label.localeCompare(b.label));
}
