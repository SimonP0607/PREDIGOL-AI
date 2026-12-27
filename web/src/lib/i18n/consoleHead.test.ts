/// <reference types="bun" />
/** UX-376: the console's pages are titled in the reader's language, with the menu's own words. */
import { describe, expect, test } from "bun:test";
import { readdirSync, readFileSync } from "node:fs";
import en from "@/locales/en/admin.json";
import es from "@/locales/es/admin.json";
import { CONSOLE_TITLES, consoleTitled } from "./consoleHead";

const at = (locale: string) => ({ matches: [{ loaderData: { locale } }] });

describe("the titles of the console", () => {
  test("say the same as the menu, in both languages", () => {
    const words = (nav: Record<string, string>): Record<string, string | undefined> =>
      Object.fromEntries(Object.keys(CONSOLE_TITLES).map((k) => [k, nav[k]]));
    const column = (i: 0 | 1): Record<string, string | undefined> =>
      Object.fromEntries(Object.entries(CONSOLE_TITLES).map(([k, v]) => [k, v[i]]));
    expect(column(0)).toEqual(words(es.nav));
    expect(column(1)).toEqual(words(en.nav));
  });

  test("«Aprendizaje · Consola de PrediGol», in the language the page is served in", () => {
    const head = consoleTitled("learning");
    expect(head(at("es")).meta).toEqual([{ title: "Aprendizaje · Consola de PrediGol" }]);
    expect(head(at("en")).meta).toEqual([{ title: "Learning · PrediGol console" }]);
  });

  test("every page of the console takes its title from here, with nothing else in its head", () => {
    const dir = new URL("../../routes/", import.meta.url);
    const loose = readdirSync(dir)
      .filter((f) => f.startsWith("admin.") && f !== "admin.tsx")
      .filter((f) => {
        const code = readFileSync(new URL(f, dir), "utf8");
        // a page that only sends to another one keeps the console's name
        return !code.includes("consoleTitled(") && !/LegacyRedirect|redirect\(/.test(code);
      });
    expect(loose).toEqual([]);
  });
});
