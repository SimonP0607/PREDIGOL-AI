// UX-630: how often a day's board is asked for again
import { describe, expect, test } from "bun:test";
import { shiftDay, todayKey } from "@/lib/time";
import { live } from "./queries";

describe("the board of a day", () => {
  const today = todayKey("America/Bogota");

  test("today's, every two minutes; one that is over, every ten", () => {
    expect(live.daily(undefined).refetchInterval).toBe(2 * 60_000);
    expect(live.daily(undefined, today).refetchInterval).toBe(2 * 60_000);
    expect(live.daily(undefined, shiftDay(today, -1)).refetchInterval).toBe(10 * 60_000);
  });
});
