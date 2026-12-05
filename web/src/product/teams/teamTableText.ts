/**
 * The words of the phase table in a club's profile (namespace `teamtable`): they travel in the profile's chunk, not in the first
 * visit's JS.
 */
import { addCatalog, t as translate } from "@/lib/i18n";
import es from "@/locales/es/teamtable.json";
import en from "@/locales/en/teamtable.json";

export const TEAM_TABLE_CATALOG = { es, en };

let added = false;

/** `t` of `@/lib/i18n`, with the `teamtable` namespace loaded. */
export function t(key: string, vars?: Parameters<typeof translate>[1]): string {
  if (!added) {
    addCatalog("teamtable", TEAM_TABLE_CATALOG);
    added = true;
  }
  return translate(key, vars);
}

addCatalog("teamtable", TEAM_TABLE_CATALOG);
