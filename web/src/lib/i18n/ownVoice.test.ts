/// <reference types="bun" />
/**
 * UX-401 and UX-433: every text of the web speaks for PrediGol (the owner's rule of 23-dic-2026). None names who the data, the searches, the
 * AI, the storage or the mail come from, and none puts on «el proveedor» what is missing or late: it says «cobertura limitada», «todavía no
 * está disponible» or «no hay…», and in the console, where the owner looks after it, «la fuente».
 *
 * Every dictionary of `src/locales` is watched, in both languages, with no exception: a new one is watched from its first day. What the API
 * sends is read by `ownWords.ts` on its way in; its sentences are held by `backend/tests/unit/test_reader_texts_ux401.py`.
 */
import { describe, expect, test } from "bun:test";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";

const ROOT = join(import.meta.dir, "../../locales");
const LOCALES = ["es", "en"] as const;

const PROVIDER =
  /proveedor|provider|api-?\s?football|api-sports|football-data|\bodds api\b|sportmonks|wikidata|anthropic|claude|\bhaiku\b|\bsonnet\b|\bopus\b|openai|\bexa\b|cloudflare|\br2\b|\bsentry\b|\bresend's\b|\bde resend\b/i;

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

describe("the texts speak for PrediGol (UX-401, UX-402, UX-433)", () => {
  test("no text names a data provider nor blames one", () => {
    const found = LOCALES.flatMap((locale) =>
      names
        .flatMap((name) => dictionary(locale, name))
        .filter(([, text]) => PROVIDER.test(said(text)))
        .map(([key, text]) => `${locale}:${key} = ${text}`),
    );
    expect(found).toEqual([]);
  });

  test("the terms catch what was there before, and leave alone what is nobody's name", () => {
    for (const text of [
      "El proveedor todavía no ha publicado las alineaciones.",
      "Fuente: la tabla que entrega el proveedor de datos, por fase.",
      "The provider has not published the line-ups yet.",
      "estadísticas del partido de football-data.co.uk",
      "xG de API-Football",
      "Consumo del proveedor",
      "Exa · búsquedas web",
      "Claude · producción",
      "Llamadas a Opus",
      "Siempre en R2 (bloqueado contra borrado)",
      "Falta la clave o el remitente de Resend.",
      "Búscala en Sentry.",
    ])
      expect(PROVIDER.test(text)).toBe(true);
    for (const text of [
      "Cobertura limitada: no hay alineaciones de este partido.",
      "La fuente aún no ha dicho hoy cuántas quedan.",
      "Resend invitation",
      "Las bajas exactas del partido",
    ])
      expect(PROVIDER.test(text)).toBe(false);
  });
});
