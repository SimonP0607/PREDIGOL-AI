/**
 * The words of «Mis casas» (namespace `mybooks`, BE-132; láminas U09 y P16): they travel with the profile's and the match
 * page's chunks, not in the first visit's JS. Translate through this `t`, which adds the namespace before the first lookup.
 */
import { addCatalog, t as translate } from "@/lib/i18n";
import es from "@/locales/es/mybooks.json";
import en from "@/locales/en/mybooks.json";

export const MY_BOOKS_CATALOG = { es, en };

let added = false;

/** `t` of `@/lib/i18n`, with the `mybooks` namespace loaded. */
export function t(key: string, vars?: Parameters<typeof translate>[1]): string {
  if (!added) {
    addCatalog("mybooks", MY_BOOKS_CATALOG);
    added = true;
  }
  return translate(key, vars);
}

addCatalog("mybooks", MY_BOOKS_CATALOG);
