/**
 * The words of «Qué le sirve» (namespace `serves`, UX-532): they travel in the chunk of the screen that uses them, not in the first
 * visit's JS (UX-139). Every caller translates through this `t`, which adds the namespace before the first lookup.
 */
import { addCatalog, t as translate } from "@/lib/i18n";
import es from "@/locales/es/serves.json";
import en from "@/locales/en/serves.json";

export const SERVES_CATALOG = { es, en };

let added = false;

/** `t` of `@/lib/i18n`, with the `serves` namespace loaded. */
export function t(key: string, vars?: Parameters<typeof translate>[1]): string {
  if (!added) {
    addCatalog("serves", SERVES_CATALOG);
    added = true;
  }
  return translate(key, vars);
}

addCatalog("serves", SERVES_CATALOG);
