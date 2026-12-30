/// <reference types="bun" />
/**
 * Kalshi, Polymarket and Smarkets under «Comparar casas» (IA-603; UX-546), in «Mercados» of a match: apart from the houses, with what they are, that the fee is off,
 * what a reader in Colombia should use and how old they are; their names alone, without a link nor a mark on the best; and nothing at all while the switch is off.
 */
import { afterEach, describe, expect, test } from "bun:test";
import type { ComponentProps, ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AuthContextForTests } from "@/lib/auth/AuthProvider";
import { setLocale } from "@/lib/i18n";
import type { MatchExchanges } from "@/lib/api/v1/types_exchanges";
import { BooksTable } from "@/product/match/MarketFold";
import type { MarketView } from "@/product/match/marketCatalog";
import { idsOf, housesAt, MyBooksContext } from "@/product/match/myBooks";
import { placesOf } from "@/product/houses/places";
import { useExchanges } from "./ExchangeRows";
import en from "@/locales/en/exchanges.json";
import es from "@/locales/es/exchanges.json";

setLocale("es");
afterEach(() => setLocale("es"));

const AT = new Date(Date.now() - 12 * 60_000).toISOString();

const VIEW: MarketView = {
  id: "1X2",
  key: "",
  title: "Quién gana",
  period: null,
  parlay: "1X2",
  lines: null,
  columns: [
    { selection: "Home", label: "Valencia" },
    { selection: "Draw", label: "Empate" },
    { selection: "Away", label: "Betis" },
  ],
  rows: [
    {
      key: "1X2",
      line: null,
      cells: [null, null, null],
      books: [
        {
          bookmaker: "Bet365",
          cells: [
            { odds: "2.05", since: null, firstSeen: null, best: true },
            { odds: "3.30", since: null, firstSeen: null, best: true },
            { odds: "3.50", since: null, firstSeen: null, best: true },
          ],
        },
      ],
    },
  ],
  main: 0,
  books: 1,
};

const answer = (state: "current" | "stale" = "current"): MatchExchanges => ({
  fixture_id: 7,
  kickoff_at: AT,
  exchanges: [
    { key: "kalshi", name: "Kalshi", kind: "prediction", read_at: AT, state, prices: 3 },
    {
      key: "smarkets",
      name: "Smarkets",
      kind: "betting",
      read_at: AT,
      state: "current",
      prices: 2,
    },
  ],
  markets: [
    {
      key: "result.1x2",
      family: "result",
      period: "FT",
      lines: [
        {
          line: null,
          selections: [
            { selection: "Home", player: null },
            { selection: "Draw", player: null },
            { selection: "Away", player: null },
          ],
          exchanges: [
            { exchange: "kalshi", odds: ["2.11", "3.41", "3.56"], asked: ["2.2", "3.6", "3.7"] },
            { exchange: "smarkets", odds: ["2.13", null, "3.61"], asked: ["2.2", null, "3.7"] },
          ],
        },
      ],
    },
  ],
});

function page(node: ReactNode, { on = true, data = answer() } = {}): string {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  qc.setQueryData(["v1", "match-exchanges", "7"], { status: "ok", reason: null, meta: {}, data });
  const auth = { user: { exchanges: on } } as unknown as ComponentProps<
    typeof AuthContextForTests.Provider
  >["value"];
  return renderToStaticMarkup(
    <AuthContextForTests.Provider value={auth}>
      <QueryClientProvider client={qc}>{node}</QueryClientProvider>
    </AuthContextForTests.Provider>,
  );
}

/** The comparison of a market as «Mercados» draws it: the question, and its answer under the houses. */
function Compared({ view }: { view: MarketView }) {
  return <BooksTable view={view} exchanges={useExchanges("7")} />;
}
const table = <Compared view={VIEW} />;
/** What comes after the houses: the exchanges' own body of the table, and the note. */
const after = (html: string) => html.slice(html.indexOf('data-testid="exchange-rows"'));

describe("the exchanges under the houses", () => {
  test("each with what it is and what it pays after its fee, under the houses' columns", () => {
    const html = page(table);
    expect(html.indexOf("Bet365")).toBeLessThan(html.indexOf(es.heading));
    const own = after(html);
    expect(own).toContain("Kalshi");
    expect(own).toContain("mercado de predicción");
    expect(own).toContain("Smarkets");
    expect(own).toContain("bolsa de apuestas");
    for (const odds of ["2,11", "3,41", "3,56", "2,13", "3,61"]) expect(own).toContain(odds);
    // the price before the fee is not one a reader would be paid
    expect(own).not.toContain("2,20");
    expect(own).toContain("—");
  });

  test("the note: nobody keeps the book, the fee is off, they do not count, only licensed sites in Colombia, and how old they are", () => {
    const own = after(page(table));
    expect(own).toContain("En Kalshi y Smarkets no hay casa: unos apuestan contra otros.");
    expect(own).toContain("ya llevan descontada la comisión");
    expect(own).toContain("no cuentan en la mejor cuota ni van a «Mi parlay»");
    // said of every site and not of these alone: most of the houses above have no licence there either
    expect(own).toContain("En Colombia, usa solo sitios autorizados por Coljuegos.");
    expect(own).toContain("Leídas hace 12 min.");
    expect(after(page(table, { data: answer("stale") }))).toContain(
      "Leídas hace 12 min: pueden haber cambiado.",
    );
  });

  test("a name is a name: no link, and no mark on the one that pays more", () => {
    const own = after(page(table));
    expect(own).not.toContain("<a ");
    expect(own).not.toContain("href");
    expect(own).not.toContain("text-primary");
    expect(own).not.toContain("font-bold");
    for (const words of [es, en])
      expect(JSON.stringify(words)).not.toMatch(
        /recomend|recommend|\bpick\b|mejor sitio|gana más/i,
      );
  });

  test("while the switch is off the houses are alone, whatever the page already holds", () => {
    const html = page(table, { on: false });
    expect(html).toContain("Bet365");
    expect(html).not.toContain("Kalshi");
    expect(html).not.toContain("Coljuegos");
  });

  test("a market they do not have, and one Cuotas does not name, show the houses alone", () => {
    const btts = { ...VIEW, id: "BTTS" };
    expect(page(<Compared view={btts} />)).not.toContain("Kalshi");
    const unknown = { ...VIEW, id: "sin_nombre" };
    expect(page(<Compared view={unknown} />)).not.toContain("Kalshi");
  });

  test("in English too", () => {
    setLocale("en");
    const own = after(page(table));
    expect(own).toContain("Where people bet with each other");
    expect(own).toContain("In Colombia, use only sites licensed by Coljuegos.");
  });
});

