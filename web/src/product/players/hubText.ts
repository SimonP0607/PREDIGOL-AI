/**
 * The words of «Jugadores» beside «Equipos» (namespace `playershub`, UX-339; lámina J01): they travel with
 * the page «Equipos», not in the first visit's JS. Translate through this `t`, which adds the namespace before the first lookup.
 */
import { addCatalog, t as translate } from "@/lib/i18n";
import es from "@/locales/es/playershub.json";
import en from "@/locales/en/playershub.json";

export const PLAYERS_HUB_CATALOG = { es, en };

let added = false;

/** `t` of `@/lib/i18n`, with the `playershub` namespace loaded. */
export function t(key: string, vars?: Parameters<typeof translate>[1]): string {
  if (!added) {
    addCatalog("playershub", PLAYERS_HUB_CATALOG);
    added = true;
  }
  return translate(key, vars);
}

addCatalog("playershub", PLAYERS_HUB_CATALOG);
