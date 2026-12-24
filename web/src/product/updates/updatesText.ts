/**
 * The words of the entries of Novedades (namespace `updates`, UX-446): what each one says and the way to see it. They travel
 * with the pages that list them - Novedades, and the history of changes of Transparencia - and not in the first visit's JS.
 */
import { textsOf } from "@/lib/i18n/texts";
import es from "@/locales/es/updates.json";
import en from "@/locales/en/updates.json";

export const { t } = textsOf({ updates: { es, en } });
