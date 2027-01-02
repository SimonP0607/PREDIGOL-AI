/// <reference types="bun" />
import { describe, expect, test } from "bun:test";
import { localeFromAcceptLanguage, localeFromTags } from "./negotiate";

describe("the reader's language from Accept-Language (plan UX, A1, F08)", () => {
  test("Spanish wherever it stands in the list: a computer in English with «es-CO» second (UX-638)", () => {
    expect(localeFromAcceptLanguage("es-CO,es;q=0.9,en;q=0.8")).toBe("es");
    expect(localeFromAcceptLanguage("en-US,en;q=0.9,es-CO;q=0.8,es-MX;q=0.7")).toBe("es");
    expect(localeFromAcceptLanguage("fr-FR,fr;q=0.9,en;q=0.7,es;q=0.5")).toBe("es");
    expect(localeFromAcceptLanguage("es;q=0.4,en;q=0.6")).toBe("es");
  });

  test("English for a browser that has it and no Spanish", () => {
    expect(localeFromAcceptLanguage("en-GB,en;q=0.9")).toBe("en");
    expect(localeFromAcceptLanguage("de-DE,de;q=0.9,en;q=0.7")).toBe("en");
    expect(localeFromAcceptLanguage("en,es;q=0")).toBe("en");
    expect(localeFromAcceptLanguage("EN-us")).toBe("en");
    // «est» is Estonian
    expect(localeFromAcceptLanguage("est,en;q=0.5")).toBe("en");
  });

  test("Spanish when none of ours is asked for, or nothing is said", () => {
    expect(localeFromAcceptLanguage("fr-FR,de;q=0.8")).toBe("es");
    expect(localeFromAcceptLanguage("")).toBe("es");
    expect(localeFromAcceptLanguage(null)).toBe("es");
    expect(localeFromAcceptLanguage("en;q=0")).toBe("es");
    expect(localeFromAcceptLanguage("*")).toBe("es");
  });

  test("the browser's own list follows the same rule", () => {
    expect(localeFromTags(["en-US", "es-CO", "es-MX"])).toBe("es");
    expect(localeFromTags(["en-US"])).toBe("en");
    expect(localeFromTags([])).toBe("es");
  });
});
