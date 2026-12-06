/**
 * The words of the selections table in Picks (namespace `selections`): they travel in the Picks chunk, not in the first
 * visit's JS.
 */
import { addCatalog, t as translate } from "@/lib/i18n";
import es from "@/locales/es/selections.json";
import en from "@/locales/en/selections.json";

export const SELECTIONS_CATALOG = { es, en };

let added = false;

/** `t` of `@/lib/i18n`, with the `selections` namespace loaded. */
export function t(key: string, vars?: Parameters<typeof translate>[1]): string {
  if (!added) {
    addCatalog("selections", SELECTIONS_CATALOG);
    added = true;
  }
  return translate(key, vars);
}

addCatalog("selections", SELECTIONS_CATALOG);
