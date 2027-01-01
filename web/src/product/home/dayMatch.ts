/**
 * The match Inicio opens with on a day without picks (UX-618): the next one worth a look that has PrediGol's forecast. The reader's own team
 * first; then what is played for something, as GET /home chooses it (by competition priority); then the leagues most followed in Colombia;
 * then any other. Today's before tomorrow's. It is there with its three outcomes or it is not there: nothing is computed here, and an API older
 * than UX-618, which only says the likeliest one, gives none. Pure: the clock and the zone are arguments.
 */
import type { HomeAtStake } from "@/lib/api/v1/types_product";
import type { FollowReason, Today, TodayForecast, TodayMatch } from "@/lib/api/v1/types_today";
import { relativeDay } from "@/lib/time";
import { sharesOf, type RowForecast } from "@/product/matches/rowForecast";
import { reasonText } from "./homeReason";
import { phaseOf } from "./today";
import { stakesOf } from "./upcoming";

export interface DayMatch {
  match: TodayMatch;
  forecast: RowForecast;
  /** What it is played for, in a sentence; null when nothing says it. */
  stakes: string | null;
  when: "today" | "tomorrow";
  /** The team they follow that plays it; null when it was not chosen for that. */
  why: FollowReason | null;
}

/** The three outcomes as every other page draws them; null when they are not all there, or are only the model's own number. */
export function threeOf(f: TodayForecast | null): RowForecast | null {
  if (!f?.calibrated || !f.home || !f.draw || !f.away) return null;
  return sharesOf({
    forecast: { home: f.home, draw: f.draw, away: f.away, calibration: "CALIBRATED" } as never,
  });
}

const LAST = Number.MAX_SAFE_INTEGER;

export function dayMatch(
  atStake: readonly HomeAtStake[],
  today: Today | null | undefined,
  tz: string,
  now: number,
): DayMatch | null {
  if (!today) return null;
  const stakes = new Map(atStake.map((x, order) => [x.fixture_id, { order, reason: x.reason }]));
  const chosen = today.following?.suggested === false;
  const theirs = (m: TodayMatch) => (chosen && m.followed?.kind === "team" ? m.followed : null);
  const rank = (m: TodayMatch): number => {
    if (theirs(m)) return -1;
    return stakes.get(m.fixture_id)?.order ?? (m.suggested ? LAST - 1 : LAST);
  };
  const ahead = today.matches.data.filter(
    (m) => Date.parse(m.kickoff_at) > now && phaseOf(m, now) === "scheduled",
  );
  for (const when of ["today", "tomorrow"] as const) {
    // the board comes in kick-off order: of two that are worth the same, the one that starts first
    const next = ahead
      .filter((m) => relativeDay(m.kickoff_at, tz, now) === when && threeOf(m.forecast) !== null)
      .sort((a, b) => rank(a) - rank(b))[0];
    const forecast = threeOf(next?.forecast ?? null);
    if (next && forecast) {
      const reason = stakes.get(next.fixture_id)?.reason;
      return {
        match: next,
        forecast,
        stakes: (reason && reasonText(reason)) ?? stakesOf(next.headline),
        when,
        why: theirs(next),
      };
    }
  }
  return null;
}
