/**
 * From a market of Cuotas to the same market in the match's «Mercados» (plan Cuotas, phase 6: «Abrir partido» opens the
 * market the reader was looking at). Cuotas names a market by its `tax-v3` key and period (`goals.total`, `1H`); the
 * match's catalogue by `code.period.subject` (`goals_over_under.1H.match`) inside a category. `marketLinks.json` is the
 * table between them, made from the taxonomy (a backend test keeps it in step): only the markets the catalogue structures
 * have a row, and the others open «Mercados» without a market. Read backwards it says how Cuotas names a market of «Mercados»
 * (UX-546): the prices of the exchanges come under those names.
 */
import links from "./marketLinks.json";
import { CATALOG_CATEGORIES, type CatalogCategory } from "@/lib/api/v1/types_market_catalog";

export interface MarketTarget {
  /** The category chip that holds the market. */
  category: CatalogCategory;
  /** The catalogue's key of the market: what the address carries (`?m=`). */
  key: string;
}

/** A market as Cuotas names it. */
export interface TaxMarket {
  market: string;
  period: string;
}

/** The match's own five markets have no key of the catalogue on the page: which one each is. */
const FIVE: Record<string, string> = {
  "1X2": "result_1x2.FT.match",
  OU: "goals_over_under.FT.match",
  BTTS: "goals_btts.FT.match",
  AH: "result_asian_handicap.FT.match",
  DC: "result_double_chance.FT.match",
};

const BY_TAX = new Map<string, MarketTarget>();
const BY_KEY = new Map<string, MarketTarget>();
const TAX_OF = new Map<string, TaxMarket>();

for (const l of links.links) {
  const category = CATALOG_CATEGORIES.find((c) => c === l.category);
  if (!category) continue;
  const target = { category, key: l.catalog };
  BY_TAX.set(`${l.market}|${l.period}`, target);
  BY_KEY.set(l.catalog, target);
  TAX_OF.set(l.catalog, { market: l.market, period: l.period });
}

/** The match's market for a market of Cuotas at a period; null when the catalogue does not structure it. */
export function catalogTarget(marketKey: string, period: string): MarketTarget | null {
  return BY_TAX.get(`${marketKey}|${period}`) ?? null;
}

/** What an address names (`?m=goals_over_under.FT.match`); null for a key the catalogue does not know. */
export function targetOfKey(key: string | null | undefined): MarketTarget | null {
  return key ? (BY_KEY.get(key) ?? null) : null;
}

/** How Cuotas names a market of «Mercados»: one of the match's five by its id, any other by the catalogue's key; null when Cuotas does not have it. */
export function taxOf(view: { id: string; key: string }): TaxMarket | null {
  return TAX_OF.get(view.key || (FIVE[view.id] ?? "")) ?? null;
}
