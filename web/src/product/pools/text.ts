/**
 * The words of «La polla» (namespace `pools`, UX-563): they travel in the chunk of the screen that uses them, not in the first visit's JS
 * (UX-139). Every caller translates through this `t`, which adds the namespace before the first lookup.
 */
import { addCatalog, t as translate } from "@/lib/i18n";
import es from "@/locales/es/pools.json";
import en from "@/locales/en/pools.json";

export const POOLS_CATALOG = { es, en };

let added = false;

/** `t` of `@/lib/i18n`, with the `pools` namespace loaded. */
export function t(key: string, vars?: Parameters<typeof translate>[1]): string {
  if (!added) {
    addCatalog("pools", POOLS_CATALOG);
    added = true;
  }
  return translate(key, vars);
}

addCatalog("pools", POOLS_CATALOG);
