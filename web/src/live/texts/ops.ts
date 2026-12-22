/** Namespace `ops`: the operation: overview, picks, settlement and funnel. It travels with the screens that use it, not in the first visit's JS (UX-349). */
import { textsOf } from "@/lib/i18n/texts";
import es from "@/locales/es/ops.json";
import en from "@/locales/en/ops.json";

export const OPS_TEXTS = { ops: { es, en } };

export const { t, translateOr, hasKey } = textsOf(OPS_TEXTS);
