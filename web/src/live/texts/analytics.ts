/** Namespace `analytics`: the historical market and its analytics. It travels with the screens that use it, not in the first visit's JS (UX-349). */
import { textsOf } from "@/lib/i18n/texts";
import es from "@/locales/es/analytics.json";
import en from "@/locales/en/analytics.json";

export const ANALYTICS_TEXTS = { analytics: { es, en } };

export const { t, translateOr, hasKey } = textsOf(ANALYTICS_TEXTS);
