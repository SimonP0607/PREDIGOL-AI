/**
 * Inicio's «Picks del día»: every pick on its full card - the owner's decision of 13-dic-2026 over láminas I01/I06, which drew the
 * best one full and the others compact (UX-315) -, «Ver los N», the way to Picks at the end of the list, and how a price reaches
 * Mi parlay under it.
 */
import { describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import type { DailyItem } from "@/lib/api/v1/types_records";
import { renderPage } from "@/product/match/phaseFixtures";
import { DailySetBlock } from "./DailySetBlock";

setLocale("es");

const item = (rank: number, over: Partial<DailyItem> = {}): DailyItem =>
  ({
    rank,
    pick_id: 100 + rank,
    match: {
      fixture_id: 500 + rank,
      kickoff_at: "2031-06-16T23:30:00Z",
      status_group: "scheduled",
      competition: {
        id: 1,
        name: "Liga BetPlay",
        country: "Colombia",
        logo_url: null,
        flag_url: null,
      },
      home: { id: 10 + rank, name: `Local ${rank}`, logo_url: null },
      away: { id: 20 + rank, name: `Visita ${rank}`, logo_url: null },
      score_home: null,
      score_away: null,
      status_short: "NS",
    },
    market_key: "1X2",
    selection: "Home",
    line: "0",
    stage: "final",
    selected_at: "2031-06-16T12:00:00Z",
    odds: "1.9200",
    bookmaker: null,
    price_at: "2031-06-16T12:00:00Z",
    p_model: "0.5800",
    p_low: "0.5200",
    p_market: "0.5100",
    ev: "0.1140",
    model: null,
    status: "PENDING",
    profit_units: null,
    settled_at: null,
    user_status: "RECOMMENDED",
    status_reason: "approved",
    context_pending: false,
    ...over,
  }) as DailyItem;

const board = (items: DailyItem[]) =>
  ({
    isPending: false,
    isError: false,
    dataUpdatedAt: 0,
    data: {
      data: {
        day: "2031-06-16",
        timezone: "America/Bogota",
        evaluation_mode: false,
        reason: null,
        set: { items },
      },
    },
  }) as never;

describe("Inicio's picks of the day", () => {
  test("every pick on its full card - none compact -, «Ver los N», the way to Picks and the hint", async () => {
    const html = await renderPage(
      <DailySetBlock query={board([item(1), item(2), item(3)])} variant="home" />,
    );
    expect(html.match(/data-testid="daily-item"/g)).toHaveLength(3);
    expect(html).not.toContain('data-compact="true"');
    // each one whole: its selection, PrediGol against the market, and its actions
    expect(html).toContain("Gana Local 2");
    expect(html).toContain("Gana Local 3");
    expect(html.match(/data-testid="pick-probs"/g)).toHaveLength(3);
    expect(html.match(/data-testid="pick-chips"/g)).toHaveLength(3);
    expect(html).toContain("Ver los 3");
    expect(html).toContain('data-testid="daily-all-tile"');
    expect(html).toContain("Ver todos los picks");
    expect(html).toContain('data-testid="daily-hint"');
    expect(html).not.toContain("daily-count");
  });

  test("an evaluation record says so and is never «Recomendado»", async () => {
    const html = await renderPage(
      <DailySetBlock
        query={board([
          item(1, { user_status: "EVALUATION" as DailyItem["user_status"] }),
          item(2, { user_status: "EVALUATION" as DailyItem["user_status"] }),
        ])}
        variant="home"
      />,
    );
    expect(html.match(/data-testid="daily-item"/g)).toHaveLength(2);
    expect(html).not.toContain("Recomendado");
  });
});
