/**
 * Lámina K01 (UX-310; UX-510): the picks under the day's as a compact table - the pick with its match and when it is played, price,
 * value - and each row opening in place to what it does not say; a price flagged as a data problem says nothing of its value.
 */
import { describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import type { PickCard as PickCardData } from "@/lib/api/v1/types_product";
import { renderPage } from "@/product/match/phaseFixtures";
import { PickDetails } from "./PickDetails";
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

describe("lámina K01 · the table of the picks (UX-310)", () => {
  test("one row per selection with its match, price and value; the cards wait closed", async () => {
    const html = await renderPage(
      <SelectionsTable picks={[card(1), card(2, { plausibility: "anomalia_datos" } as never)]} />,
    );
    expect(html.match(/data-testid="selections-row"/g)).toHaveLength(2);
    expect(html).toContain("Gana Millonarios");
    expect(html).toContain("Millonarios – Santa Fe");
    expect(html).toContain("+15");
    expect(html).toContain("—");
    expect(html).toContain('aria-expanded="false"');
    expect(html).not.toContain('data-testid="pick-card"');
    // its day too: the list goes up to a week, and an hour alone said nothing of which (UX-510)
    expect(html).toMatch(/lun,? 16 jun/);
    // what «Valor» is, one tap away
    expect(html).toContain('data-glossary="expectedValue"');
  });

  test("an open row says what the row does not, and never the pick, its match or its price again (UX-510)", async () => {
    const why = { verdict: "explicable" as const, es: "Millonarios ganó cinco de cinco.", en: "x" };
    const html = await renderPage(
      <PickDetails pick={card(1, { why } as never)} label="Gana Millonarios" />,
    );
    const words = html.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");
    expect(words).toContain("Recomendado");
    expect(words).toContain("Millonarios ganó cinco de cinco.");
    expect(words).toContain("PrediGol 56 % Las casas 45 %");
    expect(words).toContain("11 puntos más que las casas");
    expect(words).toContain("¿Por qué este pick?");
    expect(words).toContain("Abrir partido");
    expect(words).not.toContain("Gana Millonarios");
    expect(words).not.toContain("Santa Fe");
    expect(words).not.toContain("2,05");
    // one question on a card: «Explícame» is inside the sheet
    expect(html).not.toContain("explain-pick");
    const odd = await renderPage(
      <PickDetails pick={card(2, { plausibility: "anomalia_datos" } as never)} label="x" />,
    );
    expect(odd).toContain('data-testid="pick-anomaly"');
    expect(odd).not.toContain("más que las casas");
  });
});
