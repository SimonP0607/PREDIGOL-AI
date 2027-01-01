/// <reference types="bun" />
/**
 * The forecasts of a day (UX-617): the share is the match's own, how often one like it comes true is the record's own range, a match counts
 * only with its result in regular time, and the few a list opens with are the ones of the leagues most readers look for.
 */
import { describe, expect, test } from "bun:test";
import type { MatchItem } from "@/product/matches/model";
import type { Transparency } from "@/lib/api/v1/types_transparency";
import {
  clearOnes,
  dayForecasts,
  dayHits,
  evenOnes,
  firstOf,
  halves,
  happensOf,
  mainOnes,
  winnerBins,
} from "./model";
import { BINS, item, record } from "./fixtures";

const ids = (list: ReadonlyArray<{ item: MatchItem }>) => list.map((f) => f.item.match.id);

describe("how often a forecast like it comes true", () => {
  test("between what the record's two nearest ranges saw, as a whole number of a hundred", () => {
    // 0.546 came true 0.541 and 0.647, 0.639: nothing jumps ten points where one range ends and the next begins
    expect(happensOf(BINS, 0.546)).toBe(54);
    expect(happensOf(BINS, 0.5999)).toBe(59);
    expect(happensOf(BINS, 0.6)).toBe(59);
    expect(happensOf(BINS, 0.638)).toBe(63);
    expect(happensOf(BINS, 0.647)).toBe(64);
    // past the last average, that range's own
    expect(happensOf(BINS, 0.95)).toBe(94);
    expect(happensOf(BINS, 1)).toBe(94);
  });

  test("a range alone says its own: the one beside it is missing or was never seen", () => {
    const alone = BINS.filter((b) => b.low === "0.6");
    expect(happensOf(alone, 0.61)).toBe(64);
    const blind = BINS.map((b) => (b.low === "0.5" ? { ...b, observed: null as never } : b));
    expect(happensOf(blind, 0.61)).toBe(64);
    expect(happensOf(blind, 0.55)).toBeNull();
  });

  test("a range the record does not have, or the record closed or not calibrated: nothing is said", () => {
    expect(happensOf(BINS, 0.05)).toBeNull();
    expect(happensOf([], 0.6)).toBeNull();
    expect(winnerBins(null)).toEqual([]);
    expect(winnerBins(undefined)).toEqual([]);
    expect(winnerBins(record())).toHaveLength(BINS.length);
    const young = record();
    (young.forecasts[0] as Transparency["forecasts"][number]).state = "INSUFFICIENT_DATA" as never;
    expect(winnerBins(young)).toEqual([]);
  });
});

describe("which matches have one", () => {
  test("with the three shares, said for good, and still to be played or played", () => {
    const day = dayForecasts(
      [
        item(1, "60/25/15"),
        item(2, null),
        item(3, "50/30/20", { preliminary: true }),
        item(4, "50/30/20", { group: "postponed" }),
        item(5, "50/30/20", { group: "cancelled" }),
        item(6, "20/25/55", { group: "live" }),
        item(7, "20/25/55", { group: "finished", score: [0, 1] }),
        item(8, "50/30/20", { group: "awaiting" }),
      ],
      BINS,
    );
    expect(ids(day)).toEqual([1, 6, 7, 8]);
    expect(day[0]).toMatchObject({ top: "home", topPercent: 60, value: 0.6, happens: 59 });
  });

  test("it came true or not by the ninety minutes, and only once there is a result", () => {
    const of = (forecast: string, over: Parameters<typeof item>[2]) =>
      dayForecasts([item(1, forecast, over)], BINS)[0]!.hit;
    expect(of("60/25/15", {})).toBeNull();
    expect(of("60/25/15", { group: "live" })).toBeNull();
    expect(of("60/25/15", { group: "finished", score: [2, 0] })).toBe(true);
    expect(of("60/25/15", { group: "finished", score: [1, 1] })).toBe(false);
    expect(of("25/45/30", { group: "finished", score: [1, 1] })).toBe(true);
    // the home side goes through on penalties: at ninety minutes it was a draw
    expect(of("60/25/15", { group: "finished", score: [1, 1], pens: [4, 2] })).toBe(false);
    // over, and its result has not come yet
    expect(of("60/25/15", { group: "finished" })).toBeNull();
  });

  test("what a day comes to counts the ones with their result", () => {
    const day = dayForecasts(
      [
        item(1, "60/25/15", { group: "finished", score: [2, 0] }),
        item(2, "60/25/15", { group: "finished", score: [0, 2] }),
        item(3, "60/25/15", { group: "finished" }),
        item(4, "60/25/15"),
      ],
      BINS,
    );
    // two said at 60 %: one of them was to be expected
    expect(dayHits(day)).toEqual({ hits: 1, count: 2, expected: 1 });
    // what is left by the hour, and what is over with the last one first
    expect(ids(halves(day).left)).toEqual([4]);
    expect(ids(halves(day).over)).toEqual([3, 2, 1]);
    // one that began and whose result nobody has said is not still to be played
    const stuck = dayForecasts([item(5, "60/25/15", { group: "awaiting" })], BINS);
    expect(halves(stuck).left).toEqual([]);
    expect(ids(halves(stuck).over)).toEqual([5]);
  });
});

describe("the lists that open a day", () => {
  const day = dayForecasts(
    [
      item(1, "34/33/33"),
      item(2, "95/4/1"),
      item(3, "49/26/25"),
      item(4, "20/25/55", { league: 39 }),
      item(5, "40/30/30", { league: 239 }),
      item(6, "50/30/20", { league: 307 }),
      item(7, "70/20/10"),
    ],
    BINS,
  );

  test("a clear favourite from one of every two on, the clearest first; even, the most even first; and the rest in neither", () => {
    expect(ids(clearOnes(day))).toEqual([2, 7, 4, 6]);
    expect(ids(evenOnes(day))).toEqual([1, 5]);
    expect(ids(mainOnes(day))).toEqual([4, 5]);
  });

  test("the few it opens with: the main leagues, the ones that follow, the rest - and in the list's own order", () => {
    // the Premier League and the Saudi league before two leagues nobody knows
    expect(ids(firstOf(clearOnes(day), 2).rows)).toEqual([4, 6]);
    expect(ids(firstOf(clearOnes(day), 3).rows)).toEqual([2, 4, 6]);
    expect(ids(firstOf(clearOnes(day), 9).rows)).toEqual([2, 7, 4, 6]);
  });

  test("it says «de las ligas principales» only when all of them are, and others are left out", () => {
    expect(firstOf(clearOnes(day), 1).main).toBe(true);
    expect(firstOf(clearOnes(day), 2).main).toBe(false);
    expect(firstOf(mainOnes(day), 2).main).toBe(false);
  });
});
