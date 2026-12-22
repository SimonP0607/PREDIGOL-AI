/**
 * A reader downloads the words of their language, not of both (UX-360): Spanish travels in the first visit, because it is the
 * language of nearly everyone and the one a missing key falls back to; English, when it is the reader's.
 */
import { useEffect, useState } from "react";
import { CATALOGS, type Locale } from "./catalogs";

/** Are this language's words here? */
export function hasLanguage(locale: Locale): boolean {
  return locale === "es" || CATALOGS.en["common"] !== undefined;
}

let coming: Promise<void> | null = null;

/** Brings a language's words and resolves when they are in. It rejects when they cannot come; asking again tries again. */
export function loadLanguage(locale: Locale): Promise<void> {
  if (hasLanguage(locale)) return Promise.resolve();
  coming ??= import("./english")
    .then((m) => m.addEnglish())
    .finally(() => {
      coming = null;
    });
  return coming;
}

/**
 * The language to draw: the one asked for once its words are in, and until then the one before it (null at first). If they cannot
 * come (no network, a deploy in between) the page goes on in the language it had, or in Spanish.
 */
export function useLoadedLocale(asked: Locale): Locale | null {
  const [drawn, setDrawn] = useState<Locale | null>(() => (hasLanguage(asked) ? asked : null));
  useEffect(() => {
    let current = true;
    loadLanguage(asked).then(
      () => {
        if (current) setDrawn(asked);
      },
      () => {
        if (current) setDrawn((before) => before ?? "es");
      },
    );
    return () => {
      current = false;
    };
  }, [asked]);
  return drawn;
}
