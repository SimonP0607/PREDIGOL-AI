/** The board's rows: when they were read, the lines on offer, and which prices moved since the last update. Pure. */
import { toNumber } from "@/lib/i18n/format";
import type { OddsBoardRow, OddsSelectionPrice } from "./model";

/** When a row's prices were last read: they may have been read again, the same, since they were first fetched (UX-501). */
export function rowReadAt(row: Pick<OddsBoardRow, "captured_at" | "checked_at">): string {
  return row.checked_at ?? row.captured_at;
}

/** Two lines are the same line (decimals as text or numbers; none and none too). */
export function sameLine(
  a: string | number | null | undefined,
  b: string | number | null | undefined,
): boolean {
  const x = toNumber(a);
  const y = toNumber(b);
  if (x === null || y === null) return x === y;
  return Math.abs(x - y) < 1e-9;
}

/** Every line the rows on show have, low to high, each once. */
export function lineOptions(rows: readonly Pick<OddsBoardRow, "lines" | "line">[]): number[] {
  const seen = new Set<number>();
  for (const row of rows) {
    for (const l of [...row.lines, row.line]) {
      const n = toNumber(l);
      if (n !== null) seen.add(n === 0 ? 0 : n);
    }
  }
  return [...seen].sort((a, b) => a - b);
}

export type Move = "up" | "down";

/** One price of the board, whatever the answer it came in: match, selection, player, line. */
export function priceKey(
  row: Pick<OddsBoardRow, "fixture_id">,
  s: Pick<OddsSelectionPrice, "selection" | "player" | "line">,
): string {
  return `${row.fixture_id}|${s.selection}|${s.player ?? ""}|${toNumber(s.line) ?? ""}`;
}

export function priceMap(rows: readonly OddsBoardRow[]): Map<string, number> {
  const out = new Map<string, number>();
  for (const row of rows) {
    for (const s of row.selections) {
      const odds = toNumber(s.best_odds);
      if (odds !== null) out.set(priceKey(row, s), odds);
    }
  }
  return out;
}

/** One board's prices at its last update. `board` null: the answer before, still on screen while the one asked for comes. */
export interface BoardPrices {
  board: string | null;
  at: number;
  prices: ReadonlyMap<string, number>;
}

/**
 * What an update leaves: the prices to compare the next one with, and the ones that moved (null: nothing to say again). Another board starts
 * afresh, and what stays on screen meanwhile is nobody's: with it as «Las mías»' own, every price read as moved when theirs came (UX-568).
 */
export function afterUpdate(
  held: BoardPrices | null,
  next: BoardPrices,
): { held: BoardPrices | null; moves: ReadonlyMap<string, Move> | null } {
  if (next.board === null) return { held: null, moves: new Map() };
  if (held?.board !== next.board) return { held: next, moves: new Map() };
  if (next.at <= held.at) return { held, moves: null };
  return { held: next, moves: priceMoves(held.prices, next.prices) };
}

/** The prices that moved between two updates (a price new to the board did not move). */
export function priceMoves(
  before: ReadonlyMap<string, number>,
  after: ReadonlyMap<string, number>,
): Map<string, Move> {
  const out = new Map<string, Move>();
  for (const [key, odds] of after) {
    const was = before.get(key);
    if (was === undefined || Math.abs(was - odds) < 1e-9) continue;
    out.set(key, odds > was ? "up" : "down");
  }
  return out;
}
