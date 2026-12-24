/// <reference types="bun" />
/** One match's markets and movement (UX-142, sheets C03 and C04): the book's order and the movement's four figures. */
import { describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import type { MatchOddsBook, OddsBookLine, OddsBookMarket } from "@/lib/api/v1/types_odds_explorer";
import { bookView, moveFacts } from "./MatchOdds";
import { housesOf } from "./model";

setLocale("es");

const market = (key: string, family: string, period = "FT") =>
  ({
    info: { key, family, kind: "plain", subject: "match" },
    period,
    main_line: null,
    lines: [],
  }) as unknown as OddsBookMarket;

describe("a match's prices", () => {
  test("the three lead markets first, in the board's order, full time only; the rest by family", () => {
    const book = {
      families: [
        { key: "corners", markets: [market("corners.total", "corners")] },
        {
          key: "goals",
          markets: [
            market("goals.btts", "goals"),
            market("goals.total", "goals"),
            market("goals.total", "goals", "1H"),
          ],
        },
        { key: "result", markets: [market("result.1x2", "result")] },
      ],
    } as unknown as MatchOddsBook;
    const v = bookView(book);
    expect(v.lead.map((m) => m.info.key)).toEqual(["result.1x2", "goals.total", "goals.btts"]);
    expect(v.others.map((f) => [f.family, f.markets.length])).toEqual([
      ["corners", 1],
      ["goals", 1],
    ]);
    expect(bookView(undefined)).toEqual({ lead: [], others: [] });
  });

  test("a market is found with or without the accents of its name (UX-467)", () => {
    const book = {
      families: [
        { key: "corners", markets: [market("corners.total", "corners")] },
        { key: "result", markets: [market("result.1x2", "result")] },
      ],
    } as unknown as MatchOddsBook;
    const found = (typed: string) => {
      const v = bookView(book, typed);
      return [...v.lead, ...v.others.flatMap((f) => f.markets)].map((m) => m.info.key);
    };
    expect(found("Córners")).toEqual(["corners.total"]);
    expect(found("corners")).toEqual(["corners.total"]);
    expect(found("zzqx")).toEqual([]);
  });

  test("opening, highest, lowest and now", () => {
    const p = (odds: number) => ({ t: 0, odds, bookmaker: "x" });
    expect(moveFacts([p(2.2), p(2.24), p(2.02), p(2.05)])).toEqual({
      open: 2.2,
      high: 2.24,
      low: 2.02,
      now: 2.05,
    });
    expect(moveFacts([])).toBeNull();
  });
});

describe("how many houses price a line (UX-340; a price shows from the first house, 21-dic)", () => {
  test("a house counts when it prices at least one selection; one house is enough", () => {
    const line = (books: (string | null)[][]) =>
      ({
        line: null,
        selections: [],
        books: books.map((odds, i) => ({ bookmaker_id: i + 1, odds })),
      }) as unknown as OddsBookLine;
    expect(housesOf(line([["2.10", null, "3.40"]]))).toBe(1);
    expect(
      housesOf(
        line([
          ["2.10", "3.00"],
          [null, null],
          [null, "3.10"],
        ]),
      ),
    ).toBe(2);
    expect(housesOf(line([]))).toBe(0);
  });
});
