/**
 * The line PrediGol Intelligence writes for a match at Inicio (IA-280), in the reader's language: it comes in both, and a page in
 * English used to read the Spanish one (UX-554). In Spanish where there is no other.
 */
import { getLocale } from "@/lib/i18n";

export function lineOf(
  es: string | null | undefined,
  en: string | null | undefined,
): string | null {
  return (getLocale() === "en" ? en : null) || es || null;
}
