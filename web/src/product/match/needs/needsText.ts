/**
 * The words of what each side needs of the other matches (namespace `needs`, UX-409): almost no match has them, so they travel in the
 * chunk of their block and not in the first visit's JS.
 */
import { textsOf } from "@/lib/i18n/texts";
import es from "@/locales/es/needs.json";
import en from "@/locales/en/needs.json";

export const NEEDS_CATALOG = { es, en };
export const { t } = textsOf({ needs: NEEDS_CATALOG });
