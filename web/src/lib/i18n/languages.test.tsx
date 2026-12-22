/// <reference types="bun" />
/**
 * UX-360: a reader downloads the words of their language. The browser starts with Spanish; English comes when it is the reader's, and
 * until then, or if it cannot come, the page is drawn in Spanish and never with the names of the keys.
 */
import { afterEach, describe, expect, test } from "bun:test";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { renderToStaticMarkup } from "react-dom/server";
import { CATALOGS, type Catalog } from "./catalogs";
import { addEnglish } from "./english";
import { addCatalog, translate } from "./index";
import { hasLanguage, loadLanguage, useLoadedLocale } from "./languages";

const SRC = join(import.meta.dir, "..", "..");

function sources(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return name === "locales" ? [] : sources(path);
    return /\.tsx?$/.test(name) && !/\.test\.tsx?$/.test(name) ? [path] : [];
  });
}

/** The namespaces of the first visit. */
const first = [
  ...readFileSync(join(SRC, "lib/i18n/catalogs.ts"), "utf8").matchAll(/locales\/es\/(\w+)\.json/g),
].map((m) => m[1] as string);

/** As in a browser that has only the first visit's words. */
function withoutEnglish(): void {
  for (const namespace of Object.keys(CATALOGS.en)) delete CATALOGS.en[namespace];
}

const kept: Catalog = { ...CATALOGS.en };
afterEach(() => {
  withoutEnglish();
  Object.assign(CATALOGS.en, kept);
});

function Probe({ asked }: { asked: "es" | "en" }) {
  return <p>{useLoadedLocale(asked) ?? "—"}</p>;
}

describe("the words of the reader's language, and no other's", () => {
  test("no module of the browser brings the English of the first visit: it is asked for", () => {
    expect(first).toContain("common");
    const brings: string[] = [];
    for (const path of sources(SRC)) {
      const name = path.slice(SRC.length + 1);
      if (name === "lib/i18n/english.ts") continue;
      const text = readFileSync(path, "utf8");
      if (/(?:from|import)\s+"[^"]*i18n\/english"|from\s+"\.\/english"/.test(text))
        brings.push(name);
      for (const namespace of first)
        if (text.includes(`locales/en/${namespace}.json`)) brings.push(`${name}: ${namespace}`);
    }
    expect(brings).toEqual(["server.ts"]);
    expect(readFileSync(join(SRC, "server.ts"), "utf8")).toMatch(/^addEnglish\(\);$/m);
  });

  test("English comes when it is asked for, whole", async () => {
    withoutEnglish();
    expect(hasLanguage("es")).toBe(true);
    expect(hasLanguage("en")).toBe(false);
    expect(translate("nav.home", undefined, "en")).toBe("Inicio");
    await loadLanguage("en");
    expect(hasLanguage("en")).toBe(true);
    expect(translate("nav.home", undefined, "en")).toBe("Home");
    expect(first.filter((namespace) => CATALOGS.en[namespace] === undefined)).toEqual([]);
  });

  test("a screen that arrived before keeps its words", () => {
    withoutEnglish();
    addCatalog("ux360", { es: { hi: "Hola" }, en: { hi: "Hello" } });
    addEnglish();
    expect(translate("ux360.hi", undefined, "en")).toBe("Hello");
    delete CATALOGS.es["ux360"];
  });

  test("nothing is drawn in a language whose words are not in", () => {
    expect(renderToStaticMarkup(<Probe asked="en" />)).toBe("<p>en</p>");
    withoutEnglish();
    expect(renderToStaticMarkup(<Probe asked="en" />)).toBe("<p>—</p>");
    expect(renderToStaticMarkup(<Probe asked="es" />)).toBe("<p>es</p>");
  });
});
