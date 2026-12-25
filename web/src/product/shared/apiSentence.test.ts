/// <reference types="bun" />
/**
 * UX-426: the sentences the API writes only in Spanish («Tabla esperada», «Dificultad del calendario», the figures of a player) are read
 * in the reader's language.
 * They are taken from the backend's own source, so one that changes there without its English is seen here.
 */
import { afterEach, describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { setLocale } from "@/lib/i18n";
import { apiSentence } from "./apiSentence";

afterEach(() => setLocale("es"));

/** The value of a Python constant: one literal, or several joined inside parentheses. */
function constant(path: string, name: string): string {
  const source = readFileSync(
    new URL(`../../../../backend/src/fbi/${path}`, import.meta.url),
    "utf8",
  );
  const at = source.match(
    new RegExp(`^${name}(?:: Final)? = (\\((?:\\s*"[^"\\n]*")+\\)|"[^"\\n]*")`, "m"),
  );
  if (!at) throw new Error(`no ${name} in ${path}`);
  return [...(at[1] as string).matchAll(/"([^"\n]*)"/g)].map((m) => m[1]).join("");
}

const SAID = [
  constant("competitions/expected_table.py", "LABEL"),
  constant("competitions/expected_table.py", "FORMULA"),
  constant("api/contracts/expected_table.py", "NOTE_ES"),
  constant("competitions/schedule_difficulty.py", "FORMULA"),
  constant("api/contracts/schedule_difficulty.py", "NOTE_ES"),
  constant("api/contracts/player_matches.py", "RULE_ES"),
  constant("api/contracts/player_matches.py", "RATING_ES"),
];

describe("UX-426: what the API writes in Spanish, in the reader's language", () => {
  test("in Spanish, as the API says it, with «95 %» in one piece", () => {
    for (const said of SAID) {
      const { text, lang } = apiSentence(said);
      expect(lang, said).toBeUndefined();
      expect(text.replace(/\u00a0/g, " ")).toBe(said);
      expect(text).not.toMatch(/\d %/);
    }
  });

  test("in English, each has its own", () => {
    setLocale("en");
    for (const said of SAID) {
      const { text, lang } = apiSentence(said);
      expect(lang, said).toBeUndefined();
      expect(text).not.toBe(said);
      expect(text).not.toMatch(/[áéíóúñ¿¡]|\b(?:de|los|las|partido|media)\b|\d %/);
    }
  });

  test("a sentence the API changes is shown as it comes, marked as Spanish", () => {
    setLocale("en");
    expect(apiSentence("Otra frase.")).toEqual({ text: "Otra frase.", lang: "es" });
  });
});
