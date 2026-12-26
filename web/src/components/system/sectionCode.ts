import { getLocale, hasKey, t } from "@/lib/i18n";

/**
 * The reader's-language text for a section's code (REVIEW 11 Oct 2026, point 8: the API's reasons are
 * English and technical). Null when the code is unknown here - the caller falls back to the API's reason.
 */
export function sectionCodeText(code: string | null | undefined): string | null {
  if (!code) return null;
  const key = `common.sectionCode.${code}`;
  return hasKey(key) || hasKey(key, "en") ? t(key) : null;
}

const SPANISH = /[áéíóúñ¿¡]|(^|\s)(el|la|los|las|de|del|que|una?|en|por|para|con|sin|hay)(\s|$)/i;

/**
 * The reason the API wrote, if the reader can read it: most are English sentences for whoever works on the engine, and in a console in
 * Spanish the page's own words say the same («Todavía no hay nada», UX-518). Null when they are to speak.
 */
export function spokenReason(reason: string | null | undefined): string | null {
  if (!reason) return null;
  return getLocale() === "en" || SPANISH.test(reason) ? reason : null;
}
