/// <reference types="bun" />
/** What a full day shows before anything is touched (UX-508): which competitions open, how many matches each shows and where the list splits. */
import { describe, expect, test } from "bun:test";
import type { CompetitionGroup } from "./model";
import { ENOUGH, firstOf, limitOf, openByDefault, secondColumn, shownOf, SMALL_DAY } from "./open";

const PREMIER = 39;
const NOBODY = () => false;

/** A competition with `n` matches: `league` is its number in the feed (39, the Premier League, is a big one). */
const group = (id: number, n: number, league = 5000 + id): CompetitionGroup =>
  ({
    id,
    competition: { id, name: `Liga ${id}`, provider_league_id: league },
    items: Array.from({ length: n }, (_, i) => ({ match: { id: id * 1000 + i } })),
    live: 0,
  }) as unknown as CompetitionGroup;

describe("the competitions that open by themselves", () => {
  test("on a full day, the big ones and the reader's own", () => {
    const day = [group(1, 10, PREMIER), group(2, 12), group(3, 12), group(4, 12)];
    expect([...openByDefault(day, NOBODY)]).toEqual([1]);
    expect([...openByDefault(day, (g) => g.id === 4)].sort()).toEqual([1, 4]);
  });

  test("a day without a big league opens the first ones until there is enough to read", () => {
    const day = [group(1, 3), group(2, 4), group(3, 12), group(4, 12)];
    const open = openByDefault(day, NOBODY);
    expect([...open]).toEqual([1, 2, 3]);
    // 3 + 4 + the half dozen a competition of the rest shows
    expect(3 + 4 + shownOf(day[2]!, limitOf(day[2]!))).toBeGreaterThanOrEqual(ENOUGH);
  });

  test("a small day is read whole", () => {
    const day = [group(1, 8), group(2, 8), group(3, SMALL_DAY - 16)];
    expect(openByDefault(day, NOBODY).size).toBe(3);
    expect(openByDefault([...day, group(4, 9)], NOBODY).size).toBeLessThan(4);
  });

  test("a match more than the limit is not worth a button; a big one shows a whole matchday", () => {
    expect(shownOf(group(1, 7), limitOf(group(1, 7)))).toBe(7);
    expect(shownOf(group(1, 8), limitOf(group(1, 8)))).toBe(6);
    expect(shownOf(group(1, 11, PREMIER), limitOf(group(1, 11, PREMIER)))).toBe(11);
    expect(shownOf(group(1, 18, PREMIER), limitOf(group(1, 18, PREMIER)))).toBe(10);
    expect(shownOf(group(1, 40), undefined)).toBe(40);
  });

  test("a match of the reader's own is never behind «Ver los N partidos»", () => {
    const g = group(1, 12);
    const last = g.items[11]!.match.id;
    const ids = firstOf(g, 6, (it) => it.match.id === last).map((it) => it.match.id);
    expect(ids).toEqual([...g.items.slice(0, 6).map((it) => it.match.id), last]);
  });
});

describe("where the second column begins", () => {
  const open = (ids: number[]) => (g: CompetitionGroup) => ids.includes(g.id);

  test("each column takes about half, and the order goes down the first and on in the second", () => {
    const closed = Array.from({ length: 12 }, (_, i) => group(10 + i, 12));
    const day = [group(1, 10, PREMIER), ...closed];
    // 10 matches and its header against twelve headers
    expect(secondColumn(day, open([1]), true)).toBe(1);
    // everything closed: half and half
    expect(secondColumn(closed, open([]), true)).toBe(6);
  });

  test("one competition alone, or none: a single column", () => {
    expect(secondColumn([group(1, 4)], open([1]), true)).toBe(1);
    expect(secondColumn([], open([]), true)).toBe(0);
  });

  test("it does not depend on what is in play", () => {
    const day = [group(1, 5), group(2, 5), group(3, 5), group(4, 5)];
    const before = secondColumn(day, open([1, 2, 3, 4]), true);
    const during = day.map((g) => ({ ...g, live: 3 }));
    expect(secondColumn(during, open([1, 2, 3, 4]), true)).toBe(before);
  });
});
