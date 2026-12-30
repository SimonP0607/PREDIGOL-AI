/**
 * The words around a pick that comes out of a match's reading (namespace `ideas`, UX-581): they travel with its page and with what is
 * said of it elsewhere, not in the first visit's JS. Translate through this `t`, which adds the namespace before the first lookup.
 */
import { addCatalog, t as translate } from "@/lib/i18n";
import es from "@/locales/es/ideas.json";
import en from "@/locales/en/ideas.json";

const IDEAS_CATALOG = { es, en };

let added = false;

/** `t` of `@/lib/i18n`, with the `ideas` namespace loaded. */
export function t(key: string, vars?: Parameters<typeof translate>[1]): string {
  if (!added) {
    addCatalog("ideas", IDEAS_CATALOG);
    added = true;
  }
  return translate(key, vars);
}

addCatalog("ideas", IDEAS_CATALOG);
