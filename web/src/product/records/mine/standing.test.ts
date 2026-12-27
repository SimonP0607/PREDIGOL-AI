/// <reference types="bun" />
/** How a saved record stands (Mis picks, UX-512): which open one goes first, how far a parlay has got, when its prices were read. */
import { describe, expect, test } from "bun:test";
import type { MatchRef, ResultStatus, UserParlayLeg } from "@/lib/api/v1/types_records";
import { goingOf, nextAt, pricesRead } from "./standing";

const NOW = Date.parse("2030-01-02T18:00:00Z");
const leg = (
  kickoff_at: string,
  status: ResultStatus = "PENDING",
  short = "NS",
  phase = "scheduled",
) =>
  ({
    match: { kickoff_at, status_short: short, phase } as MatchRef,
    status,
    odds_captured_at: null,
  }) as unknown as UserParlayLeg;

const later = leg("2030-01-02T20:00:00Z");
const tomorrow = leg("2030-01-03T20:00:00Z");
const live = leg("2030-01-02T17:10:00Z", "PENDING", "2H", "live");
const won = leg("2030-01-01T17:00:00Z", "WIN", "FT", "finished");
const unsettled = leg("2030-01-02T15:00:00Z", "PENDING", "FT", "finished");

describe("which open record goes first", () => {
  test("the one being played, then one over and not settled, then the soonest", () => {
    const at = [[tomorrow], [later, tomorrow], [won, unsettled], [won, live, tomorrow]].map((l) =>
      nextAt(l, NOW),
    );
    expect(at[3]).toBe(0);
    expect(at[2]!).toBeLessThan(at[1]!);
    expect(at[1]!).toBeLessThan(at[0]!);
  });

  test("a selection already settled does not count: the next one to be decided does", () => {
    expect(nextAt([won, tomorrow], NOW)).toBe(Date.parse(tomorrow.match.kickoff_at));
  });
});

describe("how far an open parlay has got", () => {
  test("before its first match, when it starts", () => {
    expect(goingOf({ legs: [tomorrow, later] }, NOW)).toEqual({
      state: "starts",
      at: later.match.kickoff_at,
    });
  });

  test("with a match being played", () => {
    expect(goingOf({ legs: [won, live, tomorrow] }, NOW)).toEqual({
      state: "playing",
      won: 1,
      total: 3,
    });
  });

  test("between two of its matches, when it goes on", () => {
    expect(goingOf({ legs: [won, later] }, NOW)).toEqual({
      state: "goesOn",
      won: 1,
      total: 2,
      at: later.match.kickoff_at,
    });
    // one over and not settled yet is no longer «empieza»
    expect(goingOf({ legs: [unsettled, later] }, NOW).state).toBe("goesOn");
  });

  test("all played and one without its result yet: waiting", () => {
    expect(goingOf({ legs: [won, unsettled] }, NOW)).toEqual({
      state: "waiting",
      won: 1,
      total: 2,
    });
  });
});

describe("when the prices of a parlay were read", () => {
  const read = (...at: Array<string | null>) =>
    pricesRead({
      legs: at.map((odds_captured_at) => ({ ...later, odds_captured_at })) as UserParlayLeg[],
    });

  test("one moment, two moments, and none", () => {
    expect(read("2030-01-02T15:04:10Z", "2030-01-02T15:04:55Z")?.same).toBe(true);
    expect(read("2030-01-02T15:04:10Z", "2030-01-01T22:00:00Z", null)).toEqual({
      from: "2030-01-01T22:00:00Z",
      to: "2030-01-02T15:04:10Z",
      same: false,
    });
    expect(read(null, null)).toBeNull();
  });
});
