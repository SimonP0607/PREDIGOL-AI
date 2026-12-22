/// <reference types="bun" />
/** UX-375: the hypotheses of Aprendizaje · Experimentos: what moved each one, and the closed ones folded. */
import { describe, expect, test } from "bun:test";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import type { Hypothesis } from "@/lib/api/v1/types_ai";
import { HypothesesBoard } from "./EvolutionLive";

const hypothesis = (id: number, over: Partial<Hypothesis> = {}): Hypothesis => ({
  id,
  proposed_by: "system",
  title: `Hipótesis ${id}`,
  hypothesis: "algo",
  rationale: "porque sí",
  evidence: {},
  status: "PROPOSED",
  experiment_ids: [],
  created_at: "2026-10-13T07:47:00Z",
  decided_at: null,
  decided_by: null,
  decision_note: null,
  target: "models",
  stage_history: [],
  outcome: null,
  ...over,
});

function html(hypotheses: Hypothesis[]): string {
  setLocale("es");
  return renderToStaticMarkup(
    <QueryClientProvider client={new QueryClient()}>
      <HypothesesBoard hypotheses={hypotheses} />
    </QueryClientProvider>,
  );
}

describe("Aprendizaje · Experimentos: the hypotheses", () => {
  test("the history says the changes of state; the evaluation of each day moves nothing and is not a step", () => {
    const daily = (day: number) => ({
      at: `2026-10-${day}T12:50:00Z`,
      by: null,
      experiment: "cal-logit2-v1",
      note: "ver outcome",
    });
    const markup = html([
      hypothesis(1, {
        status: "INVESTIGATING",
        stage_history: [
          daily(14),
          { from: "PROPOSED", to: "INVESTIGATING", at: "2026-10-15T09:00:00Z", by: 1 },
          daily(16),
          daily(17),
        ],
      }),
      hypothesis(2, { stage_history: [daily(14), daily(15)] }),
    ]);
    const lists = markup.split('aria-label="Historial de etapas"');
    expect(lists).toHaveLength(2);
    expect(lists[1]!.slice(0, lists[1]!.indexOf("</ol>")).match(/<li>/g)).toHaveLength(1);
    expect(lists[1]).toContain("Investigando");
    expect(markup).not.toContain("→");
  });

  test("the closed ones are folded under their count; the ones to decide are in sight", () => {
    const markup = html([
      hypothesis(1),
      hypothesis(2, { status: "ARCHIVED", title: "Guardada en octubre" }),
      hypothesis(3, { status: "REJECTED" }),
    ]);
    expect(markup).toContain("Por decidir · 1");
    expect(markup).toContain("Hipótesis 1");
    expect(markup).toContain("Cerradas · 2</summary>");
    expect(markup).not.toContain("Guardada en octubre");
  });
});
