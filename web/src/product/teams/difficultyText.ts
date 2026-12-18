/**
 * The words of the block «Dificultad del calendario» (namespace `difficulty`, plan PM, PM-08-05; UX-332): they travel in the team
 * page's chunk, not in the first visit's JS. Translate through this `t`, which adds the namespace before the first lookup.
 */
import { addCatalog, t as translate } from "@/lib/i18n";
import es from "@/locales/es/difficulty.json";
import en from "@/locales/en/difficulty.json";

export const DIFFICULTY_CATALOG = { es, en };

let added = false;

/** `t` of `@/lib/i18n`, with the `difficulty` namespace loaded. */
export function t(key: string, vars?: Parameters<typeof translate>[1]): string {
  if (!added) {
    addCatalog("difficulty", DIFFICULTY_CATALOG);
    added = true;
  }
  return translate(key, vars);
}

addCatalog("difficulty", DIFFICULTY_CATALOG);
