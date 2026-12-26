/**
 * How a saved record stands (Mis picks, UX-512): which of the open ones comes first, how far a parlay has got and when its prices were
 * read. Pure: no React here.
 */
import type { MatchRef, ResultStatus, UserParlay } from "@/lib/api/v1/types_records";
import { isLivePhase, matchPhaseOf } from "@/product/matches/status";
import { legTally } from "../parlayHistory";

type Leg = { match: MatchRef; status: ResultStatus };

export function phaseNow(m: MatchRef, now: number = Date.now()) {
  return matchPhaseOf(m.status_short, m.kickoff_at, now, m.phase);
}

const playing = (l: Leg, now: number) =>
  l.status === "PENDING" && isLivePhase(phaseNow(l.match, now));

/**
 * When an open record asks for the reader's eye, to put the soonest first: now while one of its matches is being played; if not, at the
 * next kick-off of the ones still to be decided (one already played and not settled is in the past, so it goes before what is to come).
 */
export function nextAt(legs: readonly Leg[], now: number = Date.now()): number {
  if (legs.some((l) => playing(l, now))) return 0;
  const open = legs
    .filter((l) => l.status === "PENDING")
    .map((l) => Date.parse(l.match.kickoff_at));
  return open.length > 0 ? Math.min(...open) : 0;
}

/** The ones that ask for the eye first, first; equal ones as they came. */
export function byNext<T>(list: readonly T[], legs: (x: T) => readonly Leg[]): T[] {
  return list
    .map((x, i) => ({ x, i, at: nextAt(legs(x)) }))
    .sort((a, b) => a.at - b.at || a.i - b.i)
    .map((r) => r.x);
}

export type Going =
  | { state: "starts"; at: string }
  | { state: "playing" | "waiting"; won: number; total: number }
  | { state: "goesOn"; won: number; total: number; at: string };

/** Where an open parlay is: about to start, being played, between two of its matches, or waiting for a result. */
export function goingOf(p: Pick<UserParlay, "legs">, now: number = Date.now()): Going {
  const { won, total, open } = legTally(p);
  if (p.legs.some((l) => playing(l, now))) return { state: "playing", won, total };
  const ahead = p.legs
    .filter((l) => l.status === "PENDING" && Date.parse(l.match.kickoff_at) > now)
    .map((l) => l.match.kickoff_at)
    .sort();
  const at = ahead[0];
  if (at === undefined) return { state: "waiting", won, total };
  return open === total && ahead.length === open
    ? { state: "starts", at }
    : { state: "goesOn", won, total, at };
}

/** The first and the last moment the prices of a parlay were read; null when none says it. */
export function pricesRead(
  p: Pick<UserParlay, "legs">,
): { from: string; to: string; same: boolean } | null {
  const at = p.legs
    .map((l) => l.odds_captured_at)
    .filter((x): x is string => Boolean(x))
    .sort();
  const from = at[0];
  const to = at[at.length - 1];
  if (!from || !to) return null;
  // said to the minute: two readings of the same minute are one moment
  return { from, to, same: from.slice(0, 16) === to.slice(0, 16) };
}
