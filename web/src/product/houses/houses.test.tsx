/**
 * «Mis casas y mercados» (UX-568, approved by the owner on 27-dic; before, «Mis casas»: UX-336, BE-132, láminas U09 y P16): the houses and the
 * markets a reader uses, chosen once in Perfil, and what each one pays wherever there are odds. A price is never hidden: the best of all stays
 * on the row, and the one Mi parlay takes. Nothing of it while FBI_MY_BOOKS is off.
 */
import { describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import type { BookmakerBadge, ExchangeBadge, FavoritesView } from "@/lib/api/v1/types_favorites";
import type { DayHouses } from "@/lib/api/v1/types_houses";
import { bodyOf, choiceOf } from "@/product/favorites/model";
import { FootballPanel } from "@/product/favorites/FootballPanel";
import { renderPage } from "@/product/match/phaseFixtures";
import { myHouseOf, pricedByMine, type House } from "@/product/match/myBooks";
import { PriceRow } from "@/product/match/prices";
import type { BestPrice } from "@/product/match/model";
import { inSight, offerOf } from "./chooser";
import { HousesPanel } from "./HousesPanel";
import { paidAtMine, PickAtMine, worthOf } from "./PickAtMine";
import { bestOf, paidAt, placesByMatch, placesOf, wholeParlay } from "./places";

setLocale("es");

const book = (id: number, name: string, recent = true, licensed = false): BookmakerBadge => ({
  id,
  provider_id: 100 + id,
  name,
  recent,
  licensed,
});
const KALSHI: ExchangeBadge = { key: "kalshi", name: "Kalshi", kind: "prediction" };
const POLYMARKET: ExchangeBadge = { key: "polymarket", name: "Polymarket", kind: "prediction" };
const SMARKETS: ExchangeBadge = { key: "smarkets", name: "Smarkets", kind: "betting" };

const VIEW: FavoritesView = {
  leagues: [],
  teams: [],
  players: [],
  markets: [],
  suggested: false,
  max_leagues: 10,
  max_teams: 20,
  max_players: 20,
  max_markets: 7,
  personalization: true,
  bookmakers: [book(3, "Casa Tres"), book(2, "Casa Dos"), book(7, "Casa Siete", false)],
  max_bookmakers: 10,
  exchanges: [POLYMARKET],
};
const MINE = placesOf(VIEW)!;

describe("UX-568 · what is the reader's", () => {
  test("their houses and then their markets, in the order they chose; none is null, never an empty list", () => {
    expect(MINE.all.map((p) => p.name)).toEqual([
      "Casa Tres",
      "Casa Dos",
      "Casa Siete",
      "Polymarket",
    ]);
    expect(MINE.providers.get(102)?.name).toBe("Casa Dos");
    expect(MINE.ids.get(2)?.name).toBe("Casa Dos");
    expect(MINE.exchanges.get("polymarket")?.kind).toBe("market");
    expect(placesOf({ bookmakers: [], exchanges: [] })).toBeNull();
    expect(placesOf(undefined)).toBeNull();
    // a save of anything else (the star of a team, a suggestion, Inicio) leaves them out, and the API keeps them
    const body = bodyOf(choiceOf(VIEW));
    expect("bookmakers" in body || "exchanges" in body).toBe(false);
  });

  test("which of theirs have each match of a day; a match none of them has is not there", () => {
    const day: DayHouses = {
      matches: [
        { fixture_id: 1, bookmakers: [101, 102, 103], exchanges: ["kalshi"] },
        { fixture_id: 2, bookmakers: [101], exchanges: ["kalshi", "polymarket"] },
        { fixture_id: 3, bookmakers: [101, 104], exchanges: [] },
      ],
      bookmakers: [],
      exchanges: [],
      generated_at: "2026-12-28T12:00:00Z",
    };
    const by = placesByMatch(day, MINE);
    expect([...by.keys()]).toEqual([1, 2]);
    expect(by.get(1)?.map((p) => p.name)).toEqual(["Casa Tres", "Casa Dos"]);
    expect(by.get(2)?.map((p) => p.name)).toEqual(["Polymarket"]);
    expect(placesByMatch(day, null).size).toBe(0);
    expect(placesByMatch(undefined, MINE).size).toBe(0);
  });

  test("what theirs pay for a selection, and the one that pays the most: the first they chose, between equals", () => {
    const line = {
      books: [
        { bookmaker_id: 101, odds: ["2.40", "3.30"] },
        { bookmaker_id: 102, odds: ["2.30", null] },
        { bookmaker_id: 103, odds: ["2.30", "3.10"] },
      ],
      exchanges: [{ exchange: "polymarket" as const, odds: ["2.28", "3.25"] }],
    };
    expect(paidAt(line, 0, MINE).map((p) => `${p.place.name} ${p.odds}`)).toEqual([
      "Casa Tres 2.30",
      "Casa Dos 2.30",
      "Polymarket 2.28",
    ]);
    expect(bestOf(paidAt(line, 0, MINE))?.place.name).toBe("Casa Tres");
    expect(bestOf(paidAt(line, 1, MINE))?.place.name).toBe("Polymarket");
    expect(bestOf(paidAt(line, 2, MINE))).toBeNull();
    expect(paidAt({}, 0, MINE)).toEqual([]);
  });

  test("a whole parlay: what it pays where it can be put together, and what each one lacks; a market never gives one price", () => {
    const whole = wholeParlay(
      {
        houses: [
          { bookmaker_id: 2, odds: ["1.30", "1.60", "1.90"] },
          { bookmaker_id: 3, odds: ["1.28", null, "1.85"] },
          { bookmaker_id: 9, odds: ["9.00", "9.00", "9.00"] },
        ],
        exchanges: [{ key: "polymarket", odds: ["1.27", "1.58", "1.80"] }],
      },
      3,
      MINE,
    );
    expect(whole.map((w) => [w.place.name, w.missing])).toEqual([
      ["Casa Tres", [1]],
      ["Casa Dos", []],
      ["Casa Siete", [0, 1, 2]],
      ["Polymarket", []],
    ]);
    expect(whole[1]?.odds).toBeCloseTo(1.3 * 1.6 * 1.9, 9);
    expect(whole[0]?.odds).toBeNull();
    expect(whole[3]?.odds).toBeNull();
  });

  test("with several of one match a house pays what the server says, not its odds multiplied (IA-726)", () => {
    const whole = wholeParlay(
      {
        houses: [
          { bookmaker_id: 2, odds: ["1.80", "1.70"], total: "2.45" },
          { bookmaker_id: 3, odds: ["1.80", null] },
        ],
      },
      2,
      MINE,
    );
    expect(whole[1]?.odds).toBe(2.45);
    expect(whole[0]?.odds).toBeNull();
  });
});

describe("UX-568 · Perfil, «Mis casas y mercados»", () => {
  const options = {
    bookmakers: [
      book(1, "Casa Uno", true, true),
      book(2, "Casa Dos"),
      book(3, "Casa Tres"),
      book(4, "Casa Cuatro"),
      book(5, "Casa Cinco"),
      book(6, "Casa Seis"),
      book(8, "Casa Ocho"),
      book(7, "Casa Siete", false),
    ],
    exchanges: [KALSHI, POLYMARKET, SMARKETS],
  };

  test("the authorised ones apart, the rest, and the markets; a search leaves what it names", () => {
    const none = { bookmakers: [], exchanges: [] };
    const all = offerOf(options, none);
    expect(all.licensed.map((b) => b.name)).toEqual(["Casa Uno"]);
    expect(all.others).toHaveLength(7);
    expect(all.markets.map((e) => e.name)).toEqual(["Kalshi", "Polymarket", "Smarkets"]);
    const found = offerOf(options, none, " poly");
    expect([found.licensed, found.others, found.markets.map((e) => e.key)]).toEqual([
      [],
      [],
      ["polymarket"],
    ]);
    // one the reader keeps is always there, though the options do not bring it
    expect(
      offerOf(none, { bookmakers: [book(9, "Casa Nueve", false)], exchanges: [SMARKETS] }).others,
    ).toHaveLength(1);
  });

  test("the kept ones first and three in sight; a button only for three or more", () => {
    const rows = [1, 2, 3, 4, 5, 6, 7];
    const kept = (n: number) => n === 6;
    expect(inSight(rows, kept, false)).toEqual({ shown: [6, 1, 2], rest: 4 });
    expect(inSight(rows, kept, true)).toEqual({ shown: [6, 1, 2, 3, 4, 5, 7], rest: 0 });
    expect(inSight([1, 2, 3, 4, 5], kept, false).rest).toBe(0);
    expect(inSight(rows, (n) => n > 2, false)).toEqual({ shown: [3, 4, 5, 6, 7, 1, 2], rest: 0 });
  });

  const panel = (on: boolean) =>
    renderPage(<HousesPanel />, (c) => {
      c.setQueryData(["auth", "me"], { id: 1, role: "USER", my_books: on });
      c.setQueryData(["me", "favorites"], VIEW);
      c.setQueryData(["me", "favorite-options", ""], {
        leagues: [],
        teams: [],
        players: [],
        ...options,
      });
    });

  test("its groups, each a tap; what is kept is ticked, and the one without prices says so", async () => {
    const html = await panel(true);
    for (const word of [
      "Autorizadas en Colombia",
      "Otras casas",
      "Mercados de predicción y de intercambio",
      "Ver las otras 4",
      " · sin cuotas",
      "Una casa sin cuotas desde hace más de 30 días sigue guardada",
      "Nunca ocultamos una cuota ni guardamos lo que apuestas.",
    ])
      expect(html).toContain(word);
    expect(html.match(/aria-checked="true"[^>]*data-testid="my-house"/g)).toHaveLength(3);
    expect(html.match(/aria-checked="true"[^>]*data-testid="my-market"/g)).toHaveLength(1);
    expect(html.match(/data-testid="my-market"/g)).toHaveLength(3);
    // no address of any of them: names, and nothing else
    expect(html).not.toContain("<a ");
  });

  test("«Tus equipos y ligas» does not say them any more", async () => {
    const html = await renderPage(<FootballPanel />, (c) => {
      c.setQueryData(["auth", "me"], { id: 1, role: "USER", my_books: true });
      c.setQueryData(["me", "favorites"], VIEW);
    });
    expect(html).not.toContain("Casa Dos");
  });
});

describe("UX-568 · a pick, «En las tuyas»", () => {
  const said = {
    pick_id: 71,
    houses: [
      { bookmaker_id: 2, name: "Casa Dos", odds: "1.80" },
      { bookmaker_id: 3, name: "Casa Tres", odds: "1.900" },
      { bookmaker_id: 9, name: "Otra", odds: "2.10" },
    ],
    exchanges: [{ key: "polymarket" as const, name: "Polymarket", odds: "1.82" }],
  };
  const pick = (over: Record<string, unknown> = {}) =>
    ({ pick_id: 71, started: false, market: { p_model: "0.550000" }, ...over }) as never;
  const draw = (over?: Record<string, unknown>, data: unknown = said) =>
    renderPage(<PickAtMine e={pick(over)} pickId={71} />, (c) => {
      c.setQueryData(["auth", "me"], { id: 1, role: "USER", my_books: true });
      c.setQueryData(["me", "favorites"], VIEW);
      if (data) c.setQueryData(["v1", "pick-houses", 71, "qualified"], { status: "ok", data });
    });

  test("each of theirs, in their order, with what it pays against what it should", () => {
    expect(paidAtMine(said, MINE).map((x) => `${x.place.name} ${x.odds}`)).toEqual([
      "Casa Tres 1.900",
      "Casa Dos 1.80",
      "Casa Siete null",
      "Polymarket 1.82",
    ]);
    // 1 / 0.55 = 1.8181…: two figures that read the same are the same
    expect(worthOf("1.90", 1 / 0.55)).toBe("above");
    expect(worthOf("1.80", 1 / 0.55)).toBe("below");
    expect(worthOf("1.82", 1 / 0.55)).toBe("even");
  });

  test("it says so beside each one, and the ones that are not theirs are not named", async () => {
    const html = await draw();
    expect(html).toContain("En las tuyas");
    expect(html).toContain("Vale la pena si paga más de 1,82");
    expect(
      [...html.matchAll(/data-worth="(\w+)"[^>]*>([^<]*)</g)].map((m) => `${m[1]}: ${m[2]}`),
    ).toEqual([
      "above: Por encima de 1,82",
      "below: Por debajo de 1,82",
      "none: No tiene este mercado",
      "even: Justo en 1,82",
    ]);
    expect(html).not.toContain("Otra");
  });

  test("nothing once the match starts; and without a price anywhere, it says that and not that theirs lack the market", async () => {
    expect(await draw({ started: true })).not.toContain("En las tuyas");
    const none = await draw({}, { pick_id: 71, houses: [], exchanges: [] });
    expect(none).toContain("Ahora no hay cuotas de este mercado en ninguna casa.");
    expect(none).not.toContain("No tiene este mercado");
  });
});

describe("UX-336 · lámina P16, Mercados", () => {
  test("what the reader's houses pay: the best of all, under it, or none of them", () => {
    const houses: House[] = [
      { id: 1, name: "Casa Uno", odds: 3.4 },
      { id: 3, name: "Casa Tres", odds: 3.25 },
      { id: 2, name: "Casa Dos", odds: 3.1 },
    ];
    expect(myHouseOf(3.4, houses, new Set([2, 3]))).toEqual({
      kind: "elsewhere",
      name: "Casa Tres",
      odds: 3.25,
    });
    expect(myHouseOf(3.4, houses, new Set([1, 2]))).toEqual({
      kind: "mine",
      name: "Casa Uno",
      market: false,
    });
    expect(myHouseOf(3.4, houses, new Set([9]))).toEqual({ kind: "none" });
    expect(myHouseOf(3.4, houses, new Set())).toBeNull();
    expect(myHouseOf(3.4, null, new Set([1]))).toBeNull();
    // a tie with the best of all is the reader's own house
    expect(
      myHouseOf(2.05, [...houses, { id: 4, name: "Casa Cuatro", odds: 2.05 }], new Set([4])),
    ).toEqual({ kind: "mine", name: "Casa Cuatro", market: false });
    // a market of theirs that pays more than every house: its own price, never its name beside the houses' best (UX-568)
    const traded = [...houses, { id: -2, name: "Polymarket", odds: 3.57 }];
    expect(myHouseOf(3.4, traded, new Set([1, -2]))).toEqual({
      kind: "elsewhere",
      name: "Polymarket",
      odds: 3.57,
    });
    // the same as the best house: a house of theirs before a market, and a market says what it is
    const tied = [...houses, { id: -2, name: "Atómico", odds: 3.4 }];
    expect(myHouseOf(3.4, tied, new Set([1, -2]))).toMatchObject({ name: "Casa Uno" });
    expect(myHouseOf(3.4, tied, new Set([-2]))).toEqual({
      kind: "mine",
      name: "Atómico",
      market: true,
    });
    expect(pricedByMine([{ houses: [houses, null] }], new Set([3]))).toBe(true);
    expect(pricedByMine([{ houses: [houses] }], new Set([8]))).toBe(false);
  });

  const price: BestPrice = {
    market: "1X2",
    selection: "Draw",
    line: 0,
    odds: "3.40",
    bookmaker: "Casa Uno",
    books: 4,
    capturedAt: "2026-12-18T17:00:00Z",
  };
  const row = (mine: Parameters<typeof PriceRow>[0]["mine"], note?: string) =>
    renderToStaticMarkup(
      <ul>
        <PriceRow label="Empate" price={price} mine={mine} note={note} />
      </ul>,
    );

  test("the best price stays; under it, what the reader's houses pay", () => {
    const elsewhere = row({ kind: "elsewhere", name: "Casa Tres", odds: 3.25 });
    expect(elsewhere).toContain("Casa Uno");
    expect(elsewhere).toContain("En tus casas: 3,25 · Casa Tres");
    expect(elsewhere).toContain("3,40");
    const mine = row({ kind: "mine", name: "Casa Uno", market: false }, "hace 12 min");
    expect(mine).toContain("Casa Uno · <span");
    expect(row({ kind: "mine", name: "Polymarket", market: true })).toContain("tu mercado");
    expect(mine).toContain("tu casa");
    // the age of the price stays, as on every other row
    expect(mine).toContain("hace 12 min");
    const none = row({ kind: "none" });
    expect(none).toContain("No está en tus casas");
    const off = row(null);
    expect(off).not.toContain("data-mine");
  });
});
