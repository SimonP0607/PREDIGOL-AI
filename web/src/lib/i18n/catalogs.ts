/**
 * Where the UI strings are, per language and namespace. A key is "<namespace>.<path>", e.g. "nav.home" or "picks.empty.title". The
 * namespaces of the first visit come from spanish.ts and, for a reader who has the product in English, english.ts (`loadLanguage` in
 * languages.ts, UX-360). What only one screen or only the console says travels with that screen instead (`textsOf` in texts.ts,
 * UX-349): its text file adds the namespace, and lazyNamespaces.test.ts checks that whoever uses it imports it. The same keys in both
 * languages (src/lib/i18n/i18n.test.ts checks it).
 */
export type Locale = "es" | "en";

/** Each language named in itself - the same in every language (plan UX, A1, F08: the switch said "ES" / "EN"). */
export const LOCALE_NAMES: Readonly<Record<Locale, string>> = { es: "Español", en: "English" };
export type Catalog = { [key: string]: string | Catalog };

export const CATALOGS: Record<Locale, Catalog> = { es: {}, en: {} };
