/// <reference types="bun" />
/**
 * Cuotas as a reader gets it, rendered with the in-memory data (UX-514): one list for every market, a league's columns named once; the three
 * main markets a chip each on a phone and side by side on a wide screen; a price that is in «Mi parlay» in gold and one that cannot go in
 * with its reason under the match; and loading, failing and empty without a word that is not true.
 */
import { afterAll, beforeAll, describe, expect, setSystemTime, test } from "bun:test";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import { setLocale } from "@/lib/i18n";
import { setTimeZone } from "@/lib/time";
import { selectionKey, type SlipLeg } from "@/product/records/model";
import { SlipContext, type SlipValue } from "@/product/records/slipContext";
import { FAKE_NOW, fakeOddsData, fakeRows, MARKETS, type FakeOptions } from "../data/fake";
import { oddsLeg } from "../data/legs";
import { placesOf } from "@/product/houses/places";
import { OddsBoard } from "./OddsBoard";
import { DEFAULT_ODDS_STATE, withMarket, type OddsState } from "./state";

setLocale("es");
afterAll(() => setLocale("es"));
// the matches of the fake kick off on its day, and the parlay asks the real clock whether one has started
beforeAll(() => {
  setTimeZone("UTC");
  setSystemTime(FAKE_NOW);
});
afterAll(() => setSystemTime());

function slip(legs: SlipLeg[]): SlipValue {
  return {
    legs,
    has: (key) => legs.some((l) => l.key === key),
    toggle: () => undefined,
    remove: () => undefined,
    clear: () => undefined,
    load: () => undefined,
    undo: null,
    restore: () => undefined,
    open: false,
    setOpen: () => undefined,
    panel: null,
    registerPanel: () => () => undefined,
  };
}

async function draw(node: ReactNode, legs: SlipLeg[]): Promise<string> {
  const router = createRouter({
    routeTree: createRootRoute({
      component: () => (
        <QueryClientProvider client={new QueryClient()}>
          <SlipContext.Provider value={slip(legs)}>{node}</SlipContext.Provider>
        </QueryClientProvider>
      ),
    }),
    history: createMemoryHistory({ initialEntries: ["/odds"] }),
  });
  await router.load();
  return renderToStaticMarkup(<RouterProvider router={router} />);
}

async function page(
  state: Partial<OddsState> = {},
  { wide = false, legs = [], ...o }: FakeOptions & { wide?: boolean; legs?: SlipLeg[] } = {},
) {
  const data = fakeOddsData(o);
  const html = await draw(
    <OddsBoard
      data={data}
      state={{ ...DEFAULT_ODDS_STATE, ...state }}
      onStateChange={() => undefined}
      now={FAKE_NOW}
      wide={wide}
    />,
    legs,
  );
  return { html, data, text: words(html) };
}

/** What is read, by eye or by a screen reader. */
const words = (html: string) =>
  html
    .replace(/<[^>]+>/g, " ")
    .replace(/&nbsp;| /g, " ")
    .replace(/\s+/g, " ");
const count = (html: string, needle: string) => html.split(needle).length - 1;
const rowOf = (html: string, id: number) =>
  html.split('data-testid="odds-row"').find((r) => r.includes(`data-fixture="${id}"`)) ?? "";
const group = (html: string, id: number) =>
  html.split('data-testid="odds-group"').find((g) => g.includes(`data-group="${id}"`)) ?? "";

