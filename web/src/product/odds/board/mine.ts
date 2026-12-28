/**
 * «Las mías» of Cuotas (UX-568): the same day with what the reader's houses and markets pay, in place of the best of all. For each price, the one
 * of theirs that pays the most; what somebody else pays above it is said under the match, so a price is never hidden. A match none of theirs has
 * is left out, and counted. Pure: the API's answer names every house (`houses=true`), and the reader's are picked here.
 */
import { toNumber } from "@/lib/i18n/format";
import { bestOf, MARKET_IDS, paidAt, type Place, type Places } from "@/product/houses/places";
import type { OddsBoardPage, OddsBoardRow, OddsSelectionPrice } from "../data/model";

const idOf = (p: Place): number => (p.kind === "house" ? p.provider : MARKET_IDS[p.exchange]);

/** The names their prices are said with, beside the bookmakers' own. */
export const mineNames = (mine: Places): { id: number; name: string }[] =>
  mine.all.map((p) => ({ id: idOf(p), name: p.name }));

/**
 * A row with the reader's prices. `keep`: a selection that none of theirs has stays as it came, with who pays it (a match, where every price is
 * on show); without it, it leaves its place empty and is said under the match (the list).
 */
export function mineRow(row: OddsBoardRow, mine: Places, keep = false): OddsBoardRow {
  const better: OddsSelectionPrice[] = [];
  const selections = row.selections.flatMap((s, i) => {
    const best = bestOf(paidAt(row, i, mine));
    const top = toNumber(s.best_odds) ?? 0;
    const same = best !== null && (toNumber(best.odds) ?? 0) >= top - 1e-9;
    if (best === null && keep) return [s];
    if (!same) better.push(s);
    if (best === null) return [];
    return [
      {
        ...s,
        best_odds: best.odds,
        bookmaker_id: idOf(best.place),
        outlier: s.outlier && same,
        price_edge: null,
        of_all: s,
      },
    ];
  });
  return { ...row, selections, better };
}

/** A market's answer with the reader's prices; as it came while it does not carry every house (the answer before, still on screen). */
export function minePages(
  pages: readonly OddsBoardPage[] | undefined,
  mine: Places,
): OddsBoardPage[] | undefined {
  return pages?.map((page) => {
    if (page.rows.some((r) => !r.books)) return page;
    const names = mineNames(mine);
    const known = new Set(page.bookmakers.map((b) => b.id));
    return {
      ...page,
      bookmakers: [...page.bookmakers, ...names.filter((n) => !known.has(n.id))],
      rows: page.rows.map((r) => mineRow(r, mine)).filter((r) => r.selections.length > 0),
    };
  });
}
