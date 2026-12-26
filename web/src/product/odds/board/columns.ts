/**
 * How the prices of a market are laid out (UX-514): in columns named once, over them, while every match has the same few selections -
 * «Local · Empate · Visitante» -; each price with its own words when a match's line is its own («Más de 2,5») or the market has many
 * (goalscorers, exact score). Pure.
 */
import { t } from "../oddsText";
import { toNumber } from "@/lib/i18n/format";
import type { OddsSelectionPrice } from "../data/model";
import { selectionLabel } from "../data/selections";
import { MAIN_MARKETS, type Cell, type OddsLine } from "./model";

export interface ColumnGroup {
  /** The market. */
  key: string;
  /** Its name over its columns, on a wide screen with more than one market. */
  title: string | null;
  /** How many prices it takes. */
  size: number;
  /** The words over each; null: each price carries its own. */
  labels: readonly string[] | null;
}

/** Up to here every price of a market is on its row; from here, the most likely ones, and the rest where its match opens. */
export const LONG = 6;

/** The prices of a match on its row: all of a short market; of a long one, the most likely first (the lowest prices). */
export function shownPrices(cell: Cell): readonly (OddsSelectionPrice | null)[] {
  if (cell.prices.length <= LONG) return cell.prices;
  const odds = (p: OddsSelectionPrice | null) => toNumber(p?.best_odds) ?? Infinity;
  return [...cell.prices].sort((a, b) => odds(a) - odds(b)).slice(0, LONG);
}

/** The three main markets side by side: the name of each over its columns, and the figure of the goals said once, in it. */
export function mainColumns(): ColumnGroup[] {
  const words: Record<(typeof MAIN_MARKETS)[number]["word"], string[]> = {
    result: ["home", "draw", "away"],
    goals: ["more", "fewer"],
    btts: ["yes", "no"],
  };
  return MAIN_MARKETS.map((m) => ({
    key: m.key,
    title: t(`oddspage.wide.${m.word}`),
    size: m.selections.length,
    labels: words[m.word].map((w) => t(`oddspage.sel.${w}`)),
  }));
}

/** The columns of a market from the matches that have it: named once when their selections and their line are the same in every match. */
export function columnsOf(key: string, lines: readonly OddsLine[]): ColumnGroup {
  const title = null;
  const cells = lines.flatMap((l) => l.cells[key] ?? []);
  const widest = cells.reduce((n, c) => Math.max(n, c.prices.length), 0);
  const size = Math.min(widest, LONG);
  const words = (cell: Cell) =>
    cell.prices.map((p) =>
      p
        ? selectionLabel(cell.info, p, cell.row.line, {
            home: t("oddspage.sel.home"),
            away: t("oddspage.sel.away"),
          })
        : null,
    );
  if (widest === 0 || widest > 3) return { key, title, size, labels: null };
  const labels: (string | null)[] = Array.from({ length: widest }, () => null);
  for (const cell of cells) {
    if (cell.prices.length !== widest) return { key, title, size, labels: null };
    for (const [i, word] of words(cell).entries()) {
      if (word === null) continue;
      if (labels[i] === null || labels[i] === undefined) labels[i] = word;
      else if (labels[i] !== word) return { key, title, size, labels: null };
    }
  }
  return { key, title, size, labels: labels.map((l) => l ?? "") };
}
