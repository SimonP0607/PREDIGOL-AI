/** Namespace `families`: the families in shadow, which the match page also uses to name a market. It travels with the screens that use it, not in the first visit's JS (UX-349). */
import { textsOf } from "@/lib/i18n/texts";
import es from "@/locales/es/families.json";
import en from "@/locales/en/families.json";

export const FAMILIES_TEXTS = { families: { es, en } };

export const { t, translateOr, hasKey } = textsOf(FAMILIES_TEXTS);
