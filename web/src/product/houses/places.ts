/**
 * The houses and the markets a reader chose (UX-568, «Mis casas y mercados»), as the pages use them: Partidos marks the matches they have,
 * Cuotas shows what they pay, a match lists them first, a pick and Mi parlay say what each one pays.
 *
 * What the API answers of prices is the same for every reader and names every house; what is theirs is picked here, on the page, so what they
 * chose never travels with a request. A price is never hidden: the best of all is always said beside theirs. Pure.
 */
import { toNumber } from "@/lib/i18n/format";
import type { ExchangeKey } from "@/lib/api/v1/types_exchanges";
import type { FavoritesView } from "@/lib/api/v1/types_favorites";
import type { DayHouses } from "@/lib/api/v1/types_houses";

/** One of the reader's: a house or a market. */
export type Place =
  | { kind: "house"; key: string; name: string; id: number; provider: number }
  | { kind: "market"; key: string; name: string; exchange: ExchangeKey };

/** A page that names who pays by a house's number has none for a market: this one, that no house has. */
export const MARKET_IDS: Readonly<Record<ExchangeKey, number>> = {
  kalshi: -1,
  polymarket: -2,
  smarkets: -3,
};

export interface Places {
  /** In the reader's order: the houses, then the markets. Never empty. */
  all: readonly Place[];
  /** By the provider's id: what Cuotas and «Comparar casas» name a house with. */
  providers: ReadonlyMap<number, Place>;
  /** By PrediGol's id: what Mercados and Mi parlay name it with. */
  ids: ReadonlyMap<number, Place>;
  exchanges: ReadonlyMap<ExchangeKey, Place>;
}

/** The reader's houses and markets; null while they chose none. */
export function placesOf(
  view: Pick<FavoritesView, "bookmakers" | "exchanges"> | null | undefined,
): Places | null {
  const houses = (view?.bookmakers ?? []).map((b): Place => {
    return { kind: "house", key: `h${b.id}`, name: b.name, id: b.id, provider: b.provider_id };
  });
  const markets = (view?.exchanges ?? []).map((e): Place => {
    return { kind: "market", key: e.key, name: e.name, exchange: e.key };
  });
  const all = [...houses, ...markets];
  if (all.length === 0) return null;
  const providers = new Map<number, Place>();
  const ids = new Map<number, Place>();
  const exchanges = new Map<ExchangeKey, Place>();
  for (const p of all) {
    if (p.kind === "house") {
      providers.set(p.provider, p);
      ids.set(p.id, p);
    } else exchanges.set(p.exchange, p);
  }
  return { all, providers, ids, exchanges };
}

/** Which of the reader's have each match of a day, in the reader's order: the matches that none of them has are not in it. */
export function placesByMatch(
  day: DayHouses | null | undefined,
  mine: Places | null,
): ReadonlyMap<number, readonly Place[]> {
  const out = new Map<number, readonly Place[]>();
  if (!day || !mine) return out;
  for (const m of day.matches) {
    const books = new Set(m.bookmakers);
    const markets = new Set(m.exchanges);
    const has = mine.all.filter((p) =>
      p.kind === "house" ? books.has(p.provider) : markets.has(p.exchange),
    );
    if (has.length > 0) out.set(m.fixture_id, has);
  }
  return out;
}

/** What one of the reader's pays for a selection. */
export interface Paid {
  place: Place;
  /** A decimal as the API sends it. */
  odds: string;
}

/** The one that pays the most; between equals, the one the reader put first. */
export function bestOf(paid: readonly Paid[]): Paid | null {
  let best: Paid | null = null;
  for (const p of paid)
    if (best === null || (toNumber(p.odds) ?? 0) > (toNumber(best.odds) ?? 0)) best = p;
  return best;
}

/** The prices of a line as the API lists them, house by house and market by market, each in the order of the selections. */
export interface LinePrices {
  books?: readonly { bookmaker_id: number; odds: readonly (string | null)[] }[] | null | undefined;
  exchanges?:
    readonly { exchange: ExchangeKey; odds: readonly (string | null)[] }[] | null | undefined;
}

/** What each of the reader's pays for the selection at `index` of a line, in their order; the ones without a price are not there. */
export function paidAt(line: LinePrices, index: number, mine: Places): Paid[] {
  return mine.all.flatMap((place) => {
    const row =
      place.kind === "house"
        ? line.books?.find((b) => b.bookmaker_id === place.provider)
        : line.exchanges?.find((e) => e.exchange === place.exchange);
    const odds = row?.odds[index] ?? null;
    return odds !== null && (toNumber(odds) ?? 0) > 1 ? [{ place, odds }] : [];
  });
}

/** A line of a table of houses and markets that is the reader's. */
export type OwnLine<H, M> =
  { place: Place; house: H; market: null } | { place: Place; house: null; market: M };

/** «Las tuyas» and «Las demás» of a table (UX-568): the reader's, in their order, and the rest as they came. */
export function apart<H, M extends { key: ExchangeKey }>(
  mine: Places | null,
  houses: readonly H[],
  markets: readonly M[],
  placeOf: (house: H, mine: Places) => Place | undefined,
): { own: OwnLine<H, M>[]; houses: readonly H[]; markets: readonly M[] } {
  if (!mine) return { own: [], houses, markets };
  const own = mine.all.flatMap((place): OwnLine<H, M>[] => {
    if (place.kind === "house") {
      const house = houses.find((h) => placeOf(h, mine)?.key === place.key);
      return house === undefined ? [] : [{ place, house, market: null }];
    }
    const market = markets.find((m) => m.key === place.exchange);
    return market === undefined ? [] : [{ place, house: null, market }];
  });
  return {
    own,
    houses: houses.filter((h) => placeOf(h, mine) === undefined),
    markets: markets.filter((m) => !mine.exchanges.has(m.key)),
  };
}

/** The highest price of each column among some lines; 0 where none has one. */
export function topOf(lines: readonly (readonly (string | null)[])[], columns: number): number[] {
  return Array.from({ length: columns }, (_, i) =>
    Math.max(0, ...lines.map((l) => toNumber(l[i] ?? null) ?? 0)),
  );
}

/** A whole parlay at one of the reader's. */
export interface Whole {
  place: Place;
  /** What it pays complete: the product of its prices - or about what the server says, with several of one match (IA-726). Null when it lacks one, or in a market, where each is bought by itself. */
  odds: number | null;
  /** The legs it has no price of, by their place in the parlay (from 0). */
  missing: number[];
}

/** In which of the reader's a parlay can be put together: each with every leg says what it pays, and any other what it lacks. */
export function wholeParlay(
  priced: {
    houses?:
      | readonly {
          bookmaker_id: number;
          odds: readonly (string | null)[];
          total?: string | undefined;
        }[]
      | undefined;
    exchanges?: readonly { key: ExchangeKey; odds: readonly (string | null)[] }[] | undefined;
  },
  legs: number,
  mine: Places,
): Whole[] {
  return mine.all.map((place) => {
    const house =
      place.kind === "house" ? priced.houses?.find((h) => h.bookmaker_id === place.id) : undefined;
    const row =
      place.kind === "house" ? house : priced.exchanges?.find((e) => e.key === place.exchange);
    const odds = Array.from({ length: legs }, (_, i) => toNumber(row?.odds[i] ?? null));
    const missing = odds.flatMap((o, i) => (o === null || o <= 1 ? [i] : []));
    const whole = missing.length === 0 && place.kind === "house";
    return {
      place,
      missing,
      odds: whole
        ? (toNumber(house?.total) ?? odds.reduce<number>((all, o) => all * (o ?? 1), 1))
        : null,
    };
  });
}
