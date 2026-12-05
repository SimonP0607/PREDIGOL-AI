/**
 * The Match Center's pick band (lámina P13, UX-302): a compact card per pick, gold only for what PrediGol recommends, the
 * bookmaker and the edge in one line, the age of the price, and no edge for a price flagged as a data problem.
 */
import { describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import type { PickCard as PickCardData } from "@/lib/api/v1/types_product";
import { renderPage } from "./phaseFixtures";
import { MatchPickSlide } from "./MatchPickSlide";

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
    expect(html).toContain("Casa Dos · ventaja +11");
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
    expect(html).toContain("Casa Dos");
    expect(html).not.toContain("ventaja");
  });
});
