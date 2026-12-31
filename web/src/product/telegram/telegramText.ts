/**
 * The words of PrediGol's bot in Telegram, in Ayuda and wherever a page leads to it (namespace `telegram`, UX-537, UX-605): they travel with
 * those pages, not in the first visit's JS. Translate through this `t`, which adds the namespace before the first lookup.
 */
import { addCatalog, t as translate } from "@/lib/i18n";
import es from "@/locales/es/telegram.json";
import en from "@/locales/en/telegram.json";

export const TELEGRAM_CATALOG = { es, en };

let added = false;

/** `t` of `@/lib/i18n`, with the `telegram` namespace loaded. */
export function t(key: string, vars?: Parameters<typeof translate>[1]): string {
  if (!added) {
    addCatalog("telegram", TELEGRAM_CATALOG);
    added = true;
  }
  return translate(key, vars);
}

addCatalog("telegram", TELEGRAM_CATALOG);
