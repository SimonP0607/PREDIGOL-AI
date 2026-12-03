/**
 * The words around the explanation Intelligence kept of a pick (namespace `keptexplanation`, owner's view): they travel in the pick
 * detail's chunk, not in the first visit's JS. Translate through this `t`, which adds the namespace before the first lookup.
 */
import { addCatalog, t as translate } from "@/lib/i18n";
import es from "@/locales/es/keptexplanation.json";
import en from "@/locales/en/keptexplanation.json";

export const KEPT_CATALOG = { es, en };

let added = false;

/** `t` of `@/lib/i18n`, with the `keptexplanation` namespace loaded. */
export function t(key: string, vars?: Parameters<typeof translate>[1]): string {
  if (!added) {
    addCatalog("keptexplanation", KEPT_CATALOG);
    added = true;
  }
  return translate(key, vars);
}

addCatalog("keptexplanation", KEPT_CATALOG);
