/**
 * The words of one news item's page (namespace `newsitem`, maqueta 09): they travel with that page's chunk, not in the first
 * visit's JS. Translate through this `t`, which adds the namespace before the first lookup.
 */
import { addCatalog, t as translate } from "@/lib/i18n";
import es from "@/locales/es/newsitem.json";
import en from "@/locales/en/newsitem.json";

export const NEWSITEM_CATALOG = { es, en };

let added = false;

/** `t` of `@/lib/i18n`, with the `newsitem` namespace loaded. */
export function t(key: string, vars?: Parameters<typeof translate>[1]): string {
  if (!added) {
    addCatalog("newsitem", NEWSITEM_CATALOG);
    added = true;
  }
  return translate(key, vars);
}

addCatalog("newsitem", NEWSITEM_CATALOG);
