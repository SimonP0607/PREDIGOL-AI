/// <reference types="bun" />
/**
 * Plan PM, PM-10-06 (OP-16; FE-004): the reading sentences, word for word (the templates were reviewed by hand: these are their
 * snapshots), the evidence level capped by the sample, the review of the 14 checks, and the card that carries all three.
 */
import { afterAll, describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import { contrast, over, rootTokens } from "@/lib/a11y/contrast";
import {
  CHART_CHECKS,
  cappedLevel,
  readingSentence,
  reviewProblems,
  type ChartReview,
  type Reading,
} from "./evidence";
import { EvidenceChart } from "./EvidenceChart";

afterAll(() => setLocale("es"));

const EIGHT_OF_TEN: Reading = {
  kind: "rate",
  subject: "Ambos marcan",
  k: 8,
  n: 10,
  interval: [0.49, 0.94],
  minSample: 10,
};
const SEASON: Reading = {
  kind: "rate",
  subject: "Más de 2,5 goles",
  k: 21,
  n: 38,
  interval: [0.4, 0.7],
  league: 0.52,
  minSample: 10,
};
const CORNERS: Reading = {
  kind: "mean",
  subject: "Córners a favor",
  value: 5.43,
  n: 38,
  league: 4.9,
  minSample: 10,
};
const THIN: Reading = { kind: "mean", subject: "Tarjetas", value: 2.5, n: 4, minSample: 10 };

const REVIEW: ChartReview = {
  checks: Object.fromEntries(CHART_CHECKS.map((c) => [c, "ok"])) as ChartReview["checks"],
  reviewedBy: "revisión manual",
  reviewedOn: "2026-11-20",
};

describe("reading sentences (snapshots of the reviewed templates)", () => {
  test("Spanish", () => {
    setLocale("es");
    expect(readingSentence(EIGHT_OF_TEN)).toBe(
      "Ambos marcan: 8 de 10 partidos (80\u00a0%). Con más partidos podría estar entre el 49\u00a0% y el 94\u00a0%.",
    );
    expect(readingSentence(SEASON)).toBe(
      "Más de 2,5 goles: 21 de 38 partidos (55\u00a0%); en la liga, 52\u00a0%. Con más partidos podría estar entre el 40\u00a0% y el 70\u00a0%.",
    );
    expect(readingSentence(CORNERS)).toBe(
      "Córners a favor: 5,43 por partido en 38 partidos; en la liga, 4,90.",
    );
    expect(readingSentence(THIN)).toBe(
      "Tarjetas: 2,50 por partido en solo 4 partidos. Son pocos: no es una tendencia.",
    );
    expect(readingSentence({ ...EIGHT_OF_TEN, n: 6, k: 5 })).toBe(
      "Ambos marcan: 5 de 6 partidos. Son pocos: no es una tendencia.",
    );
  });

  test("English", () => {
    setLocale("en");
    expect(readingSentence(EIGHT_OF_TEN)).toBe(
      "Ambos marcan: 8 of 10 matches (80\u00a0%). With more matches it could be between 49\u00a0% and 94\u00a0%.",
    );
    expect(readingSentence(CORNERS)).toBe(
      "Córners a favor: 5.43 per match over 38 matches; in the league, 4.90.",
    );
    setLocale("es");
  });

  test("an interval in 0-100 reads the same as in 0-1", () => {
    setLocale("es");
    expect(readingSentence({ ...EIGHT_OF_TEN, interval: [49, 94] })).toBe(
      readingSentence(EIGHT_OF_TEN),
    );
  });
});

describe("evidence and review", () => {
  test("under the minimum sample a chart is an anecdote, whatever it claims", () => {
    expect(cappedLevel("E2", THIN)).toBe("E0");
    expect(cappedLevel("E1", SEASON)).toBe("E1");
  });

  test("a review must answer the 14 checks, and some always apply", () => {
    expect(CHART_CHECKS).toHaveLength(14);
    expect(reviewProblems(REVIEW)).toEqual([]);
    const static_ = {
      ...REVIEW,
      checks: { ...REVIEW.checks, teclado: "no_aplica", instrucciones: "no_aplica" },
    };
    expect(reviewProblems(static_ as ChartReview)).toEqual([]);
    const skipped = { ...REVIEW, checks: { ...REVIEW.checks, contraste: "no_aplica" } };
    expect(reviewProblems(skipped as ChartReview)).toEqual(["contraste: siempre aplica"]);
    const missing = { ...REVIEW, checks: { ...REVIEW.checks } } as Record<string, unknown>;
    delete (missing["checks"] as Record<string, unknown>)["tabla_equivalente"];
    expect(reviewProblems(missing as unknown as ChartReview)).toEqual([
      "tabla_equivalente: sin revisar",
    ]);
    expect(reviewProblems({ ...REVIEW, reviewedBy: " ", reviewedOn: "20/11" })).toEqual([
      "revisor: vacío",
      "fecha: no es AAAA-MM-DD",
    ]);
  });
});

describe("EvidenceChart", () => {
  test("the sentence as the chart's description and the review's state; the level is the page's, not a word for the reader (UX-505)", () => {
    setLocale("es");
    const html = renderToStaticMarkup(
      <EvidenceChart title="Ambos marcan" evidence="E1" reading={EIGHT_OF_TEN} review={REVIEW}>
        <svg role="img" aria-label="barras" />
      </EvidenceChart>,
    );
    expect(html).toContain('data-evidence="E1"');
    expect(html.replace(/<[^>]+>/g, " ")).not.toMatch(/E1|descriptivo|evidencia|Pocos partidos/);
    const id = /<p id="([^"]+)"/.exec(html)?.[1];
    expect(id).toBeTruthy();
    expect(html).toContain(`aria-describedby="${id}"`);
    expect(html).toContain('data-review="completa"');
    // each figure in one piece (UX-421, UX-427)
    expect(html).toContain('8 de 10 partidos (<span class="whitespace-nowrap">80\u00a0%</span>)');
  });

  test("a thin sample is E0 even when the piece claims more, and the reader is told in words", () => {
    setLocale("es");
    const html = renderToStaticMarkup(
      <EvidenceChart title="Tarjetas" evidence="E2" reading={THIN} review={REVIEW}>
        <svg />
      </EvidenceChart>,
    );
    expect(html).toContain('data-evidence="E0"');
    expect(html).toContain("Pocos partidos");
    expect(html).not.toContain("anécdota");
  });

  test("what happened in one match is said by its figures; the sentence is for who cannot see them (UX-505)", () => {
    const html = renderToStaticMarkup(
      <EvidenceChart
        title="Tiros"
        evidence="E1"
        reading={{ kind: "match", subject: "Tiros de A y B", n: 1, minSample: 1 }}
        review={REVIEW}
      >
        <svg />
      </EvidenceChart>,
    );
    expect(html).toMatch(
      /<p id="[^"]+" class="sr-only">Tiros de A y B: lo que pasó en este partido\.<\/p>/,
    );
    expect(html).not.toContain("Pocos partidos");
  });

  test("«Pocos partidos» and the badges of its family read at 4.5:1 on their card", () => {
    const tok = rootTokens(readFileSync(join(import.meta.dir, "..", "..", "styles.css"), "utf8"));
    const card = tok["card"]!.rgb;
    const pairs: Array<[string, number]> = (["info", "primary", "positive"] as const).map(
      (name) => {
        const c = tok[name]!;
        return [name, contrast(c.rgb, over({ rgb: c.rgb, alpha: 0.14 }, card))];
      },
    );
    pairs.push([
      "neutral",
      contrast(
        tok["foreground-soft"]!.rgb,
        over({ rgb: tok["foreground"]!.rgb, alpha: 0.07 }, card),
      ),
    ]);
    expect(pairs.filter(([, r]) => r < 4.5).map(([n, r]) => `${n}: ${r.toFixed(2)}`)).toEqual([]);
  });
});
