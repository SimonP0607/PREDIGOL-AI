/// <reference types="bun" />
/**
 * «Pronósticos» (UX-617; Picks, UX-510): each pick is on the page once - the day's are not said again in the lists under them -; with nothing in the next 24
 * hours it looks at the next seven days and says so; a list with nothing to show is not there; and it opens on the reader's own only
 * when there are some.
 */
import { describe, expect, test } from "bun:test";
import type { QueryClient } from "@tanstack/react-query";
import { setLocale } from "@/lib/i18n";
import { live } from "@/lib/api/v1/queries";
import type { PickCard, StartedPick } from "@/lib/api/v1/types_product";
import type { DailyItem } from "@/lib/api/v1/types_records";
import { renderPage } from "@/product/match/phaseFixtures";
import { SlipProvider } from "@/product/records/slip";
import { todayKey } from "@/lib/time";
import { DEFAULT_FILTERS, WINDOWS, toQuery } from "./filters";
import { FILTERS_FROM } from "./MorePicks";
import { PicksPage } from "./PicksPage";
import { item as match } from "@/product/forecasts/fixtures";
import { dayMatchesQuery } from "@/product/matches/query";

setLocale("es");

const KICKOFF = new Date(Date.now() + 3 * 3_600_000).toISOString();
const league = (id: number) => ({
  id,
  name: `Liga ${id}`,
  country: null,
  logo_url: null,
  flag_url: null,
});
const side = (id: number, name: string) => ({ id, name, logo_url: null });

const card = (fixture: number, over: Partial<PickCard> = {}): PickCard =>
  ({
    pick_id: 9000 + fixture,
    fixture_id: fixture,
    kickoff_at: KICKOFF,
    competition: league(1),
    home: side(fixture * 10, `Local ${fixture}`),
    away: side(fixture * 10 + 1, `Visita ${fixture}`),
    market_key: "1X2",
    selection: "Home",
    line: "0",
    best_odds: "2.0500",
    bookmaker: "Casa Dos",
    price_at: new Date().toISOString(),
    p_model: "0.56",
    p_market: "0.47",
    edge: "0.09",
    ev: "0.148",
    freshness: "fresh",
    value_now: true,
    user_status: "RECOMMENDED",
    status_reason: "value",
    context_pending: false,
    ...over,
  }) as PickCard;

/** The same selection as `card(fixture)` in the day's set: another pass, so another `pick_id`. */
const item = (fixture: number): DailyItem => {
  const c = card(fixture);
  return {
    rank: 1,
    pick_id: fixture,
    match: {
      fixture_id: fixture,
      kickoff_at: KICKOFF,
      status_group: "scheduled",
      status_short: "NS",
      phase: "scheduled",
      competition: c.competition,
      home: c.home,
      away: c.away,
      score_home: null,
      score_away: null,
    },
    market_key: "1X2",
    selection: "Home",
    line: "0.00",
    stage: "T-6h",
    selected_at: KICKOFF,
    odds: "2.05",
    bookmaker: "Casa Dos",
    price_at: KICKOFF,
    p_model: "0.56",
    p_low: "0.50",
    p_market: "0.47",
    ev: "0.148",
    model: null,
    status: "PENDING",
    profit_units: null,
    settled_at: null,
    user_status: "RECOMMENDED",
    status_reason: "approved",
    context_pending: false,
  } as unknown as DailyItem;
};

const started = (fixture: number): StartedPick =>
  ({
    ...card(fixture),
    taken_at: KICKOFF,
    odds_taken: "2.05",
    phase: "live",
    status_short: "2H",
    live_minute: 60,
    live_home: 1,
    live_away: 0,
    score_home: null,
    score_away: null,
    result_status: null,
    profit_units: null,
    near_close_odds: null,
  }) as unknown as StartedPick;

const answer = (data: unknown) => ({
  status: "ok",
  data,
  reason: null,
  meta: { data_as_of: null },
});
const board = (picks: PickCard[]) =>
  answer({
    source: "qualified",
    top: [],
    picks,
    competitions: [league(1)],
    markets: [],
    window_hours: 24,
    reason: null,
    withheld: 0,
  });

function page({
  day = [],
  near = [],
  week = [],
  begun = [],
  favorites = null,
  matches = [],
}: {
  day?: DailyItem[];
  near?: PickCard[];
  week?: PickCard[];
  begun?: StartedPick[];
  favorites?: unknown;
  matches?: ReturnType<typeof match>[];
}): Promise<string> {
  const today = todayKey("America/Bogota");
  const node = (
    <SlipProvider>
      <PicksPage />
    </SlipProvider>
  );
  return renderPage(node, (client: QueryClient) => {
    client.setQueryData(
      live.daily(undefined).queryKey,
      answer({
        day: today,
        timezone: "America/Bogota",
        source: "qualified",
        evaluation_mode: false,
        set: { items: day },
        daily_parlay: null,
        multiday_parlay: null,
        reason: null,
      }),
    );
    client.setQueryData(
      live.noPick.queryKey,
      answer({
        day: today,
        state: day.length ? "picks" : "none",
        stage: null,
        reason: day.length ? null : "no_qualified_candidates",
        matches: 9,
      }),
    );
    client.setQueryData(
      live.productPicks(toQuery(DEFAULT_FILTERS), undefined).queryKey,
      board(near),
    );
    client.setQueryData(
      live.productPicks(toQuery({ ...DEFAULT_FILTERS, hours: WINDOWS.at(-1)! }), undefined)
        .queryKey,
      board(week),
    );
    client.setQueryData(live.startedPicks(undefined).queryKey, answer(begun));
    client.setQueryData(dayMatchesQuery(today).queryKey, {
      rows: matches.map((m) => m.match),
      total: matches.length,
      status: "ok",
      generatedAt: KICKOFF,
    });
    client.setQueryData(
      live.favorites.queryKey,
      favorites ?? {
        leagues: [],
        teams: [],
        players: [],
        markets: [],
        suggested: true,
        personalization: true,
      },
    );
  });
}
const rows = (html: string) => html.match(/data-testid="selections-row"/g)?.length ?? 0;

