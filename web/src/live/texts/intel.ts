/** Namespace `intel`: PrediGol Intelligence's own words: matrices, verdicts, states and price clocks. It travels with the screens that use it, not in the first visit's JS (UX-349). */
import { textsOf } from "@/lib/i18n/texts";
import es from "@/locales/es/intel.json";
import en from "@/locales/en/intel.json";

export const INTEL_TEXTS = { intel: { es, en } };

export const { t, translateOr, hasKey } = textsOf(INTEL_TEXTS);
