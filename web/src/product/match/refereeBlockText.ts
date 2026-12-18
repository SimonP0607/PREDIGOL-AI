/**
 * The words of the block «Árbitro designado» (namespace `refereeblock`, plan PM, PM-08-02; UX-330): they travel in the match page's
 * chunk, not in the first visit's JS. Translate through this `t`, which adds the namespace before the first lookup.
 */
import { addCatalog, t as translate } from "@/lib/i18n";
import es from "@/locales/es/refereeblock.json";
import en from "@/locales/en/refereeblock.json";

export const REFEREE_BLOCK_CATALOG = { es, en };

let added = false;

/** `t` of `@/lib/i18n`, with the `refereeblock` namespace loaded. */
export function t(key: string, vars?: Parameters<typeof translate>[1]): string {
  if (!added) {
    addCatalog("refereeblock", REFEREE_BLOCK_CATALOG);
    added = true;
  }
  return translate(key, vars);
}

addCatalog("refereeblock", REFEREE_BLOCK_CATALOG);
