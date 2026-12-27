/** The picks of matches that already started, by match (plan PICKS, F6; REVIEW point 14): today's others and those of a day gone by. */
import type { StartedPick } from "@/lib/api/v1/types_product";
import type { DailyItem, ResultCorrection, ResultStatus } from "@/lib/api/v1/types_records";
import { isLivePhase } from "@/product/matches/status";

/** What a line of a match needs of its pick. */
export type LinePick = Pick<
  StartedPick,
  | "pick_id"
  | "fixture_id"
  | "kickoff_at"
  | "competition"
  | "home"
  | "away"
  | "market_key"
  | "selection"
  | "line"
  | "taken_at"
  | "odds_taken"
  | "p_model"
  | "p_market"
  | "phase"
  | "status_short"
  | "live_minute"
  | "live_extra"
  | "live_home"
  | "live_away"
  | "score_home"
  | "score_away"
  | "profit_units"
  | "near_close_odds"
  | "why"
> & {
  result: ResultStatus | null;
  /** Settled again after the match was corrected; oldest first. */
  corrections?: ResultCorrection[] | undefined;
};

const RESULTS: Record<string, ResultStatus> = {
  win: "WIN",
  loss: "LOSS",
  push: "PUSH",
  void: "VOID",
  half_win: "HALF_WIN",
  half_loss: "HALF_LOSS",
};

export function lineOfStarted(p: StartedPick): LinePick {
  return { ...p, result: (p.result_status ? RESULTS[p.result_status] : undefined) ?? null };
}

/** A pick of the day as a line of its match: how a day gone by is read (UX-510). */
export function lineOfItem(i: DailyItem): LinePick {
  const m = i.match;
  return {
    pick_id: i.pick_id,
    fixture_id: m.fixture_id,
    kickoff_at: m.kickoff_at,
    competition: m.competition,
    home: m.home,
    away: m.away,
    market_key: i.market_key,
    selection: i.selection,
    line: i.line,
    taken_at: i.selected_at,
    odds_taken: i.odds,
    p_model: i.p_model,
    p_market: i.p_market,
    phase: m.phase ?? "unknown",
    status_short: m.status_short ?? null,
    live_minute: m.live_minute ?? null,
    live_extra: m.live_extra ?? null,
    live_home: m.live_home ?? null,
    live_away: m.live_away ?? null,
    score_home: m.score_home,
    score_away: m.score_away,
    profit_units: i.profit_units,
    near_close_odds: null,
    why: i.why ?? null,
    result: i.status === "PENDING" ? null : i.status,
    corrections: i.corrections,
  };
}

export type StartedState = "all" | "live" | "won" | "lost" | "other";

/**
 * In play, won, lost, or neither yet (void, push, a match over without its result). An unsettled pick reads
 * `pending` once its result row exists and null before (11 Oct 2026, real data: 389 picks in play were all
 * `pending` and fell under "Otros").
 */
export function startedState(
  p: Pick<StartedPick, "result_status" | "phase">,
): Exclude<StartedState, "all"> {
  const r = p.result_status;
  if (r === "win" || r === "half_win") return "won";
  if (r === "loss" || r === "half_loss") return "lost";
  if ((r === null || r === "pending") && isLivePhase(p.phase)) return "live";
  return "other";
}

/** One match with the picks taken on it, in the order the list gave them. */
export interface StartedMatchGroup {
  fixtureId: number;
  /** The first pick of the match: the match's own fields (teams, score, phase) are the same on all. */
  head: LinePick;
  picks: LinePick[];
}

/**
 * The picks grouped by match (plan PICKS, F6 / L2): a match with three picks reads as one match with
 * three picks, not as three cards that repeat the teams. The order of the matches is the order in which each
 * first appears, so the list keeps the server's order; inside a match, the picks keep theirs.
 */
export function groupByMatch(picks: readonly LinePick[]): StartedMatchGroup[] {
  const groups = new Map<number, StartedMatchGroup>();
  for (const p of picks) {
    const g = groups.get(p.fixture_id);
    if (g) g.picks.push(p);
    else groups.set(p.fixture_id, { fixtureId: p.fixture_id, head: p, picks: [p] });
  }
  return [...groups.values()];
}

/** The match's goals as the card shows them: the 90-minute score once it has one, else the live one while in play. */
export function startedScore(
  pick: Pick<StartedPick, "score_home" | "score_away" | "live_home" | "live_away" | "phase">,
): { home: number; away: number } | null {
  if (pick.score_home !== null && pick.score_away !== null)
    return { home: pick.score_home, away: pick.score_away };
  if (isLivePhase(pick.phase) && pick.live_home !== null && pick.live_away !== null)
    return { home: pick.live_home, away: pick.live_away };
  return null;
}
