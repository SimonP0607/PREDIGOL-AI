/// <reference types="bun" />
/**
 * «Tus partidos» (plan UX, A9 and A13; UX-506), from one board cut in the reader's day and zone: today's in the order they matter - in play,
 * to come, waiting for their result, over -, what comes next once none is left to play, and which ones the other blocks leave out. The
 * reader's own matches are the ones the API marks as theirs (``followed``); an API from before A13 marks the suggested ones only.
 */
import { describe, expect, test } from "bun:test";
import type { NextFixture, Today, TodayMatch } from "@/lib/api/v1/types_today";
import {
  NEXT_AFTER,
  NEXT_FAVOURITES,
  TODAY_ROWS,
  followedOf,
  idsOf,
  mineToday,
  minutesTo,
  myMatches,
  nextOfFavourites,
  phaseOf,
  suggestedView,
} from "./today";

const TZ = "America/Bogota";
/** Saturday 24 October 2026, 15:00 in Bogotá (20:00 UTC). */
const NOW = Date.parse("2026-10-24T20:00:00Z");
const H = 3_600_000;

let next = 1;
function m(over: Partial<TodayMatch> & { at: number }): TodayMatch {
  const { at, ...rest } = over;
  const id = next++;
  return {
    fixture_id: id,
    kickoff_at: new Date(at).toISOString(),
    status_group: "scheduled",
    status: "NS",
    elapsed: null,
    goals_home: null,
    goals_away: null,
    competition: {
      id: 1,
      name: "Liga BetPlay",
      country: "Colombia",
      logo_url: null,
      flag_url: null,
    },
    home: { id: 10 + id, name: `Local ${id}`, logo_url: null },
    away: { id: 100 + id, name: `Visita ${id}`, logo_url: null },
    suggested: true,
    forecast: null,
    headline: null,
    has_reading: false,
    context: [],
    ...rest,
  };
}

const live = (at: number, extra: Partial<TodayMatch> = {}) =>
  m({
    at,
    status_group: "live",
    status: "2H",
    elapsed: 61,
    goals_home: 1,
    goals_away: 0,
    ...extra,
  });
const over = (at: number, extra: Partial<TodayMatch> = {}) =>
  m({ at, status_group: "finished", status: "FT", goals_home: 2, goals_away: 2, ...extra });

const ids = (rows: readonly { fixture_id: number }[]) => rows.map((x) => x.fixture_id);

describe("the reader's matches of today", () => {
  test("in play first, then the ones to come, then the ones that ended - the last one first", () => {
    const later = m({ at: NOW + 3 * H });
    const soon = m({ at: NOW + 1 * H });
    const playing = live(NOW - 1 * H);
    const early = over(NOW - 8 * H);
    const done = over(NOW - 4 * H);
    const elsewhere = m({ at: NOW + 2 * H, suggested: false });
    const tomorrow = m({ at: NOW + 20 * H }); // 11:00 on Sunday in Bogotá
    const yesterday = over(NOW - 24 * H);
    const all = [later, soon, early, playing, done, elsewhere, tomorrow, yesterday];
    expect(ids(mineToday(all, TZ, NOW))).toEqual(ids([playing, soon, later, done, early]));
  });

  test("the reader's own day: Madrid's evening is past Bogotá's midnight", () => {
    const night = m({ at: Date.parse("2026-10-25T03:30:00Z") }); // 22:30 Bogotá · 04:30 Madrid (Sunday)
    expect(mineToday([night], TZ, NOW)).toHaveLength(1);
    expect(mineToday([night], "Europe/Madrid", NOW)).toHaveLength(0);
  });

  test("a match still in play from yesterday stays, at the top; a stale one from days ago does not", () => {
    const midnight = Date.parse("2026-10-25T05:15:00Z"); // 00:15 on Sunday in Bogotá
    const sinceYesterday = live(Date.parse("2026-10-25T04:30:00Z")); // kicked off 23:30 on Saturday
    const stale = live(midnight - 72 * H);
    const soon = m({ at: midnight + 2 * H });
    expect(ids(mineToday([soon, stale, sinceYesterday], TZ, midnight))).toEqual(
      ids([sinceYesterday, soon]),
    );
  });

  test("a stale «in play» is waiting for its result: after the matches to come, never as live", () => {
    const stale = m({ at: NOW - 5 * H, status_group: "live", status: "2H" });
    const soon = m({ at: NOW + 1 * H });
    const done = over(NOW - 6 * H);
    expect(phaseOf(stale, NOW)).toBe("awaiting");
    expect(ids(mineToday([stale, done, soon], TZ, NOW))).toEqual(ids([soon, stale, done]));
  });

  test("a missing provider code reads the stored group", () => {
    expect(phaseOf(m({ at: NOW - 2 * H, status: null, status_group: "finished" }), NOW)).toBe(
      "finished",
    );
    expect(phaseOf(m({ at: NOW + H, status: null, status_group: "postponed" }), NOW)).toBe(
      "postponed",
    );
  });
});

describe("minutes to a kick-off", () => {
  const at = (ms: number) => new Date(NOW + ms).toISOString();
  const MIN = 60_000;

  test("inside the hour, rounded up; not before, and not once it should have begun", () => {
    expect(minutesTo(at(25 * MIN), NOW)).toBe(25);
    expect(minutesTo(at(24 * MIN + 1), NOW)).toBe(25);
    expect(minutesTo(at(60 * MIN), NOW)).toBe(60);
    expect(minutesTo(at(1), NOW)).toBe(1);
    expect(minutesTo(at(61 * MIN), NOW)).toBeNull();
    expect(minutesTo(at(0), NOW)).toBeNull();
    expect(minutesTo(at(-5 * MIN), NOW)).toBeNull();
  });
});

