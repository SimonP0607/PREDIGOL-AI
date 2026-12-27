/// <reference types="bun" />
/** The prices of the exchanges under the houses' columns (IA-603; UX-546): the same market, period and line, each price in its column, and nothing made up. */
import { describe, expect, test } from "bun:test";
import type { MatchExchanges } from "@/lib/api/v1/types_exchanges";
import { exchangeRows } from "./exchanges";

const AT = "2026-12-27T19:20:00Z";
const seen = (
  key: "kalshi" | "polymarket" | "smarkets",
  name: string,
  over: Partial<MatchExchanges["exchanges"][number]> = {},
) => ({
  key,
  name,
  kind: key === "smarkets" ? ("betting" as const) : ("prediction" as const),
  read_at: AT,
  state: "current" as const,
  prices: 10,
  ...over,
});
const one = (selection: string) => ({ selection, player: null });

const DATA: MatchExchanges = {
  fixture_id: 7,
  kickoff_at: "2026-12-28T15:00:00Z",
  exchanges: [
    seen("kalshi", "Kalshi"),
    seen("polymarket", "Polymarket", { state: "stale" }),
    seen("smarkets", "Smarkets"),
  ],
  markets: [
    {
      key: "result.1x2",
      family: "result",
      period: "FT",
      lines: [
        {
          line: null,
          selections: [one("Home"), one("Draw"), one("Away")],
          exchanges: [
            { exchange: "kalshi", odds: ["2.10", "3.40", "3.55"], asked: ["2.17", "3.57", "3.70"] },
            { exchange: "polymarket", odds: ["2.08", null, null], asked: ["2.12", null, null] },
            {
              exchange: "smarkets",
              odds: ["2.12", "3.45", "3.60"],
              asked: ["2.14", "3.50", "3.65"],
            },
          ],
        },
      ],
    },
    {
      key: "goals.total",
      family: "goals",
      period: "FT",
      lines: [
        {
          line: "2.5",
          selections: [one("Over"), one("Under")],
          exchanges: [{ exchange: "smarkets", odds: ["1.90", "1.98"], asked: ["1.92", "2.00"] }],
        },
        {
          line: "3.5",
          selections: [one("Over"), one("Under")],
          exchanges: [{ exchange: "kalshi", odds: ["3.10", "1.33"], asked: ["3.20", "1.35"] }],
        },
      ],
    },
  ],
};
const RESULT = { market: "result.1x2", period: "FT", line: null };

describe("the exchanges of a line", () => {
  test("in the API's order, after the fee, each price under its column", () => {
    const rows = exchangeRows(DATA, RESULT, [one("Away"), one("Home")]);
    expect(rows.map((r) => r.name)).toEqual(["Kalshi", "Polymarket", "Smarkets"]);
    expect(rows.map((r) => r.cells)).toEqual([
      ["3.55", "2.10"],
      [null, "2.08"],
      ["3.60", "2.12"],
    ]);
    expect(rows.map((r) => r.kind)).toEqual(["prediction", "prediction", "betting"]);
    expect(rows.map((r) => r.stale)).toEqual([false, true, false]);
  });

  test("one with nothing of these columns is not there", () => {
    expect(exchangeRows(DATA, RESULT, [one("Draw")]).map((r) => r.key)).toEqual([
      "kalshi",
      "smarkets",
    ]);
    expect(exchangeRows(DATA, RESULT, [one("Nobody")])).toEqual([]);
  });

  test("the line is the houses', as text or as a number; another line, period or market has its own", () => {
    const goals = [one("Over"), one("Under")];
    const at = (line: string | number | null, period = "FT") =>
      exchangeRows(DATA, { market: "goals.total", period, line }, goals).map((r) => r.key);
    expect(at("2.50")).toEqual(["smarkets"]);
    expect(at(2.5)).toEqual(["smarkets"]);
    expect(at(3.5)).toEqual(["kalshi"]);
    expect(at(4.5)).toEqual([]);
    expect(at(null)).toEqual([]);
    expect(at(2.5, "1H")).toEqual([]);
    expect(exchangeRows(DATA, { ...RESULT, market: "corners.total" }, goals)).toEqual([]);
  });

  test("a player is the one of the name, never another's price", () => {
    const market = {
      key: "player.anytime_scorer",
      family: "players",
      period: "FT" as const,
      lines: [
        {
          line: null,
          selections: [
            { selection: "Player", player: "Hugo Salinas" },
            { selection: "Player", player: "Iker Pardo" },
          ],
          exchanges: [
            { exchange: "smarkets" as const, odds: ["2.50", "4.00"], asked: ["2.55", "4.10"] },
          ],
        },
      ],
    };
    const rows = exchangeRows(
      { ...DATA, markets: [market] },
      { market: "player.anytime_scorer", period: "FT", line: null },
      [
        { selection: "Player", player: "Iker Pardo" },
        { selection: "Player", player: "I. Pardo" },
      ],
    );
    expect(rows.map((r) => r.cells)).toEqual([["4.00", null]]);
  });

  test("off, loading or without prices there is nothing to say", () => {
    expect(exchangeRows(null, RESULT, [one("Home")])).toEqual([]);
    expect(exchangeRows(undefined, RESULT, [one("Home")])).toEqual([]);
    expect(exchangeRows({ ...DATA, exchanges: [], markets: [] }, RESULT, [one("Home")])).toEqual(
      [],
    );
  });
});
