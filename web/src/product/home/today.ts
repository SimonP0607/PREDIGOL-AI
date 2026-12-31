/**
 * Which of the board's matches are the reader's own on Inicio, and in what order (plan UX, A9 and A13; UX-506), from GET /today - one
 * board for every reader, cut here in the reader's own day and time zone. The reader's own matches are the ones the API marks as
 * theirs (``followed``: a team or a league they follow - or, while they chose none, the ones suggested for Colombia).
 *
 *   Tus partidos de hoy      today's matches of the reader's leagues and teams: in play first, then the ones to come, then the ones
 *                            that ended with their score
 *   Tus próximos partidos    once none of them is left to play today: the next match of each favourite
 *
 * What is worth a look beyond their own is ./upcoming. Pure: the clock and the zone are arguments, so a test fixes them.
 */
import type { MatchPhase } from "@/lib/api/v1/types";
import type { FollowReason, NextFixture, Today, TodayMatch } from "@/lib/api/v1/types_today";
import { dayKey, todayKey } from "@/lib/time";
import { matchPhaseOf } from "@/product/matches/status";

/** How many of the reader's matches of the day the block lists, and how many of them a phone keeps before «Ver N más». */
export const TODAY_ROWS = 8;
export const TODAY_PHONE = 5;
/** When the reader's leagues do not play today: the next match of each favourite, at most this many; after today's, fewer. */
export const NEXT_FAVOURITES = 6;
export const NEXT_AFTER = 3;

/** The stored group, as a provider's code, for a match whose code is missing (the same rule then applies to both). */
const GROUP_CODE: Readonly<Record<string, string>> = {
  scheduled: "NS",
  live: "LIVE",
  finished: "FT",
  postponed: "PST",
  cancelled: "CANC",
};

/** The phase every screen shows (fbi.core.match_state, mirrored in matchPhaseOf): a stale copy is «awaiting». */
export function phaseOf(m: TodayMatch, now: number): MatchPhase {
  return matchPhaseOf(m.status ?? GROUP_CODE[m.status_group] ?? null, m.kickoff_at, now);
}

/** In play (a break or a suspension included). */
export function inPlay(m: TodayMatch, now: number): boolean {
  const phase = phaseOf(m, now);
  return phase === "live" || phase === "suspended";
}

/** Over, with its final score. */
export function played(m: TodayMatch, now: number): boolean {
  return phaseOf(m, now) === "finished" && m.goals_home !== null && m.goals_away !== null;
}

function isToday(m: TodayMatch, tz: string, now: number): boolean {
  return dayKey(m.kickoff_at, tz) === todayKey(tz, now);
}

function byKickoff(a: TodayMatch, b: TodayMatch): number {
  return a.kickoff_at.localeCompare(b.kickoff_at) || a.fixture_id - b.fixture_id;
}

/** In play first, then the ones to come, then one postponed or waiting for its result, then the ones that ended - the last one first. */
function byState(now: number) {
  const rank = (m: TodayMatch) => {
    if (inPlay(m, now)) return 0;
    if (played(m, now)) return 3;
    return phaseOf(m, now) === "scheduled" ? 1 : 2;
  };
  return (a: TodayMatch, b: TodayMatch) => {
    const [x, y] = [rank(a), rank(b)];
    return x - y || (x === 3 ? byKickoff(b, a) : byKickoff(a, b));
  };
}

/**
 * Why a match is the reader's, as the API says it (``followed``); an API from before A13 marks only the suggested ones
 * (``suggested``) - they count as theirs then, by their league.
 */
export function followedOf(m: TodayMatch): FollowReason | null {
  if (m.followed !== undefined) return m.followed;
  return m.suggested ? { kind: "league", names: [m.competition.name] } : null;
}

/** One of the reader's own matches, as opposed to the rest of the board. */
export function isMine(m: TodayMatch): boolean {
  return followedOf(m) !== null;
}

/** Whether the reader's own part is the suggested one (labelled «sugeridas»): no choice yet, or personalisation off. */
export function suggestedView(today: Today): boolean {
  return today.following ? today.following.suggested : true;
}

/** Today's matches of the reader's own, a match in play since last night included. */
export function mineToday(matches: readonly TodayMatch[], tz: string, now: number): TodayMatch[] {
  return matches
    .filter((m) => isMine(m) && (isToday(m, tz, now) || inPlay(m, now)))
    .sort(byState(now));
}

/**
 * The next match of each favourite (the API looks 120 days ahead), the ones still to come, in kick-off order - one row per match even when
 * two favourites share it.
 */
export function nextOfFavourites(today: Today, now: number): NextFixture[] {
  const seen = new Set<number>();
  return (today.following?.next ?? [])
    .filter((n) => Date.parse(n.kickoff_at) > now)
    .sort((a, b) => a.kickoff_at.localeCompare(b.kickoff_at) || a.fixture_id - b.fixture_id)
    .filter((n) => (seen.has(n.fixture_id) ? false : (seen.add(n.fixture_id), true)))
    .slice(0, NEXT_FAVOURITES);
}

export interface MyMatches {
  /** Today's, as `mineToday` orders them, up to `TODAY_ROWS`. */
  today: TodayMatch[];
  /** How many more of theirs play today. */
  more: number;
  /** Once nothing of theirs is left to play today: the next match of each favourite. */
  next: NextFixture[];
}

/**
 * «Tus partidos» (UX-506): today's and, when none of them is left to play, what comes next. The match Inicio opens with (`said`, UX-618) is
 * not said again.
 */
export function myMatches(
  today: Today,
  tz: string,
  now: number,
  said: number | null = null,
): MyMatches {
  const rows = mineToday(today.matches.data, tz, now).filter((m) => m.fixture_id !== said);
  const left = rows.some((m) => !played(m, now));
  return {
    today: rows.slice(0, TODAY_ROWS),
    more: Math.max(0, rows.length - TODAY_ROWS),
    next: left
      ? []
      : nextOfFavourites(today, now)
          .filter((n) => n.fixture_id !== said)
          .slice(0, rows.length > 0 ? NEXT_AFTER : undefined),
  };
}

/** The matches «Tus partidos» shows: no other block of the page says them again (UX-506). */
export function idsOf(mine: MyMatches): ReadonlySet<number> {
  return new Set([...mine.today, ...mine.next].map((m) => m.fixture_id));
}

/** Minutes to a kick-off inside the hour («en 25 min»); null further away, or once it should have begun. */
export function minutesTo(at: string, now: number): number | null {
  const left = Math.ceil((Date.parse(at) - now) / 60_000);
  return left > 0 && left <= 60 ? left : null;
}
