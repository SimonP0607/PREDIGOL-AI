/**
 * The words of the «Por qué estas dos» of the reader (namespace `parlaywhy`): they travel in the Parlays page chunk, not in the first
 * visit's JS.
 */
import { addCatalog, t as translate } from "@/lib/i18n";
import es from "@/locales/es/parlaywhy.json";
import en from "@/locales/en/parlaywhy.json";

export const PARLAY_WHY_CATALOG = { es, en };

let added = false;

/** `t` of `@/lib/i18n`, with the `parlaywhy` namespace loaded. */
export function t(key: string, vars?: Parameters<typeof translate>[1]): string {
  if (!added) {
    addCatalog("parlaywhy", PARLAY_WHY_CATALOG);
    added = true;
  }
  return translate(key, vars);
}

addCatalog("parlaywhy", PARLAY_WHY_CATALOG);
