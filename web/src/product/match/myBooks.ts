/**
 * «Mis casas» in Mercados (BE-132, lámina P16): for a selection's best price, what the reader's own houses pay. Their best
 * price when it is the best of all («tu casa»), their best one under the best of all («En tus casas: 3,25 · Casa Tres»), or
 * that none of them prices it («No está en tus casas»). The best price shown - and the one Mi parlay takes - stays the best of
 * all: a price is never hidden. The houses go by PrediGol's id, the one the catalogue and the match's prices carry.
 *
 * UX-568: the markets the reader uses count with their houses, by an id of their own (`MARKET_IDS`); what they pay is asked apart.
 */
import { createContext } from "react";
import type { Dec } from "@/lib/api/v1/types";
import type { MatchExchanges } from "@/lib/api/v1/types_exchanges";
import { toNumber } from "@/lib/i18n/format";
import { MARKET_IDS, type Places } from "@/product/houses/places";
import { exchangeRows } from "@/product/odds/data/exchanges";
import type { MarketView, ViewRow } from "./marketCatalog";
import { taxOf } from "./marketLink";

/** One house's price of a selection. */
export interface House {
  id: number;
  name: string;
  odds: number;
}

export type MyHouse =
  | { kind: "mine"; name: string; market: boolean }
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

/** What every house, and every market of the reader, pays for each selection of a row. */
export function housesAt(
  view: Pick<MarketView, "id" | "key" | "columns">,
  row: ViewRow,
  books: Pick<MyBooks, "places" | "exchanges">,
): Array<House[] | null> {
  const houses = row.houses ?? view.columns.map(() => null);
  const tax = books.places.exchanges.size > 0 ? taxOf(view) : null;
  const traded = tax
    ? exchangeRows(books.exchanges, { ...tax, line: row.line }, view.columns).filter((e) =>
        books.places.exchanges.has(e.key),
      )
    : [];
  if (traded.length === 0) return houses;
  return view.columns.map((_, i) => {
    const more = traded.flatMap((e): House[] => {
      const odds = toNumber(e.cells[i] ?? null) ?? 0;
      return odds > 0 ? [{ id: MARKET_IDS[e.key], name: e.name, odds }] : [];
    });
    return more.length > 0 ? [...(houses[i] ?? []), ...more] : (houses[i] ?? null);
  });
}

const SAME = 1e-9;

/**
 * What the reader's houses pay for a selection whose best price is `best`; null without houses to compare (none kept, or the
 * selection's books not loaded). Ties among the reader's houses go to the first by name, the catalogue's own rule, and to a house before a
 * market. The best price is the best of the houses: a market of the reader's that pays more is said with its own price, never beside that one.
 */
export function myHouseOf(
  best: number | null,
  houses: readonly House[] | null | undefined,
  mine: ReadonlySet<number>,
): MyHouse | null {
  if (best === null || !houses || houses.length === 0 || mine.size === 0) return null;
  const ours = houses
    .filter((h) => mine.has(h.id))
    .sort(
      (a, b) =>
        b.odds - a.odds || Number(a.id < 0) - Number(b.id < 0) || a.name.localeCompare(b.name),
    );
  const top = ours[0];
  if (!top) return { kind: "none" };
  if (Math.abs(top.odds - best) < SAME) return { kind: "mine", name: top.name, market: top.id < 0 };
  return { kind: "elsewhere", name: top.name, odds: top.odds };
}

/** A market that one of the reader's houses prices (any selection, any line): «Solo mis casas» keeps it. */
export function pricedByMine(
  rows: ReadonlyArray<{ houses?: ReadonlyArray<readonly House[] | null> | undefined }>,
  mine: ReadonlySet<number>,
): boolean {
  return rows.some((r) => (r.houses ?? []).some((hs) => (hs ?? []).some((h) => mine.has(h.id))));
}

/** The reader's houses and markets on the match page. */
export interface MyBooks {
  places: Places;
  /** Their ids: a house's own, a market's of `MARKET_IDS`. */
  mine: ReadonlySet<number>;
  /** «Solo mis casas» is on. */
  only: boolean;
  /** What the markets pay in this match; null while it is read, or the reader uses none. */
  exchanges: MatchExchanges | null;
}

export const idsOf = (places: Places): ReadonlySet<number> =>
  new Set([...places.ids.keys(), ...[...places.exchanges.keys()].map((key) => MARKET_IDS[key])]);

/** Null while FBI_MY_BOOKS is off or the reader keeps none. */
export const MyBooksContext = createContext<MyBooks | null>(null);
