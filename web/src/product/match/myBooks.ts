/**
 * «Mis casas» in Mercados (BE-132, lámina P16): for a selection's best price, what the reader's own houses pay. Their best
 * price when it is the best of all («tu casa»), their best one under the best of all («En tus casas: 3,25 · Casa Tres»), or
 * that none of them prices it («No está en tus casas»). The best price shown - and the one Mi parlay takes - stays the best of
 * all: a price is never hidden. The houses go by PrediGol's id, the one the catalogue and the match's prices carry.
 */
import { createContext } from "react";
import type { Dec } from "@/lib/api/v1/types";
import { toNumber } from "@/lib/i18n/format";

/** One house's price of a selection. */
export interface House {
  id: number;
  name: string;
  odds: number;
}

export type MyHouse =
  | { kind: "mine"; name: string }
  | { kind: "elsewhere"; name: string; odds: number }
  | { kind: "none" };

/** The houses of a selection from the API's books (catalogue or match prices), the priced ones only. */
export function housesOf(
  books: ReadonlyArray<{ bookmaker_id: number; bookmaker: string; odds: Dec }> | undefined,
): House[] {
  const out: House[] = [];
  for (const b of books ?? []) {
    const odds = toNumber(b.odds) ?? 0;
    if (odds > 0) out.push({ id: b.bookmaker_id, name: b.bookmaker, odds });
  }
  return out;
}

const SAME = 1e-9;

/**
 * What the reader's houses pay for a selection whose best price is `best`; null without houses to compare (none kept, or the
 * selection's books not loaded). Ties among the reader's houses go to the first by name, the catalogue's own rule.
 */
export function myHouseOf(
  best: number | null,
  houses: readonly House[] | null | undefined,
  mine: ReadonlySet<number>,
): MyHouse | null {
  if (best === null || !houses || houses.length === 0 || mine.size === 0) return null;
  const ours = houses
    .filter((h) => mine.has(h.id))
    .sort((a, b) => b.odds - a.odds || a.name.localeCompare(b.name));
  const top = ours[0];
  if (!top) return { kind: "none" };
  if (top.odds >= best - SAME) return { kind: "mine", name: top.name };
  return { kind: "elsewhere", name: top.name, odds: top.odds };
}

/** A market that one of the reader's houses prices (any selection, any line): «Solo mis casas» keeps it. */
export function pricedByMine(
  rows: ReadonlyArray<{ houses?: ReadonlyArray<readonly House[] | null> | undefined }>,
  mine: ReadonlySet<number>,
): boolean {
  return rows.some((r) => (r.houses ?? []).some((hs) => (hs ?? []).some((h) => mine.has(h.id))));
}

/** The reader's houses on the match page, and whether «Solo mis casas» is on; null while FBI_MY_BOOKS is off or none kept. */
export const MyBooksContext = createContext<{ mine: ReadonlySet<number>; only: boolean } | null>(
  null,
);
