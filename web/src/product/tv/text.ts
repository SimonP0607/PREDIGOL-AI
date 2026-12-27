/** The words of «Dónde verlo» (namespace `tv`, UX-534), with the screen that uses them (UX-139). */
import { addCatalog, t as translate } from "@/lib/i18n";
import es from "@/locales/es/tv.json";
import en from "@/locales/en/tv.json";

export const TV_CATALOG = { es, en };

let added = false;

/** `t` of `@/lib/i18n`, with the `tv` namespace loaded. */
export function t(key: string, vars?: Parameters<typeof translate>[1]): string {
  if (!added) {
    addCatalog("tv", TV_CATALOG);
    added = true;
  }
  return translate(key, vars);
}

addCatalog("tv", TV_CATALOG);
