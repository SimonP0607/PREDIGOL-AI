/**
 * The words of the parlay laboratory (namespace `parlaylab`, Intelligence IA-258/IA-260): they travel in the page's chunk, not in the
 * first visit's JS. Translate through this `t`, which adds the namespace before the first lookup.
 */
import { addCatalog, t as translate } from "@/lib/i18n";
import es from "@/locales/es/parlaylab.json";
import en from "@/locales/en/parlaylab.json";

export const PARLAY_LAB_CATALOG = { es, en };

let added = false;

/** `t` of `@/lib/i18n`, with the `parlaylab` namespace loaded; keys carry it (`t("parlaylab.summary.combos")`). */
export function t(key: string, vars?: Parameters<typeof translate>[1]): string {
  if (!added) {
    addCatalog("parlaylab", PARLAY_LAB_CATALOG);
    added = true;
  }
  return translate(key, vars);
}

addCatalog("parlaylab", PARLAY_LAB_CATALOG);
