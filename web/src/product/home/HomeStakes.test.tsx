/// <reference types="bun" />
/** The words Inicio's lists of matches share (plan de Inicio, 3.1b): why a match is worth a look, and when it kicks off. */
import { afterEach, beforeEach, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import { setTimeZone } from "@/lib/time";
import { kickoffAt, linesOf, Reasons } from "./HomeStakes";

setLocale("es");
beforeEach(() => setTimeZone("America/Bogota"));
afterEach(() => setTimeZone("UTC"));

/** Saturday 7 November 2026, 15:00 in Bogotá. */
const NOW = Date.parse("2026-11-07T20:00:00Z");
const H = 3_600_000;

describe("the sentences of a match's reasons", () => {
  const final = { code: "final" as const, params: {} };
  const unknown = { code: "tie" as const, params: { home: "Nacional" } };
  const firstLeg = {
    code: "first_leg" as const,
    params: { home: "Nacional", away: "Millonarios", first_home: 1, first_away: 3 },
  };

  test("the ones the client can word, in the server's order", () => {
    expect(linesOf([final, unknown, firstLeg])).toEqual([
      "Es una final.",
      "Vuelta de la eliminatoria. En la ida: Nacional 1, Millonarios 3.",
    ]);
  });

  test("with none, no list at all", () => {
    expect(renderToStaticMarkup(<Reasons reasons={[]} />)).toBe("");
    expect(renderToStaticMarkup(<Reasons reasons={[unknown]} />)).toBe("");
    expect(renderToStaticMarkup(<Reasons reasons={[final]} />)).toContain("Es una final.");
  });
});

test("the kick-off says today, tomorrow or the date", () => {
  expect(kickoffAt(new Date(NOW + H).toISOString(), NOW)).toBe("Hoy · 16:00");
  expect(kickoffAt(new Date(NOW + 26 * H).toISOString(), NOW)).toBe("Mañana · 17:00");
  expect(kickoffAt(new Date(NOW + 60 * H).toISOString(), NOW)).toContain("10 nov");
});
