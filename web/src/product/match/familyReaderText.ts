/**
 * The words of the block «Córners, tarjetas y mitades» (namespace `familyreader`, IA-479; UX-334): they travel in the match page's
 * chunk, not in the first visit's JS. Translate through this `t`, which adds the namespace before the first lookup.
 */
import { addCatalog, t as translate } from "@/lib/i18n";
import es from "@/locales/es/familyreader.json";
import en from "@/locales/en/familyreader.json";

export const FAMILY_READER_CATALOG = { es, en };

let added = false;

/** `t` of `@/lib/i18n`, with the `familyreader` namespace loaded. */
export function t(key: string, vars?: Parameters<typeof translate>[1]): string {
  if (!added) {
    addCatalog("familyreader", FAMILY_READER_CATALOG);
    added = true;
  }
  return translate(key, vars);
}

addCatalog("familyreader", FAMILY_READER_CATALOG);