describe("on a phone", () => {
  test("who wins, league by league: the columns once a league, a match once, and no other market in it", async () => {
    const { html, text } = await page();
    expect(count(html, 'data-testid="odds-row"')).toBe(5);
    expect(count(html, 'data-testid="odds-group"')).toBe(4);
    expect(html).toMatch(/aria-pressed="true"[^>]*data-testid="odds-market-result"/);
    // the names of the columns are for the eye: each price says its own to a screen reader
    const [head = ""] = group(html, 39).split('data-testid="odds-row"');
    expect(count(head, ">Local<")).toBe(1);
    expect(count(rowOf(html, 7820), "min-[310px]:hidden")).toBe(3);
    expect(count(rowOf(html, 7820), 'data-testid="odds-price"')).toBe(3);
    expect(text).toContain("Real Madrid – Sevilla. Real Madrid: ");
    expect(text).toContain("La mejor cuota entre 8 casas");
    // the words that said it was PrediGol's
    expect(text).not.toMatch(/\bvalor\b|según PrediGol|1X2|cotiza/i);
  });

  test("«Goles» is the goals at 2,5 with its other lines; the figure is over the columns", async () => {
    const { html } = await page(withMarket(DEFAULT_ODDS_STATE, "goals.total", { line: "2.5" }));
    expect(html).toMatch(/aria-pressed="true"[^>]*data-testid="odds-market-goals"/);
    expect(html).toContain('data-testid="odds-lines"');
    expect(html).toContain("Más de 2,5");
    expect(html).not.toContain('data-testid="odds-market-heading"');
  });

  test("another market takes the list: its name, what it is about, and that it is only to look at", async () => {
    const { html, text, data } = await page(withMarket(DEFAULT_ODDS_STATE, "corners.total"));
    expect(text).toContain("Córners: más o menos");
    expect(text).toContain("Si habrá más o menos córners que la cifra que elijas.");
    expect(text).toContain("Es solo para consultar: no entra en tu parlay.");
    expect(text).not.toContain("Toca una cuota para llevarla a tu parlay");
    expect(html).toContain('data-testid="odds-periods"');
    expect(data.calls.board.at(-1)).toMatchObject({ market: "corners.total", line: "main" });
    // the way back to the main ones is still there
    expect(html).toContain('data-testid="odds-market-result"');
  });

  test("a long market shows the likeliest of each match and the way to all of them", async () => {
    const { html, text } = await page(withMarket(DEFAULT_ODDS_STATE, "goals.correct_score"));
    expect(count(rowOf(html, 7820), 'data-testid="odds-price"')).toBe(6);
    expect(text).toMatch(/Ver las \d+ : Real Madrid – Sevilla/);
  });
});

describe("on a wide screen", () => {
  test("the three main markets side by side, each named over its columns", async () => {
    const { html, text, data } = await page({}, { wide: true });
    expect(count(rowOf(html, 7820), 'data-testid="odds-price"')).toBe(7);
    expect(text).toContain(
      "Quién gana Local Empate Visitante 2,5 goles Más Menos Ambos marcan Sí No",
    );
    expect(html).toContain('data-testid="odds-search"');
    // a whole day in one answer: a league's count, a search and a filter are of all of it
    expect(data.calls.board.every((q) => q.limit === 200 && q.day === "today")).toBe(true);
  });

  test("by hour: the league under the names, not a column of its own", async () => {
    const { html, text } = await page({ order: "time" }, { wide: true });
    expect(text).toContain("Real Madrid Sevilla La Liga");
    expect(count(html, 'data-testid="odds-group"')).toBe(5);
  });
});

describe("a price", () => {
  test("in «Mi parlay» it is gold, said by its button; another of the same match offers to take its place", async () => {
    const info = MARKETS["result"]!.find((m) => m.key === "result.1x2")!;
    const row = fakeRows("result.1x2", "FT", "main").find((r) => r.fixture_id === 7820)!;
    const leg = oddsLeg(info, "FT", row, row.selections[0]!, "Bet365")!;
    const { html } = await page({}, { legs: [{ ...leg, key: selectionKey(leg) }] });
    const madrid = rowOf(html, 7820);
    expect(count(madrid, "data-in-slip")).toBe(1);
    expect(madrid).toMatch(/aria-pressed="true"/);
    expect(count(madrid, "border-gold bg-gold")).toBe(1);
  });

  test("one that cannot go in is not a button, and its match says why in words", async () => {
    const { html } = await page();
    const late = rowOf(html, 7821);
    expect(late).toContain("Cuotas de hace 7 h: no entran en tu parlay.");
    expect(count(late, 'data-block="stale"')).toBe(3);
    expect(late).not.toContain("aria-pressed");
    const odd = rowOf(html, 7822);
    expect(odd).toContain("está muy por encima de las demás: puede ser un error");
    expect(count(odd, 'data-block="outlier"')).toBe(1);
  });
});

