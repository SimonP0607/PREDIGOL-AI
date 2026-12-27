/** Why some price of a match does not go to «Mi parlay», in one line under the match and in words: a phone never shows a hint (AP-C03). Pure. */
import { t } from "../oddsText";
import { formatOdds } from "@/lib/i18n/format";
import { formatRelative } from "@/lib/time";
import { priceBlock } from "../data/legs";
import { rowReadAt } from "../data/rows";
import type { Cell } from "./model";

export interface RowNote {
  kind: "late" | "outlier" | "quarter" | "refused";
  text: string;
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
