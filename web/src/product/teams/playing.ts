/**
 * The match a club is playing right now (UX-608). What is read is that match's own detail, and only while there may be one: a club that is not
 * playing asks for nothing.
 */
import { useQuery } from "@tanstack/react-query";
import { live } from "@/lib/api/v1/queries";
import type { MatchSummary, TeamDetail } from "@/lib/api/v1/types";
import {
  askAgainFor,
  lastSeen,
  matchPhase,
  phaseSeen,
  shownScore,
  type Goals,
  type LiveSnapshot,
} from "@/product/match/model";

/** The longest a match lasts, with its extra time and its penalties: the server's own (`match_state.LIVE_STALE_AFTER`). */
const LASTS = 3.5 * 3_600_000;

/** A club's match that may be under way: it has kicked off, there was time for no more than one, and nothing says that it is over. */
export function mayBePlaying(
  matches: readonly MatchSummary[],
  now = Date.now(),
): MatchSummary | null {
  return (
    matches.find((m) => {
      const since = now - Date.parse(m.kickoff_at);
      const phase = matchPhase(m);
      return (
        since >= 0 &&
        since < LASTS &&
        (phase === "live" || phase === "scheduled" || phase === "awaiting")
      );
    }) ?? null
  );
}

export interface Playing {
  match: MatchSummary;
  seen: Pick<LiveSnapshot, "status" | "elapsed" | "extra">;
  score: Goals | null;
}

/**
 * The match the club is playing. When its record already says so it is told at once, and its minute comes with its detail; when only the odds
 * follow it, once it has been seen in play. Null when there is none, or nothing is known of it.
 */
export function usePlayingNow(
  detail: Pick<TeamDetail, "recent" | "upcoming"> | null | undefined,
  enabled: boolean,
): Playing | null {
  // a page opened before kick-off still has it among the ones to come
  const match = mayBePlaying([...(detail?.recent ?? []), ...(detail?.upcoming ?? [])]);
  const center = useQuery({
    ...live.center(String(match?.id ?? "")),
    enabled: enabled && match !== null,
    refetchInterval: askAgainFor("live", 0),
  });
  if (match === null) return null;
  const seen = lastSeen(center.data?.data);
  const phase = phaseSeen(match, seen);
  if (phase !== "live") return null;
  return {
    match,
    seen: seen ?? { status: match.status_short, elapsed: null, extra: null },
    score: shownScore(match, seen, phase),
  };
}
