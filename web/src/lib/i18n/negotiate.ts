/**
 * The language of a visitor who has not said one (plan UX, A1, defect F08; UX-638). Spanish whenever the browser lists it, in any place: in
 * Colombia many computers and phones are in English, with «es-CO» second, and their owner was welcomed in English. English only for a
 * browser that has it and no Spanish; Spanish again when it lists neither. The server reads the request's Accept-Language - it writes
 * <html lang>, the page title and its error page - and the browser its own list: the same rule, so both say the same. Whoever wants the
 * other has the switch above every page, and their account's language once they sign in.
 */
import type { Locale } from "./catalogs";

/** Where a browser keeps the language somebody chose in it: the product's switch writes it, and the public page's. */
export const LANG_KEY = "predigol.lang";

const speaks = (tag: string, locale: Locale): boolean =>
  tag === locale || tag.startsWith(`${locale}-`);

/** From the languages a browser lists (`navigator.languages`), whatever their order. */
export function localeFromTags(tags: readonly string[]): Locale {
  const own = tags.map((tag) => tag.trim().toLowerCase());
  if (own.some((tag) => speaks(tag, "es"))) return "es";
  return own.some((tag) => speaks(tag, "en")) ? "en" : "es";
}

export function localeFromAcceptLanguage(header: string | null | undefined): Locale {
  if (!header) return "es";
  const wanted = header.split(",").flatMap((part) => {
    const [tag = "", ...params] = part.trim().split(";");
    const q = params.map((p) => p.trim()).find((p) => p.startsWith("q="));
    // «q=0» is a language they do not want
    return q === undefined || Number(q.slice(2)) > 0 ? [tag] : [];
  });
  return localeFromTags(wanted);
}
