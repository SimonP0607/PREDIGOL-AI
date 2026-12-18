/**
 * The words of the player's profile in tabs (namespace `playerprofile`, UX-327): they travel in the profile's chunk, not in
 * the first visit's JS. Translate through this `t`, which adds the namespace before the first lookup; it answers the
 * catalogs' other keys too («profiles.player.age»), so the page uses only this one.
 */
import { addCatalog, t as translate } from "@/lib/i18n";
import es from "@/locales/es/playerprofile.json";
import en from "@/locales/en/playerprofile.json";

export const PLAYER_PROFILE_CATALOG = { es, en };

let added = false;

/** `t` of `@/lib/i18n`, with the `playerprofile` namespace loaded. */
export function t(key: string, vars?: Parameters<typeof translate>[1]): string {
  if (!added) {
    addCatalog("playerprofile", PLAYER_PROFILE_CATALOG);
    added = true;
  }
  return translate(key, vars);
}

addCatalog("playerprofile", PLAYER_PROFILE_CATALOG);
