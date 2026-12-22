/** Namespace `research`: research: models, rankings and experiments. It travels with the screens that use it, not in the first visit's JS (UX-349). */
import { textsOf } from "@/lib/i18n/texts";
import es from "@/locales/es/research.json";
import en from "@/locales/en/research.json";

export const RESEARCH_TEXTS = { research: { es, en } };

export const { t, translateOr, hasKey } = textsOf(RESEARCH_TEXTS);
