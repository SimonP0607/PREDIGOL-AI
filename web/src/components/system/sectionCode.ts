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
 * The reason the API wrote, if the reader can read it: in English, and in Spanish what the API says of it (`reason_es`, IA-594) or the reason
 * itself when it is Spanish already. Null when the page's own words are to speak («Todavía no hay nada», UX-518).
 */
export function spokenReason(
  reason: string | null | undefined,
  spanish?: string | null | undefined,
): string | null {
  if (!reason) return null;
  if (getLocale() === "en" || SPANISH.test(reason)) return reason;
  return spanish || null;
}

/**
 * What an audit of the data wrote, in the reader's language: its Spanish when the API has it (`claim_es` beside `claim`, IA-689), and the text as it was
 * written when it has none: an entry of the ledger is never left without words.
 */
export function auditText(written: string, spanish: string | null | undefined): string {
  return getLocale() === "en" ? written : spanish || written;
}
