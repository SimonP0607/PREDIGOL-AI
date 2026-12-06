/**
 * Lámina K01 (UX-310): «Todas las selecciones» as a compact table - selection with its match and hour, price, value - and
 * each row opening in place to its whole card; a price flagged as a data problem says nothing of its value.
 */
import { describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import type { PickCard as PickCardData } from "@/lib/api/v1/types_product";
import { renderPage } from "@/product/match/phaseFixtures";
import { SelectionsTable } from "./SelectionsTable";

setLocale("es");

const card = (id: number, over: Partial<PickCardData> = {}): PickCardData =>
  ({
    pick_id: id,
    fixture_id: 7,
    kickoff_at: "2031-06-16T15:00:00Z",
    competition: { id: 1, name: "Liga", country: "CO", logo_url: null, flag_url: null },
    home: { id: 10, name: "Millonarios", logo_url: null },
    away: { id: 11, name: "Santa Fe", logo_url: null },
    market_key: "1X2",
    selection: "Home",
    line: "0",
    status: "published",
    best_odds: "2.0500",
    bookmaker: "Casa Dos",
    price_at: "2031-06-16T14:00:00Z",
    p_model: "0.56",
    p_market: "0.45",
    fair_odds: "1.78",
    edge: "0.11",
    ev: "0.148",
    freshness: "fresh",
    value_now: true,
    value_reason: null,
    user_status: "RECOMMENDED",
    status_reason: "approved",
    context_pending: false,
    ...over,
  }) as PickCardData;

describe("lámina K01 · Todas las selecciones (UX-310)", () => {
  test("one row per selection with its match, price and value; the cards wait closed", async () => {
    const html = await renderPage(
      <SelectionsTable picks={[card(1), card(2, { plausibility: "anomalia_datos" } as never)]} />,
    );
    expect(html.match(/data-testid="selections-row"/g)).toHaveLength(2);
    expect(html).toContain("Gana Millonarios");
    expect(html).toContain("Millonarios – Santa Fe");
    expect(html).toContain("+14,8");
    expect(html).toContain("—");
    expect(html).toContain('aria-expanded="false"');
    expect(html).not.toContain('data-testid="pick-card"');
    expect(html).toContain("Selección");
  });
});