describe("«Pagan más de lo justo»", () => {
  test("one line with how many, after the first league; the list and what it is not, behind it", async () => {
    const { html, text } = await page();
    expect(count(html, 'data-testid="odds-above"')).toBe(1);
    expect(text).toMatch(/\d+ cuotas? pagan? más de lo justo/);
    expect(html.indexOf('data-testid="odds-above"')).toBeGreaterThan(
      html.indexOf('data-testid="odds-row"'),
    );
  });

  test("not among the results of a search, nor beside another market", async () => {
    expect((await page({ q: "madrid" })).html).not.toContain('data-testid="odds-above"');
    expect((await page(withMarket(DEFAULT_ODDS_STATE, "corners.total"))).html).not.toContain(
      'data-testid="odds-above"',
    );
  });
});

describe("the search and the filters", () => {
  test("what they leave, open; how many are on, on their button", async () => {
    const { html, text } = await page({ q: "premier", oddsMin: "1.01" });
    expect(count(html, 'data-testid="odds-row"')).toBe(2);
    expect(html).toContain('data-testid="odds-filters-count"');
    expect(text).toContain("2 filtros");
  });

  test("a market typed as if it were a team is one tap away", async () => {
    const { html, text } = await page({ q: "corners" });
    expect(text).toContain("No es un equipo ni una liga. ¿Buscas este mercado?");
    expect(count(html, 'data-testid="odds-market-hit"')).toBeGreaterThan(0);
    const { text: none } = await page({ q: "zzz" });
    expect(none).toContain("Ningún partido coincide");
    expect(none).toContain("Prueba con otro nombre o quita los filtros.");
  });
});

describe("loading, failing, nothing", () => {
  test("loading: silhouettes, never «no hay»", async () => {
    const { html, text } = await page({}, { pending: true });
    expect(html).toContain("animate-");
    expect(text).not.toMatch(/no hay|ningún/i);
    expect(text).not.toContain("Toca una cuota");
  });

  test("failed with nothing to show: it says so, with a way to try again", async () => {
    const { text } = await page({}, { boardError: "empty" });
    expect(text).toContain("Reintentar");
    expect(text).not.toMatch(/todavía no hay cuotas/i);
  });

  test("a refresh that failed keeps the prices and says they may be old", async () => {
    const { html, text } = await page({}, { boardError: "keep" });
    expect(count(html, 'data-testid="odds-row"')).toBe(5);
    expect(text).toContain("Reintentar");
  });

  test("a day without prices names itself, and the next one that has them", async () => {
    const { text, html } = await page({}, { noneToday: true });
    expect(text).toContain("Todavía no hay cuotas para hoy");
    expect(text).toContain("Aparecen en cuanto las casas las publican.");
    expect(html).toContain('data-testid="odds-next-day"');
    expect(text).toContain("Ver mañana (2)");
    // nothing to tap, nothing that says to
    expect(text).not.toContain("Toca una cuota");
    const cards = withMarket({ ...DEFAULT_ODDS_STATE, day: "today" }, "cards.total");
    const { text: other } = await page(cards, { noneToday: true });
    expect(other).toContain("Hoy ninguna casa ofrece este mercado");
    expect(other).toContain("Ver los principales");
  });

  test("while another day loads the prices before stay, dimmed; another market's never under this one's name", async () => {
    const { html } = await page({ day: "tomorrow" }, { placeholder: true });
    expect(html).toContain('aria-busy="true"');
    expect(count(html, 'data-testid="odds-row"')).toBe(5);
  });
});

test("in English", async () => {
  setLocale("en");
  try {
    const { text } = await page();
    expect(text).toContain("Tap a price to take it to your parlay");
    expect(text).toContain("Home Draw Away");
  } finally {
    setLocale("es");
  }
});

