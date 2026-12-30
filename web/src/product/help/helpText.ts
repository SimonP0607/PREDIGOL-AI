/**
 * What the help says (namespace `helpbook`, UX-570): the answers of its questions, the cards of «Cómo funciona» and the assistant's
 * words. They travel with the pages of the help and not in the first visit's JS: nobody else says them.
 */
import { textsOf } from "@/lib/i18n/texts";
import es from "@/locales/es/helpbook.json";
import en from "@/locales/en/helpbook.json";

export const { t } = textsOf({ helpbook: { es, en } });
