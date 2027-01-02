/**
 * «Próximos partidos» (UX-506): what is worth a look in the next 36 hours, once, in one list - the matches with something at stake, as GET
 * /home chooses them (by competition priority), and the next ones of the leagues most followed in Colombia, as GET /today marks
 * them. It is what «Qué se juega» and «Partidos de hoy» said apart, most matches in both. A match «Tus partidos» already shows
 * stays out. Each row carries PrediGol's forecast as /today gives it and one sentence of what the match is played for, when that is
 * known: nothing is computed here. Pure: the clock and the zone are arguments.
 */
import type { HomeAtStake } from "@/lib/api/v1/types_product";
import type { Today, TodayMatch } from "@/lib/api/v1/types_today";
import type { ReadingFact } from "@/lib/api/v1/types_reading";
import { factText } from "@/product/reading/text";
import { dayKey } from "@/lib/time";
import { reasonText } from "./homeReason";
import { phaseOf } from "./today";

/** The list, whole; what a phone keeps of it before «Ver N más»; and the least it is filled to with the rest of the board. */
export const UPCOMING_MAX = 8;
export const UPCOMING_PHONE = 5;
export const UPCOMING_MIN = 4;

export interface UpcomingMatch {
  match: TodayMatch;
  /** What it is played for, in a sentence; null when nothing says it. */
  stakes: string | null;
  /** GET /today has the match: only then «no forecast» is a fact and not something that has not been read. */
  known: boolean;
}

/** The facts of a reading that say what a match is played for (fbi.api.services.reading). */
const STAKES: ReadonlySet<string> = new Set([
  "stakes_pressure",
  "first_leg",
  "tie_outlook",
  "stakes_gap_up",
  "stakes_gap_down",
  "stakes_zone",
]);

export function stakesOf(fact: ReadingFact | null): string | null {
  return fact !== null && STAKES.has(fact.code) ? factText(fact) : null;
}

/** A match of «Qué se juega» the board does not have (it could not be read): the same row, without a forecast. */
function bare(x: HomeAtStake): TodayMatch {
  return {
    fixture_id: x.fixture_id,
    kickoff_at: x.kickoff_at,
    status_group: "scheduled",
    status: "NS",
    elapsed: null,
    extra: null,
    goals_home: null,
    goals_away: null,
    competition: x.competition,
    home: x.home,
    away: x.away,
    suggested: false,
    forecast: null,
    headline: null,
    has_reading: false,
    context: [],
  };
}

export function upcoming(
  atStake: readonly HomeAtStake[],
  today: Today | null | undefined,
  hide: ReadonlySet<number>,
  now: number,
): UpcomingMatch[] {
  const board = new Map((today?.matches.data ?? []).map((m) => [m.fixture_id, m]));
  const out = new Map<number, UpcomingMatch>();
  const add = (match: TodayMatch, stakes: string | null) => {
    const ahead = Date.parse(match.kickoff_at) > now && phaseOf(match, now) === "scheduled";
    if (ahead && !hide.has(match.fixture_id) && !out.has(match.fixture_id)) {
      out.set(match.fixture_id, { match, stakes, known: board.has(match.fixture_id) });
    }
  };
  for (const x of atStake) add(board.get(x.fixture_id) ?? bare(x), reasonText(x.reason));
  // the board comes in kick-off order and, at one hour, by the competition's tier
  for (const m of board.values()) {
    if (out.size >= UPCOMING_MAX) break;
    if (m.suggested) add(m, stakesOf(m.headline));
  }
  for (const m of board.values()) {
    if (out.size >= UPCOMING_MIN) break;
    if (m.forecast) add(m, stakesOf(m.headline));
  }
  return [...out.values()].sort(
    (a, b) =>
      a.match.kickoff_at.localeCompare(b.match.kickoff_at) ||
      a.match.fixture_id - b.match.fixture_id,
  );
}

export interface UpcomingDay {
  key: string;
  /** Any kick-off of the day: its name is written from it. */
  at: string;
  /** Where its first row sits in the whole list. */
  from: number;
  rows: UpcomingMatch[];
}

/** The list by the reader's own days, so that the day is said once and each row only says its hour. */
export function byDay(rows: readonly UpcomingMatch[], tz: string): UpcomingDay[] {
  const out: UpcomingDay[] = [];
  rows.forEach((r, i) => {
    const key = dayKey(r.match.kickoff_at, tz);
    const last = out.at(-1);
    if (last && last.key === key) last.rows.push(r);
    else out.push({ key, at: r.match.kickoff_at, from: i, rows: [r] });
  });
  return out;
}
