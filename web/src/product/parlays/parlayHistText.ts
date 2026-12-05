/**
 * The words of the parlay history (lámina L05) (namespace `parlayhist`): they travel in its page chunk, not in the first
 * visit's JS.
 */
import { addCatalog, t as translate } from "@/lib/i18n";
import es from "@/locales/es/parlayhist.json";
import en from "@/locales/en/parlayhist.json";

export const PARLAY_HIST_CATALOG = { es, en };

let added = false;

/** `t` of `@/lib/i18n`, with the `parlayhist` namespace loaded. */
export function t(key: string, vars?: Parameters<typeof translate>[1]): string {
  if (!added) {
    addCatalog("parlayhist", PARLAY_HIST_CATALOG);
    added = true;
  }
  return translate(key, vars);
}

addCatalog("parlayhist", PARLAY_HIST_CATALOG);
