/// <reference types="bun" />
/**
 * The Mercados tab by category (plan Partidos y Match Center, F4b): the catalogue's markets in the reader's words, one row
 * per line with the most balanced one first, every bookmaker's price in force, and the five settled markets - and only
 * them - keeping their parlay key.
 */
import { afterEach, describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import type {
  MarketCatalogMarket,
  MarketCatalogSelection,
} from "@/lib/api/v1/types_market_catalog";
import type { SelectionQuotes } from "@/lib/api/v1/types_profile";
import {
  boardView,
  catalogSelection,
  catalogTitle,
  catalogView,
  europeanIn,
  featuredBoards,
  headerBooks,
  hiddenLines,
  hiddenScores,
  later,
  periodLabel,
  scoreColumns,
} from "./marketCatalog";
import type { BestPrice, MarketBoard } from "./model";

setLocale("es");
afterEach(() => setLocale("es"));

const sides = { home: "Valencia", away: "Real Madrid" };
const AT = "2026-11-08T09:00:00Z";

function sel(
  selection: string,
  line: string,
  books: Array<[string, string]>,
  at = AT,
): MarketCatalogSelection {
  const ordered = [...books].sort((a, b) => Number(b[1]) - Number(a[1]));
  const [topName, topOdds] = ordered[0] ?? ["", "0"];
  return {
    selection,
    line,
    best_odds: topOdds,
    bookmaker_id: 1,
    bookmaker: topName,
    captured_at: at,
    bookmakers: books.length,
    books: ordered.map(([name, odds], i) => ({
      bookmaker_id: i + 1,
      bookmaker: name,
      odds,
      captured_at: at,
      bet_id: 45,
    })),
  };
}

function market(over: Partial<MarketCatalogMarket>): MarketCatalogMarket {
  return {
    key: ["corners_over_under", "FT", "match"].join("."),
    code: "corners_over_under",
    period: "FT",
    subject: "match",
    kind: "over_under",
    has_line: true,
    category: "corners",
    bet_ids: [45],
    provider_name: "Corners Over Under",
    market_key: null,
    bookmakers: 2,
    selections: [],
    ...over,
  };
}

const corners = market({
  selections: [
    sel("Over", "8.5", [
      ["Bet365", "1.40"],
      ["Pinnacle", "1.45"],
    ]),
    sel("Under", "8.5", [["Bet365", "2.70"]]),
    sel("Over", "9.5", [
      ["Bet365", "1.85"],
      ["Pinnacle", "1.90"],
    ]),
    sel("Under", "9.5", [
      ["Bet365", "1.95"],
      ["Pinnacle", "1.88"],
    ]),
    sel("Over", "10.5", [["Bet365", "2.50"]]),
    sel("Under", "10.5", [["Bet365", "1.50"]]),
  ],
});

describe("a catalogue market as shown", () => {
  test("one row per line, Over and Under as columns, the most balanced line first in view", () => {
    const v = catalogView(corners, sides);
    expect(v.title).toBe("Más/menos córners");
    expect(v.period).toBe("90'");
    expect(v.lines).toBe("ou");
    expect(v.columns.map((c) => c.label)).toEqual(["Más de", "Menos de"]);
    expect(v.rows.map((r) => r.line)).toEqual([8.5, 9.5, 10.5]);
    expect(v.rows[v.main]?.line).toBe(9.5);
    expect(hiddenLines(v)).toBe(2);
  });

  test("the line it opens on is one a parlay takes, not «Más de 8,75», when there is one (UX-577)", () => {
    const at = (line: string, over: string, under: string) => [
      sel("Over", line, [["1xBet", over]]),
      sel("Under", line, [["1xBet", under]]),
    ];
    const opens = (selections: MarketCatalogSelection[]) => {
      const v = catalogView(market({ selections }), sides);
      return v.rows[v.main]?.line;
    };
    // Marítimo - Braga on 28 Dec 2026: the quarter line was the closest one
    expect(
      opens([
        ...at("8.75", "1.86", "1.82"),
        ...at("8.5", "1.72", "2.00"),
        ...at("9", "2.05", "1.70"),
      ]),
    ).toBe(8.5);
    expect(opens(at("8.75", "1.86", "1.82"))).toBe(8.75);
  });

  test("each price says its bookmaker and since when; every bookmaker's, the best in gold", () => {
    const v = catalogView(corners, sides);
    const row = v.rows[v.main]!;
    expect(row.cells[0]).toMatchObject({
      odds: "1.90",
      bookmaker: "Pinnacle",
      books: 2,
      capturedAt: AT,
    });
    expect(row.books.map((b) => b.bookmaker)).toEqual(["Bet365", "Pinnacle"]);
    const bet365 = row.books[0]!;
    expect(bet365.cells[0]).toEqual({ odds: "1.85", since: AT, firstSeen: null, best: false });
    expect(bet365.cells[1]).toEqual({ odds: "1.95", since: AT, firstSeen: null, best: true });
  });

  test("a price's hour is when it was last read, not since when nobody moves (UX-501)", () => {
    const read = "2026-11-08T14:00:00Z";
    const v = catalogView(corners, sides, read);
    const row = v.rows[v.main]!;
    expect(row.cells[0]?.capturedAt).toBe(read);
    expect(row.books[0]?.cells[0]?.since).toBe(read);
  });

  test("a market that is never settled has no parlay key; one of the five keeps its own", () => {
    expect(catalogView(corners, sides).parlay).toBeNull();
    const btts = catalogView(
      market({
        key: ["goals_btts", "FT", "match"].join("."),
        code: "goals_btts",
        kind: "both_teams_score",
        has_line: false,
        category: "goals",
        market_key: "BTTS",
        selections: [sel("Yes", "0", [["Bet365", "1.80"]]), sel("No", "0", [["Bet365", "2.00"]])],
      }),
      sides,
    );
    expect(btts.parlay).toBe("BTTS");
    expect(btts.id).toBe("BTTS");
    expect(btts.lines).toBeNull();
    expect(btts.rows).toHaveLength(1);
    expect(btts.columns.map((c) => c.label)).toEqual(["Sí", "No"]);
    // what the parlay receives: the five's own key, never the catalogue's
    expect(btts.rows[0]!.cells[0]).toMatchObject({ market: "BTTS", selection: "Yes", line: 0 });
    expect(hiddenLines(btts)).toBe(0);
  });

  test("an Asian handicap's away side sits on its home line's row", () => {
    const v = catalogView(
      market({
        key: ["result_asian_handicap", "1H", "match"].join("."),
        code: "result_asian_handicap",
        period: "1H",
        kind: "asian_handicap",
        category: "goals_half",
        selections: [
          sel("Home", "-0.5", [["Bet365", "2.10"]]),
          sel("Away", "0.5", [["Bet365", "1.75"]]),
          sel("Home", "0", [["Bet365", "1.60"]]),
          sel("Away", "0", [["Bet365", "2.30"]]),
        ],
      }),
      sides,
    );
    expect(v.lines).toBe("ah");
    expect(v.period).toBe("1.er tiempo");
    expect(v.columns.map((c) => c.label)).toEqual(["Valencia", "Real Madrid"]);
    expect(v.rows.map((r) => r.line)).toEqual([-0.5, 0]);
    expect(v.rows[0]!.cells.map((c: BestPrice | null) => c?.odds)).toEqual(["2.10", "1.75"]);
  });
});

describe("the bets on the score (IA-574)", () => {
  const european = () =>
    catalogView(
      market({
        key: "result_european_handicap.FT.match",
        code: "result_european_handicap",
        kind: "european_handicap",
        category: "result",
        selections: [
          sel("Home", "-1", [["Bet365", "4.10"]]),
          sel("Draw", "-1", [["Bet365", "3.90"]]),
          sel("Away", "-1", [["Bet365", "1.70"]]),
          sel("Home", "1", [["Bet365", "1.30"]]),
          sel("Draw", "1", [["Bet365", "5.50"]]),
          sel("Away", "1", [["Bet365", "7.50"]]),
        ],
      }),
      sides,
    );

  test("the three selections of a European handicap share a row and say whose goals they are", () => {
    const v = european();
    expect(v.title).toBe("Hándicap europeo");
    expect(v.lines).toBe("eh");
    expect(v.rows.map((r) => r.line)).toEqual([-1, 1]);
    expect(v.rows[0]!.cells.map((c) => c?.odds)).toEqual(["4.10", "3.90", "1.70"]);
    expect(v.main).toBe(0); // home and away closest, never home and draw
    expect(hiddenLines(v)).toBe(1);
    expect(["Home", "Draw", "Away"].map((s) => europeanIn(v, s, -1))).toEqual([
      "Valencia −1",
      "Empate (Valencia −1)",
      "Real Madrid +1",
    ]);
    expect(catalogSelection("european_handicap", "Away", 2, sides, 2)).toBe("Real Madrid −2");
  });

  test("the exact scores, the likeliest first, in three columns by who wins with them", () => {
    const odds = [
      ["0:0", "9.00"],
      ["1:0", "7.50"],
      ["1:1", "6.50"],
      ["2:1", "8.00"],
    ] as const;
    const rare = Array.from({ length: 8 }, (_, i) => [`${i}:5`, `${100 + i}.00`] as const);
    const v = catalogView(
      market({
        key: "goals_exact_score.FT.match",
        code: "goals_exact_score",
        kind: "exact_score",
        has_line: false,
        category: "goals",
        selections: [...odds, ...rare].map(([s, o]) => sel(s, "0", [["Bet365", o]])),
      }),
      sides,
    );
    expect(v.title).toBe("Marcador exacto");
    expect(v.columns.slice(0, 5).map((c) => c.label)).toEqual(["1-1", "1-0", "2-1", "0-0", "0-5"]);
    expect(v.rows[0]!.cells[0]?.odds).toBe("6.50");
    expect(hiddenLines(v)).toBe(0);
    // three columns, by who wins, each with its likeliest first (UX-524)
    expect(scoreColumns(v).map((c) => [c.side, ...c.scores.map((x) => x.column.label)])).toEqual([
      ["home", "1-0", "2-1", "6-5", "7-5"],
      ["draw", "1-1", "0-0", "5-5"],
      ["away", "0-5", "1-5", "2-5", "3-5", "4-5"],
    ]);
    expect(scoreColumns(v)[1]!.scores[0]!.at).toBe(0);
    // with PrediGol's probability, by it; a score it does not say, behind and by its price (UX-579)
    const said: Record<string, number> = {
      "2:1": 9.1,
      "1:0": 8.4,
      "0:0": 7,
      "1:1": 11,
      "3:5": 0.2,
    };
    const by = scoreColumns(v, (s) => said[s] ?? null);
    expect(by.map((c) => [c.side, ...c.scores.map((x) => x.column.label)])).toEqual([
      ["home", "2-1", "1-0", "6-5", "7-5"],
      ["draw", "1-1", "0-0", "5-5"],
      ["away", "3-5", "0-5", "1-5", "2-5", "4-5"],
    ]);
    expect(v.rows[0]!.cells[by[0]!.scores[0]!.at]?.odds).toBe("8.00"); // each with its own price
    expect(hiddenScores(v)).toBe(3); // three of each column are on show
    expect(hiddenScores({ scores: true, columns: v.columns.slice(0, 5) })).toBe(0);
    expect(hiddenScores({ columns: v.columns })).toBe(0); // any other market shows them all
  });
});

describe("the other bets the houses price on the goals (IA-577)", () => {
  const say = (kind: string, ...selections: string[]) =>
    selections.map((s, i) => catalogSelection(kind, s, null, sides, i));

  test("two things at once, a number of goals, a stretch of them and by how many", () => {
    expect(say("result_and_btts", "Home/Yes", "Draw/No", "Away/Yes")).toEqual([
      "Valencia y ambos marcan",
      "Empate y no marcan ambos",
      "Real Madrid y ambos marcan",
    ]);
    expect(say("exact_count", "0", "1", "3", "7+")).toEqual([
      "0 goles",
      "1 gol",
      "3 goles",
      "7 goles o más",
    ]);
    expect(say("count_band", "0-1", "2-4", "5+")).toEqual([
      "0 o 1 goles",
      "De 2 a 4 goles",
      "5 goles o más",
    ]);
    expect(say("winning_margin", "1 by 1", "2 by 4+", "Score Draw", "No goal")).toEqual([
      "Valencia por 1",
      "Real Madrid por 4 o más",
      "Empate con goles",
      "Sin goles (0-0)",
    ]);
    expect(say("win_to_nil", "Home", "Away")).toEqual(["Valencia", "Real Madrid"]);
    expect(say("clean_sheet", "Yes", "No")).toEqual(["Sí", "No"]);
  });

  test("a key it does not know reads as an option, never as the key", () => {
    expect(say("winning_margin", "3 by 1")).toEqual(["Opción 1"]);
    expect(say("result_and_total", "Home/Maybe", "Home")).toEqual(["Opción 1", "Opción 2"]);
    expect(say("total_and_btts", "Yes/Over")).toEqual(["Opción 1"]);
  });

  test("the total is a line of its own, and the row says it last", () => {
    const v = catalogView(
      market({
        key: "goals_result_total.FT.match",
        code: "goals_result_total",
        kind: "result_and_total",
        category: "goals",
        selections: [
          sel("Home/Over", "1.5", [["Bet365", "1.60"]]),
          sel("Home/Under", "1.5", [["Bet365", "6.00"]]),
          sel("Home/Over", "2.5", [["Bet365", "2.40"]]),
          sel("Home/Under", "2.5", [["Bet365", "3.10"]]),
        ],
      }),
      sides,
    );
    expect(v.title).toBe("Quién gana y cuántos goles");
    expect(v.lines).toBe("ou");
    expect(v.columns.map((c) => c.label)).toEqual(["Valencia y más de", "Valencia y menos de"]);
    expect(v.rows[v.main]!.line).toBe(2.5);
    expect(hiddenLines(v)).toBe(1);
  });

  test("three ways of a total: more, that number or fewer, on the line where the two ends are even", () => {
    const v = catalogView(
      market({
        key: "corners_three_way.FT.match",
        code: "corners_three_way",
        kind: "three_way_total",
        category: "corners",
        selections: [
          sel("Over", "9", [["Bet365", "1.72"]]),
          sel("Exactly", "9", [["Bet365", "7.50"]]),
          sel("Under", "9", [["Bet365", "2.62"]]),
          sel("Over", "10", [["Bet365", "2.20"]]),
          sel("Exactly", "10", [["Bet365", "7.40"]]),
          sel("Under", "10", [["Bet365", "2.00"]]),
        ],
      }),
      sides,
    );
    expect(v.columns.map((c) => c.label)).toEqual(["Más de", "Exactamente", "Menos de"]);
    expect(v.rows[v.main]!.line).toBe(10);
  });
});

describe("the words of the catalogue", () => {
  test("a team's market names the team; periods and selections are translated", () => {
    expect(catalogTitle({ code: "goals_over_under", subject: "home" }, sides)).toBe(
      "Más/menos goles · Valencia (local)",
    );
    expect(catalogTitle({ code: "yellow_cards_1x2", subject: "match" }, sides)).toBe(
      "Más amarillas (1X2)",
    );
    // the result of a half is not the final one (UX-524)
    expect(catalogTitle({ code: "result_1x2", subject: "match", period: "FT" }, sides)).toBe(
      "Resultado final (1X2)",
    );
    expect(catalogTitle({ code: "result_1x2", subject: "match", period: "1H" }, sides)).toBe(
      "Resultado (1X2)",
    );
    expect(periodLabel("2H")).toBe("2.º tiempo");
    expect(catalogSelection("double_chance", "1X", null, sides, 0)).toBe("Valencia o empate");
    expect(catalogSelection("odd_even", "Even", null, sides, 1)).toBe("Par");
    expect(catalogSelection("one_x_two", "Draw", null, sides, 1)).toBe("Empate");
    expect(catalogSelection("highest_scoring_half", "2nd Half", null, sides, 1)).toBe("2.º tiempo");
    expect(catalogSelection("half_time_full_time", "Home/Draw", null, sides, 0)).toBe(
      "Valencia / Empate",
    );
  });

  test("a key without a translation reads as a generic text, never the key", () => {
    expect(catalogTitle({ code: "bet_999", subject: "match" }, sides)).toBe("Otro mercado");
    expect(periodLabel("ET")).toBe("Otro período");
    expect(catalogSelection("half_time_full_time", "Home/Other", null, sides, 3)).toBe("Opción 4");
    expect(catalogSelection("mystery", "Exactly 3", null, sides, 0)).toBe("Opción 1");
  });

  test("in English", () => {
    setLocale("en");
    expect(catalogTitle({ code: "corners_over_under", subject: "away" }, sides)).toBe(
      "Corners over/under · Real Madrid (away)",
    );
    expect(periodLabel("1H")).toBe("1st half");
    expect(catalogSelection("double_chance", "X2", null, sides, 2)).toBe("Draw or Real Madrid");
    expect(catalogTitle({ code: "bet_1", subject: "match" }, sides)).toBe("Other market");
  });
});

function price(market: string, selection: string, line: number, odds: string): BestPrice {
  return { market, selection, line, odds, bookmaker: "Bet365", books: 3, capturedAt: AT };
}

function board(market: string, rows: MarketBoard["rows"], main = 0): MarketBoard {
  return { market, books: 3, rows, main, updatedAt: AT };
}

const ou = board(
  "OU",
  [1.5, 2.5, 3.5].map((l, i) => ({
    key: `OU|${l}`,
    line: l,
    cells: [price("OU", "Over", l, ["1.30", "2.05", "3.10"][i]!), price("OU", "Under", l, "1.80")],
  })),
  2,
);
const x12 = board("1X2", [
  {
    key: "1X2",
    line: null,
    cells: [price("1X2", "Home", 0, "2.05"), price("1X2", "Draw", 0, "3.40"), null],
  },
]);

describe("the highlights", () => {
  test("1X2, over/under and both teams score; handicap and double chance only while «Resultado» is missing", () => {
    const boards = ["1X2", "OU", "BTTS", "AH", "DC"].map((m) => board(m, []));
    expect(featuredBoards(boards, true).map((b) => b.market)).toEqual(["1X2", "OU", "BTTS"]);
    expect(featuredBoards(boards, null).map((b) => b.market)).toEqual(["1X2", "OU", "BTTS"]);
    expect(featuredBoards(boards, false).map((b) => b.market)).toEqual([
      "1X2",
      "OU",
      "BTTS",
      "AH",
      "DC",
    ]);
  });

  test("over/under opens on 2.5 when it is priced, with the other lines behind", () => {
    const v = boardView(ou, null, sides, 2.5);
    expect(v.rows[v.main]?.line).toBe(2.5);
    expect(v.parlay).toBe("OU");
    expect(hiddenLines(v)).toBe(2);
    expect(boardView(ou, null, sides, 4.5).main).toBe(2);
  });

  test("a five's tiles say where the best price was first seen, in the new words", () => {
    const all: SelectionQuotes[] = [
      {
        market_key: "1X2",
        selection: "Home",
        line: "0",
        books: [
          { bookmaker_id: 1, bookmaker: "Bet365", odds: "2.05", opening_odds: "2.10" },
          { bookmaker_id: 2, bookmaker: "Pinnacle", odds: "2.00", opening_odds: "2.00" },
        ],
      } as unknown as SelectionQuotes,
    ];
    const v = boardView(x12, all, sides);
    expect(v.columns.map((c) => c.label)).toEqual(["Valencia", "Empate", "Real Madrid"]);
    expect(v.rows[0]!.notes).toEqual(["primera cuota vista 2,10", null, null]);
    expect(v.rows[0]!.books.map((b) => b.bookmaker)).toEqual(["Bet365", "Pinnacle"]);
    expect(v.rows[0]!.books[0]!.cells[0]).toEqual({
      odds: "2.05",
      since: null,
      firstSeen: "2.10",
      best: true,
    });
  });
});

describe("the header", () => {
  test("the most bookmakers any source has in force, and the later update", () => {
    expect(headerBooks(4, null)).toBe(4);
    expect(
      headerBooks(4, [
        { key: "result", markets: 3, selections: 9, bookmakers: 7 },
        { key: "corners", markets: 1, selections: 2, bookmakers: 2 },
      ]),
    ).toBe(7);
    expect(later("2026-11-08T09:00:00Z", "2026-11-08T10:00:00Z")).toBe("2026-11-08T10:00:00Z");
    expect(later(null, AT)).toBe(AT);
    expect(later(AT, undefined)).toBe(AT);
  });
});
