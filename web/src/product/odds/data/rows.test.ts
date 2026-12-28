/// <reference types="bun" />
/** The board's rows: when their prices were last read, the lines on offer and the prices that moved between two updates. */
import { describe, expect, test } from "bun:test";
import { FAKE_NOW, fakeRows } from "./fake";
import type { OddsBoardRow } from "./model";
import { afterUpdate, lineOptions, priceMap, priceMoves, rowReadAt, sameLine } from "./rows";

const HOUR = 3_600_000;
const rows = fakeRows("result.1x2", "FT", "main");
const ids = (list: readonly OddsBoardRow[]) => list.map((r) => r.fixture_id);

test("a row is as old as its last reading, not as when those prices were first fetched (UX-501)", () => {
  const row = rows[0]!;
  expect(rowReadAt(row)).toBe(row.captured_at);
  const again = new Date(FAKE_NOW - 10 * 60_000).toISOString();
  expect(rowReadAt({ ...row, checked_at: again })).toBe(again);
});

describe("lines", () => {
  test("every line the rows have, low to high, each once", () => {
    const ah = fakeRows("result.asian_handicap", "FT", "main");
    expect(lineOptions(ah)).toEqual([-2, -1.5, -1, -0.75, -0.5, -0.25, 0, 0.25, 0.5, 1]);
    expect(lineOptions(rows)).toEqual([]);
  });

  test("two lines are the same whatever their text", () => {
    expect(sameLine("2.50", 2.5)).toBe(true);
    expect(sameLine("-0.25", "0.25")).toBe(false);
    expect(sameLine(null, undefined)).toBe(true);
    expect(sameLine(null, "0")).toBe(false);
  });

  test("a board asked at a line lists only the matches that have it", () => {
    expect(ids(fakeRows("goals.total", "FT", "4.5"))).toEqual([7820, 7823]);
  });
});

describe("price changes", () => {
  test("up and down between two updates; a price new to the board did not move", () => {
    const before = priceMap(rows);
    const next = rows.map((r) =>
      r.fixture_id === 7819
        ? {
            ...r,
            selections: r.selections.map((s, i) =>
              i === 0 ? { ...s, best_odds: "9.99" } : i === 1 ? { ...s, best_odds: "1.01" } : s,
            ),
          }
        : r,
    );
    const extra = { ...rows[0]!, fixture_id: 9999 };
    const moves = priceMoves(before, priceMap([...next, extra]));
    expect([...moves.entries()]).toEqual([
      ["7819|Home||", "up"],
      ["7819|Draw||", "down"],
    ]);
    expect(priceMoves(before, priceMap(rows)).size).toBe(0);
  });

  test("another board starts afresh, and what stays on screen while it comes is nobody's (UX-568)", () => {
    const best = new Map([["1|Home||", 2.2]]);
    const theirs = new Map([["1|Home||", 2.03]]);
    const all = afterUpdate(null, { board: "all", at: 10, prices: best }).held;
    // «Las mías» chosen: the best of all stays on screen until theirs come, and theirs are not «lower than the last update»
    const waiting = afterUpdate(all, { board: null, at: 0, prices: best });
    expect(waiting).toEqual({ held: null, moves: new Map() });
    const own = afterUpdate(waiting.held, { board: "mine", at: 20, prices: theirs });
    expect(own.moves?.size).toBe(0);
    // the same answer again says nothing new; the next update does
    expect(afterUpdate(own.held, { board: "mine", at: 20, prices: best }).moves).toBeNull();
    const next = afterUpdate(own.held, { board: "mine", at: 30, prices: best });
    expect([...(next.moves ?? [])]).toEqual([["1|Home||", "up"]]);
  });
});

test("the fake board's kick-offs are the hours the fixtures say", () => {
  expect(rows.map((r) => (Date.parse(r.kickoff_at) - FAKE_NOW) / HOUR)).toEqual([3, 5, 26, 30, 50]);
});
