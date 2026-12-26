/**
 * The words of Cuotas (namespace `oddspage`; UX-514): they travel with its pages, not with the first visit (UX-349). What a price says
 * wherever it goes to «Mi parlay» (`odds.parlay.*`) is in the first visit's own `odds`.
 */
import es from "@/locales/es/oddspage.json";
import en from "@/locales/en/oddspage.json";
import { textsOf } from "@/lib/i18n/texts";

export const { t, translateOr } = textsOf({ oddspage: { es, en } });
