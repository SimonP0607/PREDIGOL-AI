/** Namespace `storage`: storage. It travels with the screens that use it, not in the first visit's JS (UX-349). */
import { textsOf } from "@/lib/i18n/texts";
import es from "@/locales/es/storage.json";
import en from "@/locales/en/storage.json";

export const STORAGE_TEXTS = { storage: { es, en } };

export const { t, translateOr, hasKey } = textsOf(STORAGE_TEXTS);
