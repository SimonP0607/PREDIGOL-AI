/** Namespace `memory`: the memory notes and their entities. It travels with the screens that use it, not in the first visit's JS (UX-349). */
import { textsOf } from "@/lib/i18n/texts";
import es from "@/locales/es/memory.json";
import en from "@/locales/en/memory.json";

export const MEMORY_TEXTS = { memory: { es, en } };

export const { t, translateOr, hasKey } = textsOf(MEMORY_TEXTS);
