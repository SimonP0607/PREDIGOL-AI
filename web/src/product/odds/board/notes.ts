/** Why some price of a match does not go to «Mi parlay», in one line under the match and in words: a phone never shows a hint (AP-C03). Pure. */
import { t } from "../oddsText";
import { formatOdds, toNumber } from "@/lib/i18n/format";
import { formatRelative } from "@/lib/time";
import { priceBlock } from "../data/legs";
import { rowReadAt } from "../data/rows";
import { selectionLabel, type Sides } from "../data/selections";
import type { Cell } from "./model";

export interface RowNote {
  kind: "late" | "outlier" | "quarter" | "refused" | "better" | "best";
  text: string;
}

/** How many of somebody else's better prices are named under a match; the rest are counted, and the match has them all. */
const NAMED = 3;

/**
 * In «Las mías», what the best of all pays where it is not one of the reader's - «La mejor en Visitante: 2,28 en Pinnacle», the ones that pay the
 * most above theirs -, or that no other house pays more: a price is never hidden (UX-568). A price far above the rest is not one to send a reader
 * after, and with it, or with a price on show that none of theirs has, nothing is said of theirs. Null anywhere else.
 */
export function mineNote(
  cells: readonly Cell[],
  bookmakers: ReadonlyMap<number, string>,
  sides: Sides,
  /** With the teams' own names, where the prices say them. */
  full = false,
): RowNote | null {
  const own = cells.filter((c) => c.row.better !== undefined);
  if (own.length === 0) return null;
  const above = own.flatMap((c) => c.row.better ?? []);
  const better = own.flatMap((c) =>
    (c.row.better ?? [])
      .filter((p) => !p.outlier)
      .map((p) => {
        const theirs = c.row.selections.find((s) => s.of_all === p);
        const top = toNumber(p.best_odds) ?? 0;
        return {
          // one that none of theirs has is the first to say
          above: theirs ? top / (toNumber(theirs.best_odds) ?? top) : Number.MAX_VALUE,
          sel: selectionLabel(c.info, p, c.row.line, sides, full ? "full" : "short"),
          odds: formatOdds(p.best_odds),
          bookmaker: bookmakers.get(p.bookmaker_id) ?? "—",
        };
      }),
  );
  if (better.length === 0)
    return above.length === 0 && own.every((c) => c.row.selections.every((s) => s.of_all))
      ? { kind: "best", text: t("oddspage.mine.best") }
      : null;
  const most = new Set([...better].sort((x, y) => y.above - x.above).slice(0, NAMED));
  const words = better
    .filter((x) => most.has(x))
    .map((x, i) => t(i === 0 ? "oddspage.mine.better" : "oddspage.mine.also", x));
  if (better.length > most.size)
    words.push(t("oddspage.mine.more", { count: better.length - most.size }));
  return { kind: "better", text: words.join(" · ") };
}

/** The notes of the prices on show, each said once: late, far above the rest, a quarter line, or refused by the parlay. */
export function notesOf(
  cells: readonly Cell[],
  bookmakers: ReadonlyMap<number, string>,
  now: number,
): RowNote[] {
  const notes = new Map<string, RowNote>();
  const late = cells
    .filter((c) => c.row.state === "stale")
    .map((c) => rowReadAt(c.row))
    .sort();
  if (late[0]) {
    notes.set("late", {
      kind: "late",
      text: t("oddspage.note.late", { age: formatRelative(late[0], now) }),
    });
  }
  for (const cell of cells) {
    for (const price of cell.prices) {
      if (!price) continue;
      const block = priceBlock(cell.info, cell.period, cell.row, price, now);
      if (block === "outlier") {
        const text = t("oddspage.note.outlier", {
          odds: formatOdds(price.best_odds),
          bookmaker: bookmakers.get(price.bookmaker_id) ?? "—",
        });
        notes.set(text, { kind: "outlier", text });
      } else if (block === "quarter") {
        notes.set("quarter", { kind: "quarter", text: t("oddspage.note.quarter") });
      } else if (block === "server") {
        notes.set("refused", { kind: "refused", text: t("oddspage.note.refused") });
      }
    }
  }
  return [...notes.values()];
}