test("the only pick of the day takes the whole row, and there it lays out in two columns (UX-585)", async () => {
  const html = await page({ day: [item(1)] });
  const list = /<div class="([^"]*)" data-testid="daily-list"/.exec(html)?.[1];
  expect(list).toContain("last-child:nth-child(odd)");
  expect(list).toContain("sm:grid-cols-2");
  const card = html.slice(html.indexOf('data-testid="daily-item"'));
  expect(card).toMatch(/^[^>]*class="@container /);
  expect(card).toContain("@[40rem]:grid-cols-2");
});

describe("each pick is on the page once", () => {
  test("a day's pick is not a row of «Más picks con valor», nor one of those that already started", async () => {
    const html = await page({
      day: [item(1), item(2)],
      near: [card(1), card(2), card(3)],
      begun: [started(1), started(4)],
    });
    expect(html.match(/data-testid="daily-item"/g)).toHaveLength(2);
    expect(html).toContain("Más picks con valor");
    expect(rows(html)).toBe(1);
    expect(html).toContain("Gana Local 3");
    expect(html).toContain("Otros picks que ya empezaron");
    expect(html.match(/data-testid="started-match"/g)).toHaveLength(1);
    // another selection of the same match is another pick
    const other = await page({
      day: [item(1)],
      near: [card(1, { market_key: "OU", selection: "Over", line: "2.5" })],
    });
    expect(rows(other)).toBe(1);
  });

  test("without anything else the two lists are not there; the day alone says it", async () => {
    const html = await page({ day: [item(1)], near: [card(1)], begun: [started(1)] });
    expect(html).not.toContain('data-testid="picks-all"');
    expect(html).not.toContain('data-testid="picks-started"');
    const none = await page({});
    expect(none).toContain("Hoy no hay picks");
    expect(none).not.toContain('data-testid="picks-all"');
  });
});

describe("the forecasts of the day (UX-617)", () => {
  const matches = [match(41, "60/25/15"), match(42, "36/33/31")];
  const place = (html: string, id: string) => html.indexOf(`data-testid="${id}"`);

  test("a day without picks: one line says so, and the forecasts are what the page shows", async () => {
    const html = await page({ matches });
    expect(html.match(/data-testid="forecast-row"/g)).toHaveLength(2);
    expect(html).not.toContain('data-testid="daily-set"');
    expect(place(html, "no-pick")).toBeGreaterThan(-1);
    expect(place(html, "no-pick")).toBeLessThan(place(html, "day-forecasts"));
    // the other picks, if any, go after them
    const more = await page({ matches, near: [card(3)] });
    expect(place(more, "day-forecasts")).toBeLessThan(place(more, "picks-all"));
  });

  test("a day with picks: all of them first, and the forecasts under them", async () => {
    const html = await page({ matches, day: [item(1)], near: [card(3)] });
    expect(place(html, "no-pick")).toBe(-1);
    expect(place(html, "daily-set")).toBeLessThan(place(html, "picks-all"));
    expect(place(html, "picks-all")).toBeLessThan(place(html, "day-forecasts"));
    expect(html).toContain("¿Qué es un pick?");
  });
});

describe("«Más picks con valor»", () => {
  test("nothing in the next 24 hours: it looks at the next seven days on its own, and says so", async () => {
    const html = await page({ week: [card(5), card(6)] });
    expect(rows(html)).toBe(2);
    expect(html).toContain("Estos son de los próximos 7 días.");
    expect(await page({ near: [card(3)], week: [card(3), card(5)] })).not.toContain("picks-wide");
  });

  test("the filters come with a list long enough to need them", async () => {
    const some = (n: number) => Array.from({ length: n }, (_, i) => card(20 + i));
    expect(await page({ near: some(FILTERS_FROM - 1) })).not.toContain("picks-filters-sheet-open");
    expect(await page({ near: some(FILTERS_FROM) })).toContain("picks-filters-sheet-open");
  });

  test("it opens on the reader's own when there are some, and on all of them when there are none", async () => {
    const mine = {
      leagues: [],
      teams: [side(30, "Local 3")],
      players: [],
      markets: [],
      suggested: false,
      personalization: true,
    };
    const html = await page({ near: [card(3), card(4), card(5)], favorites: mine });
    expect(html).toContain('data-testid="picks-scope" data-scope="mine"');
    expect(rows(html)).toBe(1);
    const others = await page({ near: [card(4), card(5)], favorites: mine });
    expect(rows(others)).toBe(2);
    expect(others).not.toContain('data-testid="picks-scope"');
    // the leagues suggested to who chose none are nobody's: no switch and no «Sugerida» on every line
    const nobody = await page({
      near: [card(4), card(5, { competition: league(2) })],
      favorites: { ...mine, teams: [], leagues: [league(1)], suggested: true },
    });
    expect(nobody).not.toContain('data-testid="picks-scope"');
    expect(nobody).not.toContain('data-testid="pick-why"');
  });
});
