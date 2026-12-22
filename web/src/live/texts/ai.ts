/** Namespace `ai`: the AI layer: agents, costs, reviews, topics, evolution and memory of matches. It travels with the screens that use it, not in the first visit's JS (UX-349). */
import { textsOf } from "@/lib/i18n/texts";
import es from "@/locales/es/ai.json";
import en from "@/locales/en/ai.json";

export const AI_TEXTS = { ai: { es, en } };

export const { t, translateOr, hasKey } = textsOf(AI_TEXTS);
