/// <reference types="bun" />
/**
 * The owner's «Explicación guardada» (IA-251/IA-255): drawn from Intelligence's three synthetic examples (`backend/docs/owner/
 * ejemplos_explicaciones`, labelled `synthetic`), so each verdict is seen exactly as the contract writes it.
 */
import { afterEach, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import type { KeptExplanation } from "@/lib/api/v1/types_kept_explanation";
import { setLocale } from "@/lib/i18n";
import explicable from "./fixtures/kept_explicable.json";
import conflicto from "./fixtures/kept_en_conflicto.json";
import sinRespaldo from "./fixtures/kept_sin_respaldo.json";
import { KeptExplanationCard } from "./KeptExplanation";
import { conflictCodes, partOf, statementText } from "./keptModel";

type Example = {
  synthetic: boolean;
  label: string;
  verdict_expected: string;
  explanation: KeptExplanation["explanation"];
  basic_chronicle: KeptExplanation["basic"];
};

function rowOf(ex: Example, over: Partial<KeptExplanation> = {}): KeptExplanation {
  return {
    version: "pick-explanation-kept-v1",
    kept_before_kickoff: true,
    pick_id: ex.explanation.pick_id,
    fixture_id: ex.explanation.fixture_id,
    home: "Alfa",
    away: "Beta",
    kickoff_at: "2026-12-04T18:00:00Z",
    market_key: "1X2",
    selection: "Home",
    line: 0,
    odds: 2.6,
    decided_at: "2026-12-04T07:00:00Z",
    built_at: "2026-12-04T07:05:00Z",
    verdict: ex.explanation.verdict,
    conflicts: ex.explanation.conflicts,
    rebuildable: true,
    explanation: ex.explanation,
    basic: ex.basic_chronicle,
    ...over,
  };
}

const EXAMPLES: [string, Example][] = [
  ["explicable", explicable as unknown as Example],
  ["en_conflicto", conflicto as unknown as Example],
  ["sin_respaldo", sinRespaldo as unknown as Example],
];

afterEach(() => setLocale("es"));

describe("the examples Intelligence delivers", () => {
  test("they are labelled synthetic and carry the six parts in order", () => {
    for (const [verdict, ex] of EXAMPLES) {
      expect(ex.synthetic).toBe(true);
      expect(ex.verdict_expected).toBe(verdict);
      expect(ex.explanation.parts.map((p) => p.code)).toEqual([
        "seleccion",
        "fundamento",
        "en_contra",
        "cuota",
        "limites",
        "auditoria",
      ]);
    }
  });
});

describe("the card", () => {
  test("the three lines: what was chosen, what backs it, what goes against it", () => {
    setLocale("es");
    const html = renderToStaticMarkup(<KeptExplanationCard row={rowOf(EXAMPLES[0]![1])} />);
    expect(html).toContain('data-testid="kept-summary"');
    expect(html).toContain('data-line="seleccion"');
    expect(html).toContain("Selección: ");
    expect(html).toContain('data-verdict="explicable"');
    expect(html).toContain("Con respaldo");
    // the whole analysis is on request
    expect(html).not.toContain('data-testid="kept-all"');
    expect(html).toContain("Ver análisis completo");
  });

  test("a conflict is marked in view, with its reasons in words, not codes", () => {
    setLocale("es");
    const html = renderToStaticMarkup(<KeptExplanationCard row={rowOf(EXAMPLES[1]![1])} />);
    expect(html).toContain('data-testid="kept-conflict"');
    expect(html).toContain("la cifra del pick y la cifra única del partido");
    expect(html).toContain("la revisión rebajó el pick");
    expect(html).not.toContain("cifra_distinta");
    expect(html).toContain("En conflicto");
  });

  test("without backing it says so and does not fill the line", () => {
    setLocale("es");
    const ex = EXAMPLES[2]![1];
    const html = renderToStaticMarkup(<KeptExplanationCard row={rowOf(ex)} />);
    const grounds = partOf(ex.explanation.parts, "fundamento").statements[0]!;
    expect(grounds.code).toBe("sin_respaldo");
    expect(html).toContain('data-line="sin_respaldo"');
    expect(html).toContain("Sin respaldo suficiente");
    expect(html).toContain(statementText(grounds, "es").slice(0, 30));
  });

  test("the full analysis lists the five parts, the audit folded apart, and the chronicle", () => {
    setLocale("es");
    const html = renderToStaticMarkup(
      <KeptExplanationCard row={rowOf(EXAMPLES[1]![1])} defaultOpen />,
    );
    for (const code of ["seleccion", "fundamento", "en_contra", "cuota", "limites"]) {
      expect(html).toContain(`data-part="${code}"`);
    }
    expect(html).not.toContain('data-part="auditoria"');
    // the audit is a block apart and folded: a <details> without `open`
    expect(html).toMatch(/<details[^>]*data-testid="kept-audit"/);
    expect(html).not.toMatch(/<details[^>]*open[^>]*data-testid="kept-audit"/);
    expect(html).toContain("Auditoría de la explicación");
    expect(html).toContain('data-testid="kept-chronicle"');
    // every one of the eleven chronicle blocks is there
    expect(html.match(/data-section="/g)?.length).toBe(11);
  });

  test("a fact that goes against the selection is never among the grounds", () => {
    for (const [, ex] of EXAMPLES) {
      const grounds = partOf(ex.explanation.parts, "fundamento").statements;
      expect(grounds.some((s) => s.code === "hecho_en_contra")).toBe(false);
      const against = partOf(ex.explanation.parts, "en_contra").statements;
      expect(against.some((s) => s.code === "hecho_a_favor")).toBe(false);
    }
  });

  test("English and Spanish come written by the contract: the client only chooses", () => {
    const ex = EXAMPLES[0]![1];
    const s = partOf(ex.explanation.parts, "seleccion").statements[0]!;
    expect(statementText(s, "en")).toBe(s.en.trim());
    expect(statementText(s, "es")).toBe(s.es.trim());
    expect(statementText({ ...s, en: "" }, "en")).toBe(s.es.trim());
    setLocale("en");
    const html = renderToStaticMarkup(<KeptExplanationCard row={rowOf(ex)} defaultOpen />);
    expect(html).toContain("Hide the full analysis");
    expect(html).toContain("Audit of the explanation");
  });

  test("an explanation kept after kick-off says it does not count as what was known before", () => {
    setLocale("es");
    const html = renderToStaticMarkup(
      <KeptExplanationCard row={rowOf(EXAMPLES[0]![1], { kept_before_kickoff: false })} />,
    );
    expect(html).toContain('data-testid="kept-late"');
    const normal = renderToStaticMarkup(<KeptExplanationCard row={rowOf(EXAMPLES[0]![1])} />);
    expect(normal).not.toContain('data-testid="kept-late"');
  });

  test("repeated conflict codes are listed once", () => {
    expect(conflictCodes({ conflicts: ["a", "b", "a"] })).toEqual(["a", "b"]);
  });
});
