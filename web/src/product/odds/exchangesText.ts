/**
 * The words of the exchanges beside the houses (namespace `exchanges`, UX-546): they travel with the comparison of the houses, not with the first visit (UX-349).
 */
import es from "@/locales/es/exchanges.json";
import en from "@/locales/en/exchanges.json";
import { textsOf } from "@/lib/i18n/texts";

export const { t } = textsOf({ exchanges: { es, en } });
