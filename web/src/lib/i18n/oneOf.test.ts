/** «1 partido», never «1 partidos» (UX-562): what goes with a lone 1 is said in the singular, whatever the text was written for. */
import { afterAll, describe, expect, test } from "bun:test";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { setLocale, translate } from "@/lib/i18n";
import { t as readchart } from "@/components/analytics/stats/readText";
import { hasOne, oneOf } from "./oneOf";

afterAll(() => setLocale("es"));

const es = (text: string) => oneOf(text, "es");
const en = (text: string) => oneOf(text, "en");

describe("one of them", () => {
  test("the noun, with what goes with it", () => {
    expect(es("Con 1 partidos.")).toBe("Con 1 partido.");
    expect(es("(1 partidos completos)")).toBe("(1 partido completo)");
    expect(es("1 selecciones · 1 veces · 1 jugadores · 1 meses · 1 tipos")).toBe(
      "1 selección · 1 vez · 1 jugador · 1 mes · 1 tipo",
    );
    expect(es("Llevas 1 días seguidos")).toBe("Llevas 1 día seguido");
    expect(es("Ventaja de 1 puntos porcentuales")).toBe("Ventaja de 1 punto porcentual");
    expect(en("1 matches, 1 full matches, 1 tries and 1 times")).toBe(
      "1 match, 1 full match, 1 try and 1 time",
    );
  });

  test("the words before it", () => {
    expect(es("pases en sus últimos 1 partidos: 0")).toBe("pases en su último partido: 0");
    expect(es("en sus 1 partidos")).toBe("en su único partido");
    expect(es("en sus 1 temporadas")).toBe("en su única temporada");
    expect(es("de los últimos 1 días")).toBe("del último día");
    expect(es("Últimos 1 días")).toBe("Último día");
    expect(es("en las próximas 1 horas")).toBe("en la próxima hora");
    expect(es("Ver las 1 noticias")).toBe("Ver la noticia");
    expect(en("in his last 1 matches")).toBe("in his last match");
    expect(en("of its 1 matches")).toBe("of its only match");
    expect(en("over the last 1 days")).toBe("over the last day");
  });

  test("the verb", () => {
    expect(es("Te quedan 1 intentos.")).toBe("Te queda 1 intento.");
    expect(es("faltan 1")).toBe("falta 1");
    expect(es("faltan 14")).toBe("faltan 14");
    expect(es("faltan 1,5")).toBe("faltan 1,5");
    expect(en("There are 1 matches with")).toBe("There is 1 match with");
  });

  test("some of one: «1 de sus últimos 1» is the last one, and «0 de sus últimos 1» stays", () => {
    expect(es("Titular en 1 de sus últimos 1 partidos.")).toBe("Titular en su último partido.");
    expect(es("Titular en 0 de sus últimos 1 partidos.")).toBe(
      "Titular en 0 de sus últimos 1 partidos.",
    );
    expect(es("0 de 1 partidos")).toBe("0 de 1 partido");
    expect(en("Started 1 of his last 1 matches.")).toBe("Started his last match.");
    expect(en("Started 0 of his last 1 matches.")).toBe("Started 0 of his last 1 matches.");
  });

  test("many, a decimal, a range and what is not counted keep their words", () => {
    for (const text of [
      "Con 11 partidos.",
      "Con 21 partidos.",
      "0,1 goles por partido",
      "1.1 goles",
      "De 0 a 1 goles",
      "0 o 1 goles",
      "1 es del club",
      "de 2 partidos",
    ])
      expect(es(text)).toBe(text);
    expect(en("From 0 to 1 goals")).toBe("From 0 to 1 goals");
  });

  test("it runs in every text, only when one of its figures is a 1", () => {
    expect(hasOne({ n: 1 })).toBe(true);
    expect(hasOne({ n: "1", team: "Junior" })).toBe(true);
    expect(hasOne({ n: 11, team: "1. FC Köln" })).toBe(false);
    setLocale("es");
    expect(readchart("readchart.with", { n: "1" })).toBe("Con 1 partido.");
    expect(readchart("readchart.with", { n: "2" })).toBe("Con 2 partidos.");
    expect(translate("readchart.form", { count: 1, won: 1, drawn: 0, lost: 0, gf: 1, ga: 0 })).toBe(
      "En 1 partido: 1 ganado, 0 empatados y 0 perdidos; 1 gol a favor y 0 en contra.",
    );
    setLocale("en");
    expect(readchart("readchart.with", { n: "1" })).toBe("Over 1 match.");
  });
});

/** The owner's console has words of its own (jobs, runs, cells…), and he reads them many at a time. */
const CONSOLE =
  /^(?:admin|ai|center|emailpreview|intel|memory|ops|parlaylab|pipeline|research|storage|system|truth|usage)\.|\.console\./;

/** Texts whose screen has another one for a single one («El último», «el mejor sin plaza»). */
const ONE_APART = /^competitions\.format\.(?:places\.last|takers\.best\.many)$/;

/** What may follow a lone 1, ends in «s» and is not many of something. */
const NOT_MANY =
  /^(?:es|más|menos|antes|después|los|las|sus|tus|mes|país|mientras|tras|nuestros|pts|vs|confirmamos)$/;

test("no text a reader meets says «1» of many, once filled in", () => {
  const left: string[] = [];
  const dir = join(import.meta.dir, "../../locales/es");
  const walk = (node: unknown, path: string): void => {
    if (node !== null && typeof node === "object") {
      for (const [k, v] of Object.entries(node)) walk(v, `${path}.${k}`);
      return;
    }
    if (typeof node !== "string" || path.endsWith("_other")) return;
    if (CONSOLE.test(path) || ONE_APART.test(path)) return;
    const said = es(node.replace(/\{\w+\}/g, "1"));
    for (const m of said.matchAll(/(?<![\d.,]|\d (?:a|o|y) )1 (\p{L}+s)(?!\p{L})/gu))
      if (!NOT_MANY.test(m[1]!)) left.push(`${path}: ${m[0]}`);
  };
  for (const file of readdirSync(dir))
    walk(JSON.parse(readFileSync(join(dir, file), "utf8")), file.replace(/\.json$/, ""));
  expect(left).toEqual([]);
});
