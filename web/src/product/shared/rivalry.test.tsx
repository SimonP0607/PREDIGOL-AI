/// <reference types="bun" />
/**
 * UX-412 (the owner's yes of 23-dec-2026): a derby or a clásico is called by its name - in the header of the match with its article, in the
 * list of Partidos as a mark under its teams - and a match without a name says nothing. The names are the ones the backend keeps
 * (`config/competitions/rivalries.yaml`, IA-531): every one of them is read here, so that none reaches a reader cut or half written.
 */
import { afterEach, describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import type { RivalryName } from "@/lib/api/v1/types";
import { setLocale } from "@/lib/i18n";
import type { MatchCtx } from "@/product/match/context";
import { MatchHeader } from "@/product/match/MatchHeader";
import { phaseCtx, renderPage } from "@/product/match/phaseFixtures";
import { rivalryLine, rivalryTag } from "./rivalry";

setLocale("es");
afterEach(() => setLocale("es"));

const SEVILLA: RivalryName = { kind: "derby", es: "el derbi sevillano", en: "the Seville derby" };
const clasico = (es: string, en: string): RivalryName => ({ kind: "classic", es, en });

/** The file a person writes the names in: an entry a line. */
const NAMES = [
  ...readFileSync(
    new URL("../../../../backend/config/competitions/rivalries.yaml", import.meta.url),
    "utf8",
  ).matchAll(/kind: (derby|classic), es: (.+?), en: (.+?), source: \[/g),
].map(([, kind, es, en]) => ({ kind, es, en }) as RivalryName);

describe("the name in a line and in a mark", () => {
  test("with its article in the header, without it in the list", () => {
    expect(rivalryLine({ rivalry: SEVILLA })).toBe("El derbi sevillano");
    expect(rivalryTag({ rivalry: SEVILLA })).toBe("Derbi sevillano");
    setLocale("en");
    expect(rivalryLine({ rivalry: SEVILLA })).toBe("The Seville derby");
    expect(rivalryTag({ rivalry: SEVILLA })).toBe("Seville derby");
  });

  test("the list, where the competition is written above, leaves out whose football it is", () => {
    const superclasico = {
      rivalry: clasico("el superclásico del fútbol argentino", "the Superclásico"),
    };
    expect(rivalryLine(superclasico)).toBe("El superclásico del fútbol argentino");
    expect(rivalryTag(superclasico)).toBe("Superclásico");
    const portuguese = {
      rivalry: clasico("un clásico del fútbol portugués", "a classic of Portuguese football"),
    };
    expect(rivalryLine(portuguese)).toBe("Un clásico del fútbol portugués");
    expect(rivalryTag(portuguese)).toBe("Clásico");
    setLocale("en");
    expect(rivalryLine(portuguese)).toBe("A classic of Portuguese football");
    expect(rivalryTag(portuguese)).toBe("Classic");
  });

  test("a proper name keeps its own article", () => {
    expect(rivalryTag({ rivalry: clasico("El Tráfico", "El Tráfico") })).toBe("El Tráfico");
    setLocale("en");
    const clasicoOfSpain = clasico("el clásico del fútbol español", "El Clásico");
    expect(rivalryTag({ rivalry: clasicoOfSpain })).toBe("El Clásico");
  });

  test("nothing for an ordinary match, nor from an older API", () => {
    expect([rivalryLine({ rivalry: null }), rivalryTag({ rivalry: null })]).toEqual([null, null]);
    expect([rivalryLine({}), rivalryTag({})]).toEqual([null, null]);
  });
});

describe("every name of the list", () => {
  test("is read, in the two languages", () => {
    expect(NAMES.length).toBeGreaterThanOrEqual(300);
  });

  test("opens its line with a capital and stands alone in its mark, short enough for two lines of a phone", () => {
    for (const locale of ["es", "en"] as const) {
      setLocale(locale);
      for (const rivalry of NAMES) {
        const line = rivalryLine({ rivalry }) ?? "";
        const tag = rivalryTag({ rivalry }) ?? "";
        expect(line).toMatch(/^\p{Lu}/u);
        expect(line.toLowerCase()).toBe(rivalry[locale].toLowerCase());
        expect(tag).toMatch(/^[\p{Lu}\d]/u);
        expect(tag).not.toMatch(/^(?:Un|Una|The|An?) |fútbol|football/);
        expect(tag.length).toBeGreaterThanOrEqual(5);
        expect(tag.length).toBeLessThanOrEqual(36);
        for (const word of tag.split(/[\s-]+/)) expect(word.length).toBeLessThanOrEqual(16);
      }
    }
  });
});

describe("the header of the match", () => {
  const header = (match: Partial<MatchCtx["match"]>, phase: MatchCtx["phase"] = "scheduled") => {
    const ctx = phaseCtx(phase);
    return renderPage(<MatchHeader ctx={{ ...ctx, match: { ...ctx.match, ...match } }} />);
  };
  const lines = (html: string) =>
    [...html.matchAll(/data-testid="match-(rivalry|decides)">([^<]*)</g)].map((m) => m[2]);

  test("says the name under the round, before the match and once it is over", async () => {
    expect(lines(await header({ rivalry: SEVILLA }))).toEqual(["El derbi sevillano"]);
    expect(lines(await header({ rivalry: SEVILLA }, "finished"))).toEqual(["El derbi sevillano"]);
  });

  test("with what the tie decides, a line each: first what the match is", async () => {
    const html = await header({
      rivalry: SEVILLA,
      round_name: {
        es: "Final",
        en: "Final",
        decides_es: null,
        decides_en: null,
        decides: "title",
      },
    });
    expect(lines(html)).toEqual(["El derbi sevillano", "Decide el título"]);
  });

  test("nothing where the match has no name", async () => {
    expect(lines(await header({ rivalry: null }))).toEqual([]);
    expect(lines(await header({}))).toEqual([]);
  });
});
