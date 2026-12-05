/// <reference types="bun" />
/** «Si tomas lo mejor de cada casa» (lámina C02): arithmetic on the prices shown, never a probability of PrediGol. */
import { describe, expect, test } from "bun:test";
import type { CompareGrid } from "../explorer/compare";
import { bestMargin } from "./bestMargin";

const grid = (rows: Array<[string[], number]>): CompareGrid =>
  ({
    selections: rows[0]![0].map(() => ({})),
    rows: rows.map(([odds, margin], i) => ({
      bookmaker_id: i,
      bookmaker: `B${i}`,
      cells: odds.map((o) => ({ odds: o, best: false })),
      margin,
    })),
  }) as unknown as CompareGrid;

describe("the best of each bookmaker", () => {
  test("the combined margin of the best price of each selection, against each bookmaker's own", () => {
    const b = bestMargin(
      grid([
        [["2.05", "3.30", "3.60"], 0.069],
        [["2.00", "3.40", "3.70"], 0.064],
        [["1.98", "3.35", "3.75"], 0.07],
      ]),
    )!;
    expect(b.combined).toBeCloseTo(1 / 2.05 + 1 / 3.4 + 1 / 3.75 - 1, 6);
    expect(b.from).toBe(0.064);
    expect(b.to).toBe(0.07);
  });

  test("nothing with one bookmaker or a column without a price", () => {
    expect(bestMargin(grid([[["2.05", "3.30"], 0.05]]))).toBeNull();
    expect(
      bestMargin(
        grid([
          [["2.05", "0"], 0.05],
          [["2.00", "0"], 0.05],
        ]),
      ),
    ).toBeNull();
  });
});