describe("the reader's houses and markets (UX-568)", () => {
  const places = {
    on: true,
    mine: placesOf({
      bookmakers: [{ id: 5, provider_id: 32, name: "Betano", recent: true, licensed: true }],
      exchanges: [{ key: "polymarket", name: "Polymarket", kind: "prediction" }],
    }),
  };

  test("nothing of it while it is off; an invitation to choose while they chose none", async () => {
    const off = await page();
    expect(off.html).not.toContain("odds-houses");
    const none = await page({}, { places: { on: true, mine: null } });
    expect(none.text).toContain("Elige tus casas");
    expect(none.html).toContain('href="/profile/houses"');
    expect(none.html).not.toContain('data-testid="odds-houses"');
  });

  test("everybody's prices until they ask for theirs: the same answer as every reader", async () => {
    const { html, text, data } = await page({}, { places });
    expect(html).toMatch(/aria-checked="true"[^>]*data-testid="odds-houses-all"/);
    expect(text).toContain("La mejor cuota entre 8 casas");
    expect(data.calls.board.every((q) => !q.houses)).toBe(true);
    // chosen in the address, but none kept: everybody's
    const gone = await page({ houses: "mine" }, { places: { on: true, mine: null } });
    expect(gone.data.calls.board.every((q) => !q.houses)).toBe(true);
  });

  test("theirs: what each one pays, what somebody else pays above it, and how many matches theirs do not have", async () => {
    const { html, text, data } = await page({ houses: "mine" }, { places });
    expect(data.calls.board.some((q) => q.houses)).toBe(true);
    expect(text).toContain("Lo que pagan Betano y Polymarket");
    const names = new Set(
      [...html.matchAll(/data-testid="odds-price"[\s\S]*?<\/div>/g)].flatMap(([tile]) =>
        ["Betano", "Polymarket", "Bet365", "Pinnacle", "Unibet"].filter((n) =>
          tile.includes(`>${n}</span>`),
        ),
      ),
    );
    expect([...names].sort()).toEqual(["Betano", "Polymarket"]);
    expect(text).toContain("La mejor en ");
    expect(count(html, 'data-kind="better"') + count(html, 'data-kind="best"')).toBe(
      count(html, 'data-testid="odds-row"'),
    );
    // three at most are named under a match, the rest counted
    const wide = await page({ houses: "mine" }, { places, wide: true });
    const notes = [...wide.html.matchAll(/data-kind="better"[^>]*>([^<]+)</g)].map((m) => m[1]!);
    expect(notes.every((n) => n.split(" · ").length <= 4)).toBe(true);
    expect(notes.some((n) => / · y \d más$/.test(n))).toBe(true);
    const only = { on: true, mine: placesOf({ bookmakers: [], exchanges: [{ key: "kalshi", name: "Kalshi", kind: "prediction" }] }) }; // prettier-ignore
    expect((await page({ houses: "mine" }, { places: only })).text).toContain("Lo que paga Kalshi");
    // a market that only the others price is not «Todavía sin cuotas»
    const three = await page({ houses: "mine" }, { places: only, wide: true });
    expect(count(three.html, 'data-testid="odds-row"')).toBe(3);
    expect(count(three.text, "No está en las tuyas")).toBe(6);
    expect(three.text).not.toContain("Todavía sin cuotas");
    const six = ["Uno", "Dos", "Tres", "Cuatro", "Cinco", "Seis"].map((name, i) => ({ id: i, provider_id: 900 + i, name, recent: true })); // prettier-ignore
    const many = { on: true, mine: placesOf({ bookmakers: six, exchanges: [] }) };
    expect((await page({ houses: "mine" }, { places: many })).text).toContain(
      "Lo que pagan Uno, Dos, Tres y 3 más",
    );
    // which bookmaker pays the most is not asked of theirs
    expect(html).not.toContain("odds-bookmaker");
  });
});