describe("the reader's houses and markets first (UX-568)", () => {
  const house = (name: string, home: string, draw: string, best = [false, false]) => ({
    bookmaker: name,
    cells: [
      { odds: home, since: null, firstSeen: null, best: best[0]! },
      { odds: draw, since: null, firstSeen: null, best: best[1]! },
      null,
    ],
  });
  const at = (odds: [number, number, string][]) =>
    odds.map(([id, o, name]) => ({ id, odds: o, name }));
  const view: MarketView = {
    ...VIEW,
    rows: [
      {
        ...VIEW.rows[0]!,
        books: [
          house("Bet365", "2.05", "3.30", [false, true]),
          house("Betano", "2.01", "3.20"),
          house("Pinnacle", "2.08", "3.25", [true, false]),
        ],
        houses: [
          at([
            [1, 2.05, "Bet365"],
            [2, 2.01, "Betano"],
            [3, 2.08, "Pinnacle"],
          ]),
          at([
            [1, 3.3, "Bet365"],
            [2, 3.2, "Betano"],
            [3, 3.25, "Pinnacle"],
          ]),
          null,
        ],
      },
    ],
    books: 3,
  };
  const badge = (id: number, name: string) => ({ id, provider_id: 100 + id, name, recent: true });
  const books = (houses: [number, string][], kalshi: boolean, exchanges = answer()) => {
    const places = placesOf({
      bookmakers: houses.map(([id, name]) => badge(id, name)),
      exchanges: kalshi ? [{ key: "kalshi", name: "Kalshi", kind: "prediction" }] : [],
    })!;
    return { places, mine: idsOf(places), only: false, exchanges };
  };
  const table = (of: ReturnType<typeof books>) =>
    renderToStaticMarkup(
      <MyBooksContext.Provider value={of}>
        <BooksTable view={view} exchanges={answer()} />
      </MyBooksContext.Provider>,
    );
  /** What each row is called: its first words, past its star. */
  const names = (html: string) =>
    html
      .split('<th scope="row')
      .slice(1)
      .map((th) =>
        th
          .split("<")
          .map((part) => part.slice(part.indexOf(">") + 1))
          .find((text) => text !== ""),
      );

  test("theirs in their order, the market among them; under them the rest, and the other markets apart", () => {
    const html = table(books([[2, "Betano"]], true));
    expect(names(html)).toEqual([
      "Las tuyas",
      "Betano",
      "Kalshi",
      "Las demás",
      "Bet365",
      "Pinnacle",
      "Donde la gente apuesta entre sí",
      "Smarkets",
    ]);
    // the best of theirs in green, the best of all in a ring: one mark each, and each says what it is
    const [own = "", rest = ""] = html.split("Las demás");
    expect(own.match(/font-bold text-primary/g)?.length).toBeGreaterThanOrEqual(2);
    expect(rest).toContain('ring-primary/60">2,08');
    expect(rest).toContain('ring-primary/60">3,30');
    expect(rest).not.toContain("font-bold text-primary");
    expect(own).toContain("(la mejor de las tuyas)");
    expect(rest).toContain("(la más alta entre las casas)");
  });

  test("none of theirs has it: it is said, and the rest are there", () => {
    const html = table(books([[9, "Otra"]], false));
    expect(names(html).slice(0, 3)).toEqual(["Las tuyas", "Las demás", "Bet365"]);
    expect(html).toContain("Ninguna tiene cuota aquí.");
  });

  test("a price of the list: what their market pays counts with what their houses pay", () => {
    const at = housesAt(view, view.rows[0]!, books([[2, "Betano"]], true));
    expect(at[0]?.map((h) => h.name)).toEqual(["Bet365", "Betano", "Pinnacle", "Kalshi"]);
    expect(at[0]?.at(-1)?.id).toBeLessThan(0);
    // a market that is not theirs is not named, and without theirs nothing changes
    expect(housesAt(view, view.rows[0]!, books([[2, "Betano"]], false))).toBe(
      view.rows[0]!.houses!,
    );
  });
});
