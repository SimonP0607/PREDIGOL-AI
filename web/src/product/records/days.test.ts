/// <reference types="bun" />
import { describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import { daySummary, recentDays, stripDays, summaryText } from "./days";

describe("the day's picks navigation (REVIEW point 12)", () => {
  test("today and the six days before it, newest first", () => {
    expect(recentDays("2026-10-11")).toEqual([
      "2026-10-11",
      "2026-10-10",
      "2026-10-09",
      "2026-10-08",
      "2026-10-07",
      "2026-10-06",
      "2026-10-05",
    ]);
  });

  test("the strip, oldest first: the last seven days, or some gone by and some to come with today in the middle (UX-617)", () => {
    expect(stripDays("2026-10-11", "2026-10-11", 0)).toEqual(recentDays("2026-10-11").reverse());
    const strip = stripDays("2026-12-31", "2026-12-31", 3);
    expect(strip).toHaveLength(7);
    expect(strip[0]).toBe("2026-12-28");
    expect(strip[3]).toBe("2026-12-31");
    expect(strip[6]).toBe("2027-01-03");
    // the last day there is does not move it, and one further back brings the week it opens
    expect(stripDays("2027-01-03", "2026-12-31", 3)).toEqual(strip);
    expect(stripDays("2026-12-20", "2026-12-31", 3)[0]).toBe("2026-12-20");
    expect(stripDays("2026-12-20", "2026-12-31", 3)[6]).toBe("2026-12-26");
  });

  test("a day's result: every pick once - won, lost, void, open - and the units (plan PICKS, D3)", () => {
    expect(
      daySummary([
        { status: "LOSS", profit_units: "-1.00" },
        { status: "WIN", profit_units: "2.75" },
        { status: "HALF_LOSS", profit_units: "-0.50" },
        { status: "PENDING", profit_units: null },
        { status: "VOID", profit_units: "0.00" },
      ]),
    ).toEqual({
      count: 5,
      won: 1,
      lost: 2,
      voids: 1,
      open: 1,
      halfWon: 0,
      halfLost: 1,
      units: 1.25,
    });
    expect(daySummary([{ status: "PENDING", profit_units: null }]).units).toBeNull();
  });

  test("the summary adds up to the count, and a half result is said beside its own side", () => {
    const sum = daySummary([
      { status: "LOSS", profit_units: "-1.00" },
      { status: "HALF_WIN", profit_units: "0.40" },
      { status: "HALF_LOSS", profit_units: "-0.50" },
      { status: "PENDING", profit_units: null },
      { status: "VOID", profit_units: "0.00" },
    ]);
    expect(sum.won + sum.lost + sum.voids + sum.open).toBe(sum.count);
    expect(summaryText(sum)).toBe(
      "5 picks · 1 ganado (1 a medias) · 2 perdidos (1 a medias) · 1 anulado o devuelto · 1 por terminar",
    );
    setLocale("en");
    try {
      expect(summaryText(sum)).toMatch(
        /^5 picks · 1 won \(1 .+\) · 2 lost \(1 .+\) · 1 void or returned · 1 to finish$/,
      );
    } finally {
      setLocale("es");
    }
  });

  test("only what there is: no zeros, and before the first match just how many (UX-510)", () => {
    const open = { status: "PENDING", profit_units: null } as const;
    expect(summaryText(daySummary([{ status: "WIN", profit_units: "1.00" }, open]))).toBe(
      "2 picks · 1 ganado · 1 por terminar",
    );
    expect(summaryText(daySummary([open, open, open]))).toBe("3 picks");
    expect(
      summaryText(
        daySummary([
          { status: "WIN", profit_units: "1.00" },
          { status: "LOSS", profit_units: "-1.00" },
        ]),
      ),
    ).toBe("2 picks · 1 ganado · 1 perdido");
  });
});
