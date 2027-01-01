/**
 * The words of «Cómo termina» (namespace `outlook`, UX-635): a file of their own, because a club's page says them too and does not carry the
 * rest of a competition's.
 */
import { addCatalog, t as translate } from "@/lib/i18n";
import es from "@/locales/es/outlook.json";
import en from "@/locales/en/outlook.json";

export const OUTLOOK_CATALOG = { es, en };

let added = false;

/** `t` of `@/lib/i18n`, with the `outlook` namespace loaded. */
export function t(key: string, vars?: Parameters<typeof translate>[1]): string {
  if (!added) {
    addCatalog("outlook", OUTLOOK_CATALOG);
    added = true;
  }
  return translate(key, vars);
}

addCatalog("outlook", OUTLOOK_CATALOG);
