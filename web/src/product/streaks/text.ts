/**
 * The words of «Rachas» (namespace `streaks`, UX-522): they travel in the chunk of the screen that uses them, not in the first visit's JS
 * (UX-139). Every caller translates through this `t`, which adds the namespace before the first lookup.
 */
import { addCatalog, t as translate } from "@/lib/i18n";
import es from "@/locales/es/streaks.json";
import en from "@/locales/en/streaks.json";

export const STREAKS_CATALOG = { es, en };

let added = false;

/** `t` of `@/lib/i18n`, with the `streaks` namespace loaded. */
export function t(key: string, vars?: Parameters<typeof translate>[1]): string {
  if (!added) {
    addCatalog("streaks", STREAKS_CATALOG);
    added = true;
  }
  return translate(key, vars);
}

addCatalog("streaks", STREAKS_CATALOG);
