/**
 * The words of Noticias' front page (namespace `newsfront`, maqueta 08): they travel with the news page's chunk, not in the
 * first visit's JS. Translate through this `t`, which adds the namespace before the first lookup.
 */
import { addCatalog, t as translate } from "@/lib/i18n";
import es from "@/locales/es/newsfront.json";
import en from "@/locales/en/newsfront.json";

export const NEWSFRONT_CATALOG = { es, en };

let added = false;

/** `t` of `@/lib/i18n`, with the `newsfront` namespace loaded. */
export function t(key: string, vars?: Parameters<typeof translate>[1]): string {
  if (!added) {
    addCatalog("newsfront", NEWSFRONT_CATALOG);
    added = true;
  }
  return translate(key, vars);
}

addCatalog("newsfront", NEWSFRONT_CATALOG);
