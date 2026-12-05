/**
 * The words of the match odds pages (láminas C02 and C04) (namespace `oddspage`): they travel in their page chunk, not in the first
 * visit's JS.
 */
import { addCatalog, t as translate } from "@/lib/i18n";
import es from "@/locales/es/oddspage.json";
import en from "@/locales/en/oddspage.json";

export const ODDS_PAGE_CATALOG = { es, en };

let added = false;

/** `t` of `@/lib/i18n`, with the `oddspage` namespace loaded. */
export function t(key: string, vars?: Parameters<typeof translate>[1]): string {
  if (!added) {
    addCatalog("oddspage", ODDS_PAGE_CATALOG);
    added = true;
  }
  return translate(key, vars);
}

addCatalog("oddspage", ODDS_PAGE_CATALOG);
