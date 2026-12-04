/**
 * The words of the competition picker's per-option line (IA-271: matches, and why a competition cannot build a parlay alone),
 * namespace `builderopt`: they travel in the builder's chunk, not in the first visit's JS.
 */
import { addCatalog, t as translate } from "@/lib/i18n";
import es from "@/locales/es/builderopt.json";
import en from "@/locales/en/builderopt.json";

export const BUILDER_OPT_CATALOG = { es, en };

let added = false;

/** `t` of `@/lib/i18n`, with the `builderopt` namespace loaded. */
export function t(key: string, vars?: Parameters<typeof translate>[1]): string {
  if (!added) {
    addCatalog("builderopt", BUILDER_OPT_CATALOG);
    added = true;
  }
  return translate(key, vars);
}

addCatalog("builderopt", BUILDER_OPT_CATALOG);
