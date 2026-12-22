/** Namespace `referees`: the referees' pages. It travels with the screens that use it, not in the first visit's JS (UX-349). */
import { textsOf } from "@/lib/i18n/texts";
import es from "@/locales/es/referees.json";
import en from "@/locales/en/referees.json";

export const REFEREES_TEXTS = { referees: { es, en } };

export const { t, translateOr, hasKey } = textsOf(REFEREES_TEXTS);