describe("A13 · the reader's own matches, as the API marks them", () => {
  const team = { kind: "team" as const, names: ["Atlético Nacional"] };
  const league = { kind: "league" as const, names: ["Liga BetPlay"] };

  test("the API's mark decides: a followed team's match elsewhere is theirs, a suggested league they do not follow is not", () => {
    const theirs = m({ at: NOW + H, suggested: false, followed: team });
    const notTheirs = m({ at: NOW + 2 * H, suggested: true, followed: null });
    const byLeague = m({ at: NOW + 3 * H, suggested: false, followed: league });
    expect(ids(mineToday([theirs, notTheirs, byLeague], TZ, NOW))).toEqual(ids([theirs, byLeague]));
  });

  test("an API from before A13 (no mark at all): the suggested ones count as the reader's, by their league", () => {
    expect(followedOf(m({ at: NOW, suggested: true }))).toEqual(league);
    expect(followedOf(m({ at: NOW, suggested: false }))).toBeNull();
    expect(followedOf(m({ at: NOW, suggested: true, followed: null }))).toBeNull();
  });

  const day = (following: Today["following"], matches: TodayMatch[] = []): Today => ({
    day: "2026-10-24",
    suggested: [],
    suggested_team: null,
    matches: { data: matches, status: "ok", reason: null },
    no_pick: {
      data: { day: "2026-10-24", state: "none", stage: null, reason: null, matches: 0 },
      status: "ok",
      reason: null,
    },
    ...(following === undefined ? {} : { following }),
  });
  const nf = (id: number, at: number, name: string): NextFixture => ({
    followed: { kind: "team", names: [name] },
    fixture_id: id,
    kickoff_at: new Date(at).toISOString(),
    competition: {
      id: 1,
      name: "Liga BetPlay",
      country: "Colombia",
      logo_url: null,
      flag_url: null,
    },
    home: { id: 1, name: "A", logo_url: null },
    away: { id: 2, name: "B", logo_url: null },
  });

  test("labelled as suggested while the reader chose none, with personalisation off, or with an API from before A13", () => {
    const mine = { suggested: false, personalization: true, leagues: [], teams: [], next: [] };
    expect(suggestedView(day(mine))).toBe(false);
    expect(suggestedView(day({ ...mine, suggested: true }))).toBe(true);
    expect(suggestedView(day(undefined))).toBe(true);
  });

  test("their leagues do not play today: the next match of each favourite still to come, in kick-off order", () => {
    const next = [
      nf(3, NOW + 50 * H, "Millonarios"),
      nf(1, NOW + 5 * H, "Nacional"),
      nf(1, NOW + 5 * H, "Liga BetPlay"), // a team and its league share the match: one row
      nf(2, NOW - H, "Santa Fe"), // already kicked off since the API answered
      ...Array.from({ length: 8 }, (_, i) => nf(10 + i, NOW + (60 + i) * H, `Equipo ${i}`)),
    ];
    const shown = nextOfFavourites(
      day({ suggested: false, personalization: true, leagues: [], teams: [], next }),
      NOW,
    );
    expect(shown.map((n) => n.fixture_id).slice(0, 3)).toEqual([1, 3, 10]);
    expect(shown).toHaveLength(NEXT_FAVOURITES);
    expect(nextOfFavourites(day(undefined), NOW)).toEqual([]);
  });

  describe("«Tus partidos»: today's, or what comes next", () => {
    const nexts = (n: number, from = 40) =>
      Array.from({ length: n }, (_, i) => nf(700 + i, NOW + (from + i) * H, `Equipo ${i}`));
    const own = (matches: TodayMatch[], next: NextFixture[]) =>
      day({ suggested: false, personalization: true, leagues: [], teams: [], next }, matches);

    test("while one of theirs is left to play today, only today's", () => {
      const soon = m({ at: NOW + H, followed: team });
      const done = over(NOW - 4 * H, { followed: team });
      const mine = myMatches(own([soon, done], nexts(4)), TZ, NOW);
      expect(ids(mine.today)).toEqual(ids([soon, done]));
      expect(mine).toMatchObject({ more: 0, next: [] });
    });

    test("once all of theirs ended: the scores, and a few of what comes next", () => {
      const done = over(NOW - 4 * H, { followed: team });
      const mine = myMatches(own([done], nexts(6)), TZ, NOW);
      expect(ids(mine.today)).toEqual([done.fixture_id]);
      expect(ids(mine.next)).toEqual([700, 701, 702]);
      expect(mine.next).toHaveLength(NEXT_AFTER);
    });

    test("none of theirs plays today: what comes next, whole", () => {
      const mine = myMatches(own([m({ at: NOW + H, followed: null })], nexts(9)), TZ, NOW);
      expect(mine.today).toEqual([]);
      expect(mine.next).toHaveLength(NEXT_FAVOURITES);
    });

    test("a day with more of theirs than the block lists says how many are left", () => {
      const many = Array.from({ length: TODAY_ROWS + 3 }, (_, i) =>
        m({ at: NOW + (i + 1) * 600_000, followed: league }),
      );
      const mine = myMatches(own(many, []), TZ, NOW);
      expect(mine.today).toHaveLength(TODAY_ROWS);
      expect(mine.more).toBe(3);
    });

    test("the other blocks leave out the ones shown - and only those", () => {
      const done = over(NOW - 4 * H, { followed: team });
      const mine = myMatches(own([done], nexts(2)), TZ, NOW);
      expect([...idsOf(mine)].sort()).toEqual([done.fixture_id, 700, 701].sort());
    });
  });
});
