/**
 * The words of «Tus partidos en tu calendario» (namespace `calendarfeed`, PM-14-06; FE-012): they travel with the profile's chunk, not
 * in the first visit's JS. Translate through this `t`, which adds the namespace before the first lookup.
 */
import { addCatalog, t as translate } from "@/lib/i18n";
import es from "@/locales/es/calendarfeed.json";
import en from "@/locales/en/calendarfeed.json";

export const CALENDAR_FEED_CATALOG = { es, en };

let added = false;

/** `t` of `@/lib/i18n`, with the `calendarfeed` namespace loaded. */
export function t(key: string, vars?: Parameters<typeof translate>[1]): string {
  if (!added) {
    addCatalog("calendarfeed", CALENDAR_FEED_CATALOG);
    added = true;
  }
  return translate(key, vars);
}

addCatalog("calendarfeed", CALENDAR_FEED_CATALOG);
