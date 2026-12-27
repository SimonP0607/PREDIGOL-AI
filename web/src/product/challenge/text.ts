/**
 * The words of «El reto del día» (namespace `challenge`, UX-526): they travel in the chunk of the screen that uses them, not in the first
 * visit's JS (UX-139). Every caller translates through this `t`, which adds the namespace before the first lookup.
 */
import { addCatalog, t as translate } from "@/lib/i18n";
import es from "@/locales/es/challenge.json";
import en from "@/locales/en/challenge.json";

export const CHALLENGE_CATALOG = { es, en };

let added = false;

/** `t` of `@/lib/i18n`, with the `challenge` namespace loaded. */
export function t(key: string, vars?: Parameters<typeof translate>[1]): string {
  if (!added) {
    addCatalog("challenge", CHALLENGE_CATALOG);
    added = true;
  }
  return translate(key, vars);
}

addCatalog("challenge", CHALLENGE_CATALOG);
