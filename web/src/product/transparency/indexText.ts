/**
 * The words of the index of «Cómo le va a PrediGol» (UX-253; canvas sheet T08; namespace `transparencyindex`): they travel in
 * the page's own chunk, not in the first visit's JS, which cannot grow (UX-139). Every caller translates through this `t`,
 * which adds the namespace before the first lookup: a call, not an import for its side effect, so the bundler cannot drop it.
 */
import { addCatalog, t as translate } from "@/lib/i18n";
import es from "@/locales/es/transparencyindex.json";
import en from "@/locales/en/transparencyindex.json";

export const TRANSPARENCY_INDEX_CATALOG = { es, en };

let added = false;

/** `t` of `@/lib/i18n`, with the `transparencyindex` namespace loaded. */
export function t(key: string, vars?: Parameters<typeof translate>[1]): string {
  if (!added) {
    addCatalog("transparencyindex", TRANSPARENCY_INDEX_CATALOG);
    added = true;
  }
  return translate(key, vars);
}

addCatalog("transparencyindex", TRANSPARENCY_INDEX_CATALOG);
