/** Namespace `catalog`: the catalogue: competitions, teams, players and reference data. It travels with the screens that use it, not in the first visit's JS (UX-349). */
import { textsOf } from "@/lib/i18n/texts";
import es from "@/locales/es/catalog.json";
import en from "@/locales/en/catalog.json";

export const CATALOG_TEXTS = { catalog: { es, en } };

export const { t, translateOr, hasKey } = textsOf(CATALOG_TEXTS);
