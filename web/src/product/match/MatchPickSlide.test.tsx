/**
 * The Match Center's pick band (lámina P13, UX-302): a compact card per pick, gold only for what PrediGol recommends, the
 * bookmaker and the edge in one line, the age of the price, and no edge for a price flagged as a data problem.
 */
import { describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import type { PickCard as PickCardData } from "@/lib/api/v1/types_product";
import { renderPage } from "./phaseFixtures";
import type { StartedPick } from "@/lib/api/v1/types_product";
import { MatchPickSlide, TakenPickSlide } from "./MatchPickSlide";

setLocale("es");

const card = (over: Partial<PickCardData> = {}): PickCardData =>
  ({
    pick_id: 81,
    fixture_id: 7,
    kickoff_at: "2031-06-16T15:00:00Z",
    competition: {
      id: 1,
      name: "Liga BetPlay",
      country: "Colombia",
      logo_url: null,
      flag_url: null,
    },
    home: { id: 10, name: "Millonarios", logo_url: null },
    away: { id: 11, name: "Santa Fe", logo_url: null },
    market_key: "1X2",
    selection: "Home",
    line: "0",
    status: "published",
    best_odds: "2.0500",
    bookmaker: "Casa Dos",
    price_at: new Date(Date.now() - 25 * 60e3).toISOString(),
    p_model: "0.5600",
    p_market: "0.4500",
    fair_odds: "1.7800",
    edge: "0.1100",
    ev: "0.1500",
    freshness: "fresh",
    value_now: true,
    value_reason: null,
    user_status: "RECOMMENDED",
    status_reason: "approved",
    context_pending: false,
    ...over,
  }) as PickCardData;

describe("the Match Center's pick band (lámina P13)", () => {
  test("a recommended pick: gold, market, selection, bookmaker and edge, age of the price, its why", async () => {
    const html = await renderPage(<MatchPickSlide pick={card()} />);
    expect(html).toContain('data-recommended="true"');
    expect(html).toContain("surface-gold");
    expect(html).toContain("Gana Millonarios");
    expect(html).toContain("en Casa Dos · 11 puntos más que las casas");
    expect(html).toContain('data-testid="match-pick-price-at"');
    expect(html).toContain('data-testid="why-pick"');
  });

  test("a selection in evaluation keeps the plain card", async () => {
    const html = await renderPage(
      <MatchPickSlide pick={card({ user_status: "EVALUATION" as PickCardData["user_status"] })} />,
    );
    expect(html).not.toContain("surface-gold");
    expect(html).toContain("card-surface");
  });

  test("a price flagged as a data problem says nothing of its edge", async () => {
    const html = await renderPage(
      <MatchPickSlide pick={card({ plausibility: "anomalia_datos" } as Partial<PickCardData>)} />,
    );
    expect(html).toContain("en Casa Dos");
    expect(html).not.toContain("más que las casas");
  });
});

describe("a card whose whole justification is told under the band (UX-431, láminas P22)", () => {
  const why = { verdict: "explicable" as const, es: "Millonarios ganó cinco de cinco.", en: "x" };

  test("without one: its sentence and the button that opens the sheet, as always", async () => {
    const html = await renderPage(<MatchPickSlide pick={card({ why })} />);
    expect(html).toContain("Millonarios ganó cinco de cinco.");
    expect(html).toContain('data-testid="why-pick"');
    expect(html).not.toContain("data-told");
  });

  test("several picks: the card brings its text, the chosen one is marked, and the sentence is not said twice", async () => {
    const choose = () => undefined;
    const chosen = await renderPage(
      <MatchPickSlide pick={card({ why })} below={{ chosen: true, choose }} />,
    );
    expect(chosen).toContain('aria-pressed="true"');
    expect(chosen).toContain('data-told="true"');
    expect(chosen).toContain("outline-primary");
    expect(chosen).not.toContain("Millonarios ganó cinco de cinco.");
    expect(chosen).not.toContain('data-testid="why-pick"');
    const other = await renderPage(
      <MatchPickSlide pick={card({ why })} below={{ chosen: false, choose }} />,
    );
    expect(other).toContain('aria-pressed="false"');
    expect(other).not.toContain("outline-primary");
  });

  test("the match's only pick: nothing to choose, so no button and no mark", async () => {
    const html = await renderPage(
      <MatchPickSlide pick={card({ why })} below={{ chosen: true, choose: null }} />,
    );
    expect(html).not.toContain("why-pick");
    expect(html).not.toContain("outline-primary");
  });
});

const started = (over: Partial<StartedPick> = {}): StartedPick =>
  ({
    ...card(),
    created_at: "2031-06-16T12:00:00Z",
    taken_at: "2031-06-16T12:11:00Z",
    odds_taken: "2.0500",
    evaluations: 1,
    phase: "finished",
    status_short: "FT",
    live_minute: null,
    live_extra: null,
    live_home: 2,
    live_away: 1,
    score_home: 2,
    score_away: 1,
    result_status: "win",
    profit_units: "1.0500",
    settled_at: "2031-06-16T17:00:00Z",
    review_reason: null,
    near_close_odds: null,
    line_value: null,
    ...over,
  }) as unknown as StartedPick;

describe("the picks taken before kick-off (láminas P14/P15)", () => {
  test("settled: its result and units, the price and hour it was taken, gold when it was a recommendation", async () => {
    const html = await renderPage(<TakenPickSlide pick={started()} />);
    expect(html).toContain('data-result="win"');
    expect(html).toContain("surface-gold");
    expect(html).toContain('data-testid="taken-pick-at"');
    expect(html).toContain("2,05");
    expect(html).toContain("en Casa Dos · 11 puntos más que las casas");
  });

  test("the owner's shadow preview is never gold", async () => {
    const html = await renderPage(<TakenPickSlide pick={started()} shadow />);
    expect(html).not.toContain("surface-gold");
  });
});
