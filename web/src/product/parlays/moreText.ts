/**
 * The words the Parlays page adds around PrediGol's parlays (namespace `parlaysmore`: progress of a multi-day parlay, what to look
 * at in one, «Copiar», the history link). They travel in the page's chunk, not in the first visit's JS.
 */
import { addCatalog, t as translate } from "@/lib/i18n";
import es from "@/locales/es/parlaysmore.json";
import en from "@/locales/en/parlaysmore.json";

export const PARLAYS_MORE_CATALOG = { es, en };

let added = false;

/** `t` of `@/lib/i18n`, with the `parlaysmore` namespace loaded. */
export function t(key: string, vars?: Parameters<typeof translate>[1]): string {
  if (!added) {
    addCatalog("parlaysmore", PARLAYS_MORE_CATALOG);
    added = true;
  }
  return translate(key, vars);
}

addCatalog("parlaysmore", PARLAYS_MORE_CATALOG);
