/// <reference types="bun" />
/**
 * The rules of Cuotas that are about words and code, not data (plan Cuotas, sections 5 and 8; UX-514):
 *
 * - no text presents a price difference as an advantage («ventaja», «valor», «oportunidad» - a market called «doble oportunidad» aside -
 *   and their English), no urgency, no model figure; «margen» is the bookmaker's cut; «justa» is the market's; what pays more than the
 *   fair price says it compares bookmakers and is not a pick; and no internal term - in both languages, which have the same keys;
 * - gold is Mi parlay's alone, and nothing sparkles;
 * - the list takes its prices from `OddsData`, recharts travels only in the lazily loaded chart, and the in-memory data is for the tests.
 */
import { describe, expect, test } from "bun:test";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import en from "@/locales/en/oddspage.json";
import es from "@/locales/es/oddspage.json";
import type { Catalog } from "@/lib/i18n/catalogs";
import { MOTION, onlyWithMotion } from "./board/motion";

function leaves(node: Catalog, prefix = ""): Array<[string, string]> {
  return Object.entries(node).flatMap(([k, v]): Array<[string, string]> =>
    typeof v === "string" ? [[`${prefix}${k}`, v]] : leaves(v, `${prefix}${k}.`),
  );
}

const texts = { es: leaves(es as Catalog), en: leaves(en as Catalog) };
const textOf = (locale: "es" | "en", key: string) => texts[locale].find(([k]) => k === key)?.[1];

const sources = ["board", "data"].flatMap((dir) =>
  readdirSync(join(import.meta.dir, dir))
    .filter((n) => /\.(ts|tsx)$/.test(n) && !/\.test\.tsx?$/.test(n))
    .map((name) => ({ name, text: readFileSync(join(import.meta.dir, dir, name), "utf8") })),
);

describe("the words of Cuotas", () => {
  test("Spanish and English have the same keys, none empty", () => {
    // the other words a search takes are each language's own, and never shown
    const shown = (l: "es" | "en") => texts[l].map(([k]) => k).filter((k) => !/^also\./.test(k));
    expect(shown("es").sort()).toEqual(shown("en").sort());
    expect([...texts.es, ...texts.en].filter(([, v]) => v.trim() === "")).toEqual([]);
  });

  test("no price difference is an advantage, a value or an opportunity; no urgency, no model figure", () => {
    const banned: Record<"es" | "en", RegExp> = {
      es: /ventaja|\bvalor|oportunidad|chollo|ganga|ahora mismo|no te lo pierdas|seguro|garantiza|valor esperado|\bVE\b|modelo/i,
      en: /advantage|\bvalue|opportunit|bargain|\bedge|right now|don't miss|sure bet|guarantee|expected value|\bEV\b|model/i,
    };
    for (const locale of ["es", "en"] as const) {
      const found = texts[locale]
        // «Doble oportunidad» / «double chance» is a market's name, not a promise
        .map(([k, v]) => [k, v.replace(/doble oportunidad/gi, "")] as const)
        .filter(([, v]) => banned[locale].test(v));
      expect(found).toEqual([]);
    }
  });

  test("«margen» is the bookmaker's cut, never how far a price sits above the fair one", () => {
    const misuse = [...texts.es, ...texts.en].filter(([, v]) =>
      /margen (sobre|que pide|de diferencia)|margin (over|our rule|above)/i.test(v),
    );
    expect(misuse).toEqual([]);
  });

  test("«justa» is the market's, never PrediGol's: what it is, and that paying more than it is not a pick", () => {
    const fairWords = texts.es.filter(([, v]) => /\bjust[ao]s?\b/i.test(v));
    expect(fairWords.length).toBeGreaterThan(5);
    expect(fairWords.filter(([, v]) => /según PrediGol|del modelo|nuestra/i.test(v))).toEqual([]);
    expect(textOf("es", "above.body")).toContain("si las casas no se quedaran con nada");
    expect(textOf("es", "above.body")).toContain("Compara casas; no es un pick");
    expect(textOf("en", "above.body")).toMatch(/not a pick/);
  });

  test("no internal term reaches the reader", () => {
    const internal =
      /\bshadow\b|\bsombra\b|modo (de )?evaluaci[oó]n|evaluation mode|calificad[oa]s?|\bqualified\b|\benforce\b|SUPER_ADMIN|\bUSER\b|tax-v3|book_current|proveedor|provider|servidor|\bserver\b|\bAPI\b|base de datos|database/i;
    expect([...texts.es, ...texts.en].filter(([, v]) => internal.test(v))).toEqual([]);
  });
});

describe("the code of Cuotas", () => {
  test("gold is Mi parlay's: only a price that is in it; no sparkles, no green for a price", () => {
    for (const { name, text } of sources) {
      expect(text, name).not.toMatch(/Sparkles/);
      expect(text, name).not.toMatch(/text-positive/);
      if (name !== "OddsTile.tsx") expect(text, name).not.toMatch(/\bgold\b|-gold/);
    }
    const tile = sources.find((s) => s.name === "OddsTile.tsx")?.text ?? "";
    expect(tile).toMatch(/inSlip\s*\? "border-gold bg-gold/);
  });

  test("the list takes its prices from the data layer; nothing but the tests imports the in-memory data", () => {
    // a match opened reads its own book
    const own = new Set(["apiData.ts", "MatchOdds.tsx", "MatchOddsPage.tsx"]);
    for (const { name, text } of sources) {
      if (!own.has(name)) expect(text, name).not.toMatch(/from "@\/lib\/api\/v1\/queries"/);
      if (name !== "fake.ts") expect(text, name).not.toMatch(/from "(\.\/|\.\.\/data\/)fake"/);
    }
  });

  test("recharts only in the chart, and the chart only through a dynamic import", () => {
    for (const { name, text } of sources) {
      if (name === "MovementChart.tsx") {
        expect(text).toMatch(/from "recharts"/);
        continue;
      }
      expect(text, name).not.toMatch(/recharts/);
      expect(text, name).not.toMatch(/import [^(]*from "\.\/MovementChart"/);
    }
    expect(sources.find((s) => s.name === "MatchOdds.tsx")?.text).toContain(
      'lazily(() => import("./MovementChart"))',
    );
  });

  test("every animation runs only without «reduce motion»", () => {
    for (const [name, classes] of Object.entries(MOTION)) {
      expect(onlyWithMotion(classes), name).toBe(true);
    }
    expect(onlyWithMotion("animate-in fade-in")).toBe(false);
    expect(MOTION.tint).toContain("motion-reduce:hidden");
  });
});
