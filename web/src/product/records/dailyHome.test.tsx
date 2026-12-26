/**
 * Inicio's picks of the day, under «El día en PrediGol» (UX-506): every pick on its full card - the owner's decision of 13-dic-2026 over
 * láminas I01/I06, which drew the best one full and the others compact (UX-315) -, the way to Picks at the end of the list, how a
 * price reaches Mi parlay under it and, on the reader's own, why it is theirs. A day without picks is said once, above: here
 * there is nothing; a failure is never that nothing.
 */
import { describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import { LiveApiError } from "@/lib/api/v1/client";
import type { RelatedPick } from "@/lib/api/v1/types_me_today";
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

const words = (html: string) =>
  html
    .replace(/<[^>]+>/g, " ")
    .replace(/\s+/g, " ")
    .trim();

describe("Inicio's picks of the day", () => {
  test("every pick on its full card - none compact -, the way to Picks and the hint; its title is the one above", async () => {
    const html = await renderPage(
      <DailySetBlock query={board([item(1), item(2), item(3)])} variant="home" />,
    );
    expect(html.match(/data-testid="daily-item"/g)).toHaveLength(3);
    expect(html).not.toContain('data-compact="true"');
    // each one whole: its selection, PrediGol against the market, and its actions
    expect(html).toContain("Gana Local 2");
    expect(html).toContain("Gana Local 3");
    expect(html.match(/data-testid="pick-probs"/g)).toHaveLength(3);
    expect(html.match(/data-testid="pick-edge"/g)).toHaveLength(3);
    expect(html).toContain('data-testid="daily-all-tile"');
    expect(html).toContain("Ver todos los picks");
    expect(html).toContain('data-testid="daily-hint"');
    // «El día en PrediGol» already says how many and links to them: here the title is only for whoever hears the page
    expect(html).toMatch(/<h2 class="sr-only">[^<]+<\/h2>/);
    expect(html).not.toContain("Ver los 3");
  });

  test("yesterday's picks still to settle keep a title of their own", async () => {
    const html = await renderPage(
      <DailySetBlock query={board([item(1)])} variant="home" title="Los de ayer" />,
    );
    expect(words(html)).toContain("Los de ayer");
    expect(html).not.toContain('class="sr-only">Los de ayer');
  });

  test("the way to Picks closes an odd count of the grid of two, and does not sit alone after an even one", async () => {
    const tile = async (n: number) => {
      const items = Array.from({ length: n }, (_, i) => item(i + 1));
      const html = await renderPage(<DailySetBlock query={board(items)} variant="home" />);
      const all = html.slice(0, html.indexOf('data-testid="daily-all-tile"'));
      return all.slice(all.lastIndexOf("<li"));
    };
    expect(await tile(3)).not.toContain("md:hidden");
    expect(await tile(2)).toContain("md:hidden");
  });

  test("a pick of the reader's says why it is theirs - never one the set gave to another match", async () => {
    const mine = (rank: number, fixture: number): RelatedPick => ({
      rank,
      fixture_id: fixture,
      market_key: "1X2",
      followed: { kind: "team", names: ["Local"] },
      market_followed: false,
    });
    const html = await renderPage(
      <DailySetBlock
        query={board([item(1), item(2)])}
        variant="home"
        mine={
          new Map([
            [1, mine(1, 501)],
            // the set moved between the two answers: rank 2 is another match now
            [2, mine(2, 999)],
          ])
        }
      />,
    );
    expect(html.match(/data-mine="true"/g)).toHaveLength(1);
    expect(html.match(/data-testid="mine-chips"/g)).toHaveLength(1);
    expect(words(html)).toContain("Tu equipo");
    // under its chip the card keeps the height that is left: taking all of it, the sliding row cut its foot
    expect(html).toMatch(/<li [^>]*data-mine="true"[^>]*class="flex [^"]*flex-col[^"]*"/);
    expect(html).toContain('<div class="min-h-0 flex-1">');
  });

  test("a pick whose price now is worth no more than it should is neither gold nor «Recomendado» (UX-510)", async () => {
    const at = (odds: string) => ({ odds, as_of: new Date().toISOString(), freshness: "fresh" });
    // 0.58 × 1.70 = 0.986: it stopped paying more than it is worth
    const lost = await renderPage(
      <DailySetBlock query={board([item(1, { price_now: at("1.70") } as never)])} variant="home" />,
    );
    expect(words(lost)).toContain("A 1,70 ya no paga más de lo que vale.");
    expect(lost).not.toContain('data-gold="true"');
    expect(words(lost)).not.toContain("Recomendado");
    const kept = await renderPage(
      <DailySetBlock query={board([item(1, { price_now: at("1.90") } as never)])} variant="home" />,
    );
    expect(kept).toContain('data-gold="true"');
    expect(words(kept)).toContain("Recomendado");
  });

  test("a day without picks, or one not known yet, leaves nothing here", async () => {
    expect(await renderPage(<DailySetBlock query={board([])} variant="home" />)).toBe("");
    const loading = { isPending: true, isError: false, data: undefined } as never;
    expect(await renderPage(<DailySetBlock query={loading} variant="home" />)).toBe("");
  });

  test("a failure says so, with its reference and a retry: never the nothing of an empty day", async () => {
    const failed = {
      isPending: false,
      isError: true,
      data: undefined,
      error: new LiveApiError("down", 503, "unavailable", "req-88"),
      refetch: () => Promise.resolve(),
    } as never;
    const html = await renderPage(<DailySetBlock query={failed} variant="home" />);
    expect(html).toContain('role="alert"');
    expect(words(html)).toContain("req-88");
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
