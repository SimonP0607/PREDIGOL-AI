/**
 * «Mis casas» (UX-336; BE-132; láminas U09 y P16, aprobadas por el dueño el 18-dic): the houses a reader plays at, chosen in
 * the profile, and what they pay beside each best price in Mercados. A price is never hidden: the best of all stays on the
 * row, and the one Mi parlay takes. Nothing of it while FBI_MY_BOOKS is off.
 */
import { describe, expect, test } from "bun:test";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import type { BookmakerBadge, FavoritesView } from "@/lib/api/v1/types_favorites";
import { renderPage } from "@/product/match/phaseFixtures";
import { myHouseOf, pricedByMine, type House } from "@/product/match/myBooks";
import { PriceRow } from "@/product/match/prices";
import type { BestPrice } from "@/product/match/model";
import { FavoritesPicker } from "./FavoritesPicker";
import { FootballPanel } from "./FootballPanel";
import { bodyOf, choiceOf, limitsOf, toggleBook, withBooks, type Choice } from "./model";

setLocale("es");

const book = (id: number, name: string, recent = true): BookmakerBadge => ({
  id,
  provider_id: 100 + id,
  name,
  recent,
});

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
  bookmakers: [book(2, "Casa Dos"), book(3, "Casa Tres"), book(7, "Casa Siete", false)],
  max_bookmakers: 10,
};

describe("UX-336 · the reader's houses in the favourites", () => {
  test("a house added at the end and taken away; at the limit nothing more; only the profile sends them", () => {
    const choice = withBooks(choiceOf(VIEW), VIEW);
    const limits = limitsOf(VIEW);
    expect(limits.books).toBe(10);
    const plus = toggleBook(choice, book(5, "Casa Cinco"), limits);
    expect(plus.books?.map((b) => b.id)).toEqual([2, 3, 7, 5]);
    expect(toggleBook(plus, book(3, "Casa Tres"), limits).books?.map((b) => b.id)).toEqual([
      2, 7, 5,
    ]);
    expect(toggleBook(choice, book(9, "Casa Nueve"), { ...limits, books: 3 }).books).toHaveLength(
      3,
    );
    expect(bodyOf(choice).bookmakers).toEqual([2, 3, 7]);
    // every other save (the star of a team, a suggestion, Inicio) leaves the houses as they are
    expect("bookmakers" in bodyOf(choiceOf(VIEW))).toBe(false);
  });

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
    expect(myHouseOf(3.4, houses, new Set([1, 2]))).toEqual({ kind: "mine", name: "Casa Uno" });
    expect(myHouseOf(3.4, houses, new Set([9]))).toEqual({ kind: "none" });
    expect(myHouseOf(3.4, houses, new Set())).toBeNull();
    expect(myHouseOf(3.4, null, new Set([1]))).toBeNull();
    // a tie with the best of all is the reader's own house
    expect(
      myHouseOf(2.05, [...houses, { id: 4, name: "Casa Cuatro", odds: 2.05 }], new Set([4])),
    ).toEqual({ kind: "mine", name: "Casa Cuatro" });
    expect(pricedByMine([{ houses: [houses, null] }], new Set([3]))).toBe(true);
    expect(pricedByMine([{ houses: [houses] }], new Set([8]))).toBe(false);
  });
});

describe("UX-336 · lámina U09, Perfil", () => {
  test("the picker: «Mis casas · 3 de 10», a toggle per house, «sin cuotas» on the one that stopped pricing", () => {
    const qc = new QueryClient();
    qc.setQueryData(["me", "favorite-options", ""], {
      leagues: [],
      teams: [],
      players: [],
      bookmakers: [
        book(1, "Casa Uno"),
        book(2, "Casa Dos"),
        book(3, "Casa Tres"),
        book(7, "Casa Siete", false),
      ],
    });
    const choice: Choice = withBooks(choiceOf(VIEW), VIEW);
    const html = renderToStaticMarkup(
      <QueryClientProvider client={qc}>
        <FavoritesPicker choice={choice} limits={limitsOf(VIEW)} onChange={() => undefined} />
      </QueryClientProvider>,
    );
    expect(html).toContain('data-testid="fav-books"');
    expect(html).toContain("Mis casas");
    expect(html).toContain("3 de 10");
    expect(html.match(/data-testid="fav-book"/g)).toHaveLength(4);
    expect(html).toContain("Casa Siete");
    expect(html).toContain(" · sin cuotas");
    // as U09 draws them: the reader's houses first, then the others by name, the one without prices last
    const at = (name: string) => html.indexOf(`>${name}`);
    expect(at("Casa Dos")).toBeLessThan(at("Casa Tres"));
    expect(at("Casa Tres")).toBeLessThan(at("Casa Uno"));
    expect(at("Casa Uno")).toBeLessThan(at("Casa Siete"));
    expect(html).toContain("Una casa sin cuotas desde hace más de 30 días sigue guardada");
    expect(html).toContain("Nunca ocultamos un precio ni guardamos lo que apuestas.");
    // the welcome and every picker without the houses do not show them
    const without = renderToStaticMarkup(
      <QueryClientProvider client={qc}>
        <FavoritesPicker
          choice={choiceOf(VIEW)}
          limits={limitsOf(VIEW)}
          onChange={() => undefined}
        />
      </QueryClientProvider>,
    );
    expect(without).not.toContain('data-testid="fav-books"');
  });

  test("the profile lists the reader's houses with FBI_MY_BOOKS on, and nothing with it off", async () => {
    const on = await renderPage(<FootballPanel />, (c) => {
      c.setQueryData(["auth", "me"], { id: 1, role: "USER", my_books: true });
      c.setQueryData(["me", "favorites"], VIEW);
    });
    expect(on).toContain('data-testid="my-books"');
    expect(on).toContain("Casa Dos");
    expect(on).toContain("Casa Siete");
    expect(on).toContain(" · sin cuotas");
    const off = await renderPage(<FootballPanel />, (c) => {
      c.setQueryData(["me", "favorites"], VIEW);
    });
    expect(off).not.toContain('data-testid="my-books"');
  });
});

describe("UX-336 · lámina P16, Mercados", () => {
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
    const mine = row({ kind: "mine", name: "Casa Uno" }, "hace 12 min");
    expect(mine).toContain("Casa Uno · <span");
    expect(mine).toContain("tu casa");
    // the age of the price stays, as on every other row
    expect(mine).toContain("hace 12 min");
    const none = row({ kind: "none" });
    expect(none).toContain("No está en tus casas");
    const off = row(null);
    expect(off).not.toContain("data-mine");
  });
});
