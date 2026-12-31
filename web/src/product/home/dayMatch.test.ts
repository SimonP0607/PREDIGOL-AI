/// <reference types="bun" />
/**
 * The match Inicio opens with on a day without picks (UX-618): the reader's team, then what is played for something, then the leagues most
 * followed; today's before tomorrow's; and only with its three outcomes.
 */
import { afterEach, beforeEach, describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import type { HomeAtStake } from "@/lib/api/v1/types_product";
import type { Today, TodayMatch } from "@/lib/api/v1/types_today";
import { dayMatch, threeOf } from "./dayMatch";
import { myMatches } from "./today";

const TZ = "America/Bogota";
/** Thursday 31 December 2026, 9:00 in Bogotá. */
const NOW = Date.parse("2026-12-31T14:00:00Z");
const at = (hours: number) => new Date(NOW + hours * 3_600_000).toISOString();

beforeEach(() => setLocale("es"));
afterEach(() => setLocale("es"));

const three = (home: string, draw: string, away: string) => {
  const top = Math.max(Number(home), Number(draw), Number(away));
  return {
    outcome: Number(home) === top ? "home" : Number(draw) === top ? "draw" : "away",
    probability: String(top),
    calibrated: true,
    home,
    draw,
    away,
  };
};
const match = (id: number, hours: number, over: Record<string, unknown> = {}): TodayMatch =>
  ({
    fixture_id: id,
    kickoff_at: at(hours),
    status_group: "scheduled",
    status: "NS",
    elapsed: null,
    goals_home: null,
    goals_away: null,
    competition: { id: 1, name: "Pro League", country: "Saudi-Arabia", logo_url: null },
    home: { id: id * 10, name: `Local ${id}`, logo_url: null },
    away: { id: id * 10 + 1, name: `Visita ${id}`, logo_url: null },
    suggested: false,
    followed: null,
    forecast: three("0.638", "0.203", "0.159"),
    headline: null,
    has_reading: false,
    context: [],
    ...over,
  }) as unknown as TodayMatch;
const day = (matches: TodayMatch[], chosen = false): Today =>
  ({
    day: "2026-12-31",
    suggested: [],
    suggested_team: null,
    matches: { status: "ok", data: matches },
    no_pick: { status: "ok", data: null },
    following: { suggested: !chosen, personalization: true, leagues: [], teams: [], next: [] },
  }) as unknown as Today;
const stake = (id: number) =>
  ({ fixture_id: id, reason: { code: "final", params: {} } }) as unknown as HomeAtStake;
const choose = (matches: TodayMatch[], stakes: HomeAtStake[] = [], chosen = false) =>
  dayMatch(stakes, day(matches, chosen), TZ, NOW);
const theirs = (kind: "team" | "league") => ({ followed: { kind, names: ["Local 9"] } });

describe("which one", () => {
  test("what is played for something, as the server orders it; then the leagues most followed; then the one that starts first", () => {
    const board = [match(1, 1), match(2, 2, { suggested: true }), match(3, 3), match(4, 4)];
    expect(choose(board, [stake(4), stake(3)])?.match.fixture_id).toBe(4);
    expect(choose(board)?.match.fixture_id).toBe(2);
    expect(choose([match(1, 1), match(3, 3)])?.match.fixture_id).toBe(1);
  });

  test("the reader's team before all of them, and it says why; a league of theirs, or a suggested one, is not a team", () => {
    const board = [match(1, 1), match(9, 5, theirs("team"))];
    const own = choose(board, [stake(1)], true);
    expect(own?.match.fixture_id).toBe(9);
    expect(own?.why).toEqual({ kind: "team", names: ["Local 9"] });
    expect(choose([match(1, 1), match(9, 5, theirs("league"))], [stake(1)], true)?.why).toBeNull();
    expect(choose(board, [stake(1)], false)?.match.fixture_id).toBe(1);
  });

  test("today's before tomorrow's, however much tomorrow's is played for; and it says which day it is", () => {
    const board = [match(1, 6), match(2, 30)];
    expect(choose(board, [stake(2)])).toMatchObject({ when: "today", match: { fixture_id: 1 } });
    expect(choose([match(2, 30)], [stake(2)])).toMatchObject({ when: "tomorrow" });
    // beyond tomorrow it is not the day's
    expect(choose([match(2, 60)], [stake(2)])).toBeNull();
  });

  test("only one still to start, and only with its three outcomes, said for good", () => {
    expect(choose([match(1, -1)])).toBeNull();
    expect(choose([match(1, 2, { status_group: "postponed", status: "PST" })])).toBeNull();
    expect(choose([match(1, 2, { forecast: null })])).toBeNull();
    // an API from before says only the likeliest one
    const old = { outcome: "home", probability: "0.638", calibrated: true };
    expect(choose([match(1, 2, { forecast: old })])).toBeNull();
    const draft = { ...three("0.638", "0.203", "0.159"), calibrated: false };
    expect(choose([match(1, 2, { forecast: draft })])).toBeNull();
    expect(dayMatch([], null, TZ, NOW)).toBeNull();
  });

  test("the three outcomes and the likeliest, as every other page draws them", () => {
    expect(threeOf(three("0.187", "0.237", "0.577") as never)).toMatchObject({
      top: "away",
      topPercent: 58,
      preliminary: false,
    });
    expect(choose([match(1, 2)], [stake(1)])?.stakes).toBeTruthy();
    expect(choose([match(1, 2)])?.stakes).toBeNull();
  });
});

describe("it is not said again under it", () => {
  test("«Tus partidos» leaves it out, today and in what comes next", () => {
    const board = day([match(1, 1, theirs("team")), match(2, 3, theirs("team"))], true);
    expect(myMatches(board, TZ, NOW).today.map((m) => m.fixture_id)).toEqual([1, 2]);
    expect(myMatches(board, TZ, NOW, 1).today.map((m) => m.fixture_id)).toEqual([2]);
    const next = [match(1, 1), match(7, 80)].map((m) => ({ ...m, ...theirs("team") }));
    const alone = {
      ...day([match(1, 1, theirs("team"))], true),
      following: { suggested: false, personalization: true, leagues: [], teams: [], next },
    } as unknown as Today;
    // it was the only one of today: the next one of each favourite, and not that one again
    expect(myMatches(alone, TZ, NOW, 1)).toMatchObject({ today: [], next: [{ fixture_id: 7 }] });
  });
});
