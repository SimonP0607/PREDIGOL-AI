/** Namespace `system`: the state of the system: jobs, runs, health and data quality. It travels with the screens that use it, not in the first visit's JS (UX-349). */
import { textsOf } from "@/lib/i18n/texts";
import es from "@/locales/es/system.json";
import en from "@/locales/en/system.json";

export const SYSTEM_TEXTS = { system: { es, en } };

export const { t, translateOr, hasKey } = textsOf(SYSTEM_TEXTS);
