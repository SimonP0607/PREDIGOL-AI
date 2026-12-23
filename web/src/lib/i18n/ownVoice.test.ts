/// <reference types="bun" />
/**
 * UX-401: what a reader reads speaks for PrediGol (the owner's rule of 23-dic-2026). No text names a data provider, and none puts on
 * «el proveedor» what is missing or late: it says «cobertura limitada», «todavía no está disponible» or «no hay…».
 *
 * Every dictionary of `src/locales` is watched, in both languages: a new one is watched from its first day. So are the console's screens of
 * matches, competitions, teams, players and markets (UX-402); only the ones where the provider is what the owner runs may name it. The
 * sentences the API writes for a screen are held by `backend/tests/unit/test_reader_texts_ux401.py`.
 */
import { describe, expect, test } from "bun:test";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";

const ROOT = join(import.meta.dir, "../../locales");
const LOCALES = ["es", "en"] as const;

/** The console's dictionaries where the provider is what the owner runs: its key, its quota, its failures, what it sent. */
const OPERATION: ReadonlySet<string> = new Set([
  "ai",
  "ops",
  "storage",
  "system",
  "truth",
  "usage",
]);

/** The same inside the console's other dictionaries: the page System by name, and where each stored row came from. */
const OPERATION_KEYS = [
  "admin.pages.system.description",
  "center.audit.",
  "center.lineage.",
] as const;

const PROVIDER =
  /proveedor|provider|api-?\s?football|api-sports|football-data|\bodds api\b|sportmonks|wikidata/i;

type Node = { readonly [key: string]: string | Node };

function texts(node: Node, prefix: string): Array<readonly [string, string]> {
  return Object.entries(node).flatMap(([k, v]) =>
    typeof v === "string" ? [[`${prefix}${k}`, v] as const] : texts(v, `${prefix}${k}.`),
  );
}

function dictionary(locale: string, name: string): Array<readonly [string, string]> {
  return texts(
    JSON.parse(readFileSync(join(ROOT, locale, `${name}.json`), "utf8")) as Node,
    `${name}.`,
  );
}

const names = readdirSync(join(ROOT, "es")).map((f) => f.replace(/\.json$/, ""));

/** A text as it is read: the name of a hole («{provider_fixture_id}») is nobody's. */
const said = (text: string) => text.replace(/\{\w+\}/g, "");

describe("the texts speak for PrediGol (UX-401, UX-402)", () => {
  test("no text names a data provider nor blames one", () => {
    const found = LOCALES.flatMap((locale) =>
      names
        .filter((name) => !OPERATION.has(name))
        .flatMap((name) => dictionary(locale, name))
        .filter(
          ([key, text]) =>
            PROVIDER.test(said(text)) && !OPERATION_KEYS.some((p) => key.startsWith(p)),
        )
        .map(([key, text]) => `${locale}:${key} = ${text}`),
    );
    expect(found).toEqual([]);
  });

  test("the exempt dictionaries exist, and the terms catch what was there before", () => {
    for (const name of OPERATION) expect(names).toContain(name);
    for (const text of [
      "El proveedor todavía no ha publicado las alineaciones.",
      "Fuente: la tabla que entrega el proveedor de datos, por fase.",
      "The provider has not published the line-ups yet.",
      "estadísticas del partido de football-data.co.uk",
      "xG de API-Football",
    ])
      expect(PROVIDER.test(text)).toBe(true);
    expect(PROVIDER.test("Cobertura limitada: no hay alineaciones de este partido.")).toBe(false);
  });
});
