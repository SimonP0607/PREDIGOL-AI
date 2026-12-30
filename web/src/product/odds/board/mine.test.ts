/// <reference types="bun" />
/**
 * «Las mías» of Cuotas (UX-568): for each price the best of the reader's houses and markets, what somebody else pays above it kept to be said, a
 * match none of theirs has left out, and the answer before - without every house - left as it came.
 */
import { describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import { placesOf } from "@/product/houses/places";
import { fakeHouses, fakeRows, MARKETS } from "../data/fake";
import type { OddsBoardPage, OddsBoardRow } from "../data/model";
import { minePages, mineRow } from "./mine";
import { mineNote } from "./notes";

setLocale("es");

const RESULT = MARKETS["result"]!.find((m) => m.key === "result.1x2")!;
const page = (rows: OddsBoardRow[]): OddsBoardPage => ({
  market: RESULT,
  period: "FT",
  rows,
  total: rows.length,
  next_cursor: null,
  competitions: [],
  bookmakers: [{ id: 8, name: "Bet365" }],
  generated_at: "2026-11-23T12:00:00Z",
});
const mine = (books: [number, string][], polymarket = false) =>
  placesOf({
    bookmakers: books.map(([provider_id, name]) => ({
      id: 100 + provider_id,
      provider_id,
      name,
      recent: true,
    })),
    exchanges: polymarket ? [{ key: "polymarket", name: "Polymarket", kind: "prediction" }] : [],
  })!;

const ROW: OddsBoardRow = {
  ...fakeRows("result.1x2", "FT", "main")[0]!,
  selections: [
    ["Home", "3.20", 4],
    ["Draw", "3.60", 8],
    ["Away", "2.28", 4],
  ].map(([selection, best_odds, bookmaker_id]) => ({
    ...fakeRows("result.1x2", "FT", "main")[0]!.selections[0]!,
    selection: String(selection),
    best_odds: String(best_odds),
    bookmaker_id: Number(bookmaker_id),
    outlier: false,
  })),
  books: [
    { bookmaker_id: 4, odds: ["3.20", "3.50", "2.28"] },
    { bookmaker_id: 8, odds: ["3.00", "3.60", null] },
    { bookmaker_id: 32, odds: ["3.10", "3.40", null] },
  ],
  exchanges: [{ exchange: "polymarket", odds: ["3.05", "3.60", "2.20"] }],
};
const one = (row: OddsBoardRow, of: ReturnType<typeof mine>) =>
  minePages([page([row])], of)?.[0]?.rows[0];

describe("«Las mías»", () => {
  test("the best of theirs in each price; the best of all goes with it, and with «Mi parlay»", () => {
    const row = one(
      ROW,
      mine(
        [
          [32, "Betano"],
          [8, "Bet365"],
        ],
        true,
      ),
    )!;
    expect(row.selections.map((s) => `${s.selection} ${s.best_odds} ${s.bookmaker_id}`)).toEqual([
      "Home 3.10 32",
      "Draw 3.60 8", // Polymarket pays the same: the one they put first
      "Away 2.20 -2",
    ]);
    expect(row.selections.map((s) => s.of_all?.best_odds)).toEqual(["3.20", "3.60", "2.28"]);
    expect(row.better?.map((s) => s.selection)).toEqual(["Home", "Away"]);
  });

  test("a price none of theirs has is not made up: it is said where it is", () => {
    const row = one(ROW, mine([[32, "Betano"]]))!;
    expect(row.selections.map((s) => s.selection)).toEqual(["Home", "Draw"]);
    expect(row.better?.map((s) => s.selection)).toEqual(["Home", "Draw", "Away"]);
    // theirs are the best of all: nothing above
    const top = one(
      { ...ROW, books: ROW.books!.slice(0, 2) },
      mine([
        [4, "Pinnacle"],
        [8, "Bet365"],
      ]),
    );
    expect(top?.better).toEqual([]);
  });

  test("what is said under a match: who pays more, or that no other house does, never more than is so", () => {
    const names = new Map([
      [4, "Pinnacle"],
      [8, "Bet365"],
      [32, "Betano"],
    ]);
    const sides = { home: "Brighton", away: "Brentford" };
    const said = (row: OddsBoardRow | undefined) =>
      row
        ? mineNote([{ info: RESULT, period: "FT", row, prices: row.selections }], names, sides)
            ?.text
        : null;
    const best = mine([
      [4, "Pinnacle"],
      [8, "Bet365"],
    ]);
    const some = mine([[32, "Betano"]]);
    expect(said(one(ROW, some))).toBe(
      "La mejor en Local: 3,20 en Pinnacle · Empate: 3,60 en Bet365 · Visitante: 2,28 en Pinnacle",
    );
    expect(said(one(ROW, best))).toBe("Ninguna otra casa paga más");
    // a price far above the rest sends nobody there, and nobody hears that no other pays more
    const far = { ...ROW, selections: ROW.selections.map((s, i) => ({ ...s, outlier: i === 0 })) };
    expect(said(one(far, some))).toBe(
      "La mejor en Empate: 3,60 en Bet365 · Visitante: 2,28 en Pinnacle",
    );
    const alone = { ...far, books: [{ bookmaker_id: 8, odds: ["3.00", "3.60", "2.28"] }] };
    expect(said(one(alone, best))).toBeUndefined();
    // in a match, where the price of a house that is not theirs is on show too
    const only = { ...ROW, books: [{ bookmaker_id: 8, odds: ["3.20", "3.60", null] }] };
    expect(said(mineRow(only, best, true))).toBeUndefined();
  });

  test("a price far above the rest is kept apart, and one of theirs keeps its mark", () => {
    const far = { ...ROW, selections: ROW.selections.map((s, i) => ({ ...s, outlier: i === 0 })) };
    expect(one(far, mine([[32, "Betano"]]))?.better?.map((s) => s.outlier)).toEqual([
      true,
      false,
      false,
    ]);
    expect(one(far, mine([[32, "Betano"]]))?.selections[0]?.outlier).toBe(false);
    expect(one(far, mine([[4, "Pinnacle"]]))?.selections[0]?.outlier).toBe(true);
  });

  test("a match none of theirs has goes; the answer without every house stays as it came", () => {
    const rows = fakeHouses(fakeRows("result.1x2", "FT", "main"), RESULT, []);
    expect(minePages([page(rows)], mine([[999, "Otra"]]))?.[0]?.rows).toEqual([]);
    const before = page(fakeRows("result.1x2", "FT", "main"));
    expect(minePages([before], mine([[8, "Bet365"]]))?.[0]).toBe(before);
    expect(minePages(undefined, mine([[8, "Bet365"]]))).toBeUndefined();
    const named = minePages([page(rows)], mine([[32, "Betano"]], true))?.[0]?.bookmakers;
    expect(named?.map((b) => b.name)).toEqual(["Bet365", "Betano", "Polymarket"]);
  });
});
