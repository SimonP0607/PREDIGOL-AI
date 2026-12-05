/// <reference types="bun" />
/** Lámina L05, «De PrediGol»: the last product days and each built parlay once, by day, as the daily board gives them. */
import { describe, expect, test } from "bun:test";
import type { ParlayRecord } from "@/lib/api/v1/types_records";
import { lastDays, ourEntries } from "./ParlaysHistoryPage";

const parlay = (id: number, legs = 2, status: ParlayRecord["status"] = "WON") =>
  ({
    id,
    status,
    legs: Array.from({ length: legs }, (_, i) => ({ leg_no: i + 1 })),
  }) as unknown as ParlayRecord;

describe("PrediGol's parlay history", () => {
  test("the last days in the product's zone, newest first", () => {
    const days = lastDays(3, Date.parse("2026-12-05T03:00:00Z"));
    expect(days).toEqual(["2026-12-04", "2026-12-03", "2026-12-02"]);
  });

  test("each built parlay once (a multi-day one repeats on every day it spans), the empty ones never", () => {
    const multi = parlay(9, 3, "ACTIVE");
    const out = ourEntries([
      {
        day: "2026-12-05",
        data: { daily_parlay: parlay(1), multiday_parlay: multi, evaluation_mode: false },
      },
      {
        day: "2026-12-04",
        data: { daily_parlay: parlay(2, 0), multiday_parlay: multi, evaluation_mode: false },
      },
      { day: "2026-12-03", data: undefined },
    ]);
    expect(out.map((e) => [e.day, e.kind, e.parlay.id])).toEqual([
      ["2026-12-05", "daily", 1],
      ["2026-12-05", "multiday", 9],
    ]);
  });
});
