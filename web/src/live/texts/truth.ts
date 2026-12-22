/** Namespace `truth`: the truth of the data: datasets, odds coverage and validation. It travels with the screens that use it, not in the first visit's JS (UX-349). */
import { textsOf } from "@/lib/i18n/texts";
import es from "@/locales/es/truth.json";
import en from "@/locales/en/truth.json";

export const TRUTH_TEXTS = { truth: { es, en } };

export const { t, translateOr, hasKey } = textsOf(TRUTH_TEXTS);
