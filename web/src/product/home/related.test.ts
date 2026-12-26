/// <reference types="bun" />
/**
 * Which of the day's picks are the reader's, and why (closing plan 3.2; UX-506). The API names each by its rank and its match, and the
 * card of the day's set says it (records/dailyHome.test.tsx: a rank that the set gave to another match gets no chip).
 */
import { describe, expect, test } from "bun:test";
import type { RelatedPick, RelatedPicks } from "@/lib/api/v1/types_me_today";
import { mineByRank, mineReasons } from "./related";

const pick = (rank: number, fixture: number, over: Partial<RelatedPick> = {}): RelatedPick => ({
  rank,
  fixture_id: fixture,
  market_key: "1X2",
  followed: null,
  market_followed: false,
  ...over,
});
const picks = (items: RelatedPick[], published = 3): RelatedPicks => ({
  day: "2026-11-05",
  published,
  items,
});

describe("why a pick is the reader's", () => {
  test("team, player, league, market - in that order, each with what it names", () => {
    const all = pick(1, 100, {
      followed: { kind: "team", names: ["Nacional"] },
      players: ["Jugador Uno"],
      market_followed: true,
    });
    expect(mineReasons(all, "1X2")).toEqual([
      { kind: "team", names: ["Nacional"] },
      { kind: "player", names: ["Jugador Uno"] },
      { kind: "market", names: ["1X2"] },
    ]);
    const league = pick(2, 101, { followed: { kind: "league", names: ["Liga BetPlay"] } });
    expect(mineReasons(league, "1X2")).toEqual([{ kind: "league", names: ["Liga BetPlay"] }]);
  });

  test("an API from before the players says nothing of them; a pick with no reason has none", () => {
    expect(mineReasons(pick(1, 100), "1X2")).toEqual([]);
    expect(mineReasons(pick(1, 100, { market_followed: true }), "OU")).toEqual([
      { kind: "market", names: ["OU"] },
    ]);
  });

  test("by rank; none while the day's picks or the favourites are not known", () => {
    const map = mineByRank(picks([pick(2, 101), pick(5, 104)]));
    expect([...map.keys()]).toEqual([2, 5]);
    expect(mineByRank(null).size).toBe(0);
    expect(mineByRank(undefined).size).toBe(0);
  });
});
