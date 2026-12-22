/**
 * The words of a player's card in the line-ups (lámina J05, UX-341) and of the houses behind a price in Cuotas (UX-340) (namespace
 * `matchsheets`): they travel in their pages' chunks, not in the first visit's JS.
 */
import { addCatalog, t as translate } from "@/lib/i18n";
import es from "@/locales/es/matchsheets.json";
import en from "@/locales/en/matchsheets.json";

export const MATCH_SHEETS_CATALOG = { es, en };

let added = false;

/** `t` of `@/lib/i18n`, with the `matchsheets` namespace loaded. */
export function t(key: string, vars?: Parameters<typeof translate>[1]): string {
  if (!added) {
    addCatalog("matchsheets", MATCH_SHEETS_CATALOG);
    added = true;
  }
  return translate(key, vars);
}

addCatalog("matchsheets", MATCH_SHEETS_CATALOG);
