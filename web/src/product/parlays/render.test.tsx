/// <reference types="bun" />
/**
 * REVIEW PREDIGOL, point 15, rendered: every leg says why it is there, and an empty builder says why there is no
 * parlay and what to change - never a padded parlay.
 */
import { describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import type { BuiltParlay } from "@/lib/api/v1/types_builder";
import { LegWhy } from "./LegWhy";
import { NoParlay } from "./BuilderResult";

setLocale("es");
const text = (html: string) => html.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");

describe("why a leg is in the parlay (REVIEW point 15)", () => {
  test("PrediGol against the bookmakers, the prudent end, what it pays against what it is worth, and how many offer it", () => {
    const html = text(
      renderToStaticMarkup(
        <LegWhy
          why={{ p_model: "0.55", p_low: "0.50", p_market: "0.45", odds: "2.30", books: 4 }}
        />,
      ),
    );
    expect(html).toContain("PrediGol le da un 55 %; las casas, un 45 %.");
    expect(html).toContain("Siendo prudentes con nuestro pronóstico, al menos un 50 %.");
    expect(html).toContain("Paga 2,30 y, según las casas, vale 2,22.");
    expect(html).toContain("La ofrecen 4 casas.");
    // each selection says whose odds they are: a parlay's come from several bookmakers
    const at = renderToStaticMarkup(
      <LegWhy why={{ p_model: "0.55", p_market: "0.45", odds: "2.30", bookmaker: "Casa Dos" }} />,
    );
    expect(text(at)).toContain("Paga 2,30 en Casa Dos y, según las casas, vale 2,22.");
    // the words of a statistics book stay out (UX-513)
    expect(html).not.toMatch(/valor esperado|cuota justa|céntimos/i);
  });

  test("the AI's decision only where the reader may see it: its silence is not a line", () => {
    const hidden = text(
      renderToStaticMarkup(
        <LegWhy
          why={{
            p_model: "0.55",
            p_market: "0.45",
            odds: "2.30",
            ai: { decision: null, mode: "shadow", enforced: false, by_llm: false },
          }}
        />,
      ),
    );
    expect(hidden).not.toContain("confirmado");
    expect(hidden).not.toMatch(/revis/i);
    expect(hidden).not.toContain("La ofrece");
    const shown = text(
      renderToStaticMarkup(
        <LegWhy
          why={{
            p_model: "0.55",
            p_market: "0.45",
            odds: "2.30",
            ai: {
              decision: "APPROVE",
              mode: "shadow",
              enforced: false,
              by_llm: true,
              reason: "Bajas confirmadas.",
            },
          }}
        />,
      ),
    );
    expect(shown).toContain("confirmado");
    expect(shown).toContain("Bajas confirmadas.");
  });
});

function empty(reason: BuiltParlay["reason"], extra: Partial<BuiltParlay> = {}): BuiltParlay {
  return {
    status: "no_valid_parlay",
    reason,
    source: "qualified",
    rule_version: "builder-v1",
    parlay_rule: "parlay-v4",
    filters: {
      hours: 24,
      min_legs: 3,
      max_legs: 4,
      markets: [],
      competition_ids: [],
      min_odds: null,
      max_odds: null,
      max_total_odds: "4",
    },
    legs: [],
    combined_odds: null,
    p_all_low: null,
    p_all_market: null,
    expected_log_growth: null,
    risk: null,
    correlated_pairs: 0,
    funnel: { passing: 14, risk: 14, reviewed: 14, matching: 14, combinable: 14, matches: 2 },
    competitions: [],
    markets: [],
    prices_as_of: null,
    generated_at: "2032-08-01T15:00:00Z",
    ...extra,
  };
}

describe("no parlay: why, and what to change (REVIEW point 15)", () => {
  test("the cap on the total odds", () => {
    const html = text(renderToStaticMarkup(<NoParlay body={empty("total_odds_cap")} />));
    expect(html).toContain("No sale un parlay así");
    expect(html).toContain("Con una cuota total de 4 como mucho no caben 3 selecciones");
    expect(html).toContain("Prueba con una cuota total más alta o con menos selecciones.");
  });

  test("too few matches, counted", () => {
    const html = text(renderToStaticMarkup(<NoParlay body={empty("too_few_legs")} />));
    expect(html).toContain("solo hay selecciones de 2 partidos, y pediste 3 como mínimo");
  });

  test("nothing passes the rules: which hours, and come back later", () => {
    const html = text(
      renderToStaticMarkup(
        <NoParlay
          body={empty("no_candidates", {
            funnel: { passing: 0, risk: 0, reviewed: 0, matching: 0, combinable: 0, matches: 0 },
          })}
        />,
      ),
    );
    expect(html).toContain(
      "Ningún partido de las próximas 24 horas cumple lo que pedimos para un pick.",
    );
    expect(html).toContain("Vuelve más tarde");
    expect(html).not.toContain("De 0");
  });

  test("every reason opens the glossary's words behind it (plan UX, A9)", () => {
    const reasons = [
      "no_candidates",
      "no_match",
      "too_few_legs",
      "total_odds_cap",
      "no_growth",
      "risk_cap",
      "not_reviewed",
    ] as const;
    for (const reason of reasons) {
      const html = renderToStaticMarkup(<NoParlay body={empty(reason)} />);
      expect(html, reason).toContain('data-testid="builder-terms"');
      expect(html.match(/data-glossary="/g)?.length ?? 0, reason).toBeGreaterThan(0);
    }
    expect(text(renderToStaticMarkup(<NoParlay body={empty("no_growth")} />))).toContain(
      "Selecciones relacionadas",
    );
  });
});

describe("the risk and context stages, said (REVIEW B1)", () => {
  test("everything above the cap", () => {
    const html = text(
      renderToStaticMarkup(
        <NoParlay
          body={empty("risk_cap", {
            funnel: {
              passing: 9,
              risk: 0,
              reviewed: 0,
              matching: 0,
              combinable: 0,
              matches: 0,
              max_odds: "3.00",
            },
          })}
        />,
      ),
    );
    expect(html).toContain("pagan más de 3,00");
    expect(html).toContain("las cuotas altas pierden dinero");
  });

  test("their news not reviewed yet", () => {
    const html = text(renderToStaticMarkup(<NoParlay body={empty("not_reviewed")} />));
    expect(html).toContain("Todavía no revisamos las noticias de esos partidos");
    expect(html).toContain("Vuelve más tarde");
  });
});
