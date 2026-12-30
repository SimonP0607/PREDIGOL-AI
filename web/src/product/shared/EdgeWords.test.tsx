/// <reference types="bun" />
/** «9 puntos más que las casas» (UX-510): the points are those of the two figures as they are written, and nothing is said without an edge. */
import { afterEach, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import { fmtPct } from "@/lib/i18n/format";
import { FIRST_IDEA_PICK } from "@/product/ideas/ideaId";
import { EdgeWords, edgePoints } from "./EdgeWords";

setLocale("es");
afterEach(() => setLocale("es"));

describe("what separates PrediGol from the bookmakers", () => {
  test("the points are the difference of the figures the reader sees", () => {
    expect(edgePoints("0.56", "0.47")).toBe(9);
    // 57,5 % and 52,5 % are written 58 % and 53 %: five points, not «5,0»
    const written = (v: number) => Number.parseInt(fmtPct(v, 0), 10);
    for (const [m, k] of [
      [0.575, 0.525],
      [0.4449, 0.3951],
      [0.615, 0.584],
    ] as const)
      expect(edgePoints(m, k)).toBe(written(m) - written(k));
  });

  test("no edge, or a figure that is missing: nothing", () => {
    expect(edgePoints("0.47", "0.56")).toBeNull();
    expect(edgePoints("0.501", "0.499")).toBeNull();
    expect(edgePoints(null, "0.5")).toBeNull();
    expect(edgePoints("0.5", null)).toBeNull();
    expect(renderToStaticMarkup(<EdgeWords pickId={7} model="0.4" market="0.5" />)).toBe("");
  });

  test("in words, one point in the singular, with its definition one tap away", () => {
    const html = renderToStaticMarkup(<EdgeWords pickId={7} model="0.56" market="0.47" />);
    expect(html).toContain("9 puntos más que las casas");
    expect(html).toContain('data-glossary="edge"');
    expect(renderToStaticMarkup(<EdgeWords pickId={7} model="0.51" market="0.50" />)).toContain(
      "1 punto más que las casas",
    );
    setLocale("en");
    expect(renderToStaticMarkup(<EdgeWords pickId={7} model="0.56" market="0.47" />)).toContain(
      "9 points above the bookmakers",
    );
  });

  test("a pick of its match's reading does not say it: its reasons are what it is for (UX-581)", () => {
    expect(
      renderToStaticMarkup(<EdgeWords pickId={FIRST_IDEA_PICK + 102} model="0.56" market="0.47" />),
    ).toBe("");
  });
});
