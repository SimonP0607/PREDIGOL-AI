/**
 * What the streaks are drawn with (UX-522): the last ten matches as ten marks, and the matches of one run, one by one, with the last one in
 * which it did not happen. The marks are for the eye; what they say is written for who does not see them.
 */
import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Check, Minus, X } from "lucide-react";
import { TeamName } from "@/components/football/Logos";
import { live } from "@/lib/api/v1/queries";
import type { StreakKey, StreakMatch } from "@/lib/api/v1/types_streaks";
import { formatDay } from "@/lib/time";
import { cn } from "@/lib/utils";
import { ErrorState, SkeletonBlock } from "@/product/shared/States";
import { Loading } from "@/components/system/Loading";
import { lastOf } from "./model";
import { t } from "./text";

export function Marks({ marks, className }: { marks: string; className?: string }) {
  const said = lastOf(marks);
  return (
    <span className={cn("flex items-center gap-1", className)} data-testid="streak-marks">
      <span className="sr-only">{t("streaks.last", said)}</span>
      {[...marks].map((mark, i) => (
        <span
          key={i}
          aria-hidden
          className={cn(
            "h-1.5 max-w-5 flex-1 rounded-full",
            mark === "1"
              ? "bg-primary"
              : mark === "0"
                ? "bg-foreground/15"
                : "border border-dashed border-foreground/25",
          )}
        />
      ))}
    </span>
  );
}

/** The figure a run of this kind is read by: the corners, the half-time score, or the score. */
function figure(m: StreakMatch, key: StreakKey): string {
  if (key === "corners_over_95" || key === "corners_under_95") {
    return m.corners === null ? "–" : t("streaks.corners", { count: m.corners });
  }
  if (key === "scores_first_half" || key === "goal_first_half") {
    return m.scored_first === null || m.conceded_first === null
      ? "–"
      : `${m.scored_first}-${m.conceded_first}`;
  }
  return `${m.scored}-${m.conceded}`;
}

export function StreakMatches({ teamId, streak }: { teamId: number; streak: StreakKey }) {
  const detail = useQuery(live.teamStreak(teamId, streak));
  const data = detail.data?.data;
  if (detail.isPending) {
    return (
      <Loading className="space-y-2.5 py-1">
        {[0, 1, 2, 3].map((i) => (
          <SkeletonBlock key={i} className="h-5" />
        ))}
      </Loading>
    );
  }
  if (!data)
    return (
      <ErrorState
        error={detail.error}
        onRetry={() => void detail.refetch()}
        className="px-0 py-4"
      />
    );
  return <StreakMatchList matches={data.matches} streak={streak} openEnded={data.open_ended} />;
}

/** The list itself, from what it is given: a test draws it without asking. */
export function StreakMatchList({
  matches,
  streak,
  openEnded,
}: {
  matches: readonly StreakMatch[];
  streak: StreakKey;
  openEnded: boolean;
}) {
  const half = streak === "scores_first_half" || streak === "goal_first_half";
  return (
    <div className="space-y-1.5">
      {half ? <p className="text-caption text-muted-foreground">{t("streaks.halfScore")}</p> : null}
      <ul data-testid="streak-matches">
        {matches.map((m) => (
          <li
            key={m.fixture_id}
            className={cn(
              "border-border",
              m.happened ? null : "mt-1.5 border-t border-dashed pt-1.5 text-muted-foreground",
            )}
          >
            <Link
              to="/matches/$fixtureId"
              params={{ fixtureId: String(m.fixture_id) }}
              className="tap-y relative grid min-h-8 grid-cols-[3.25rem_minmax(0,1fr)_auto_1rem] items-center gap-2 rounded-sm text-sm hover:text-primary focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
            >
              <span className="text-caption text-muted-foreground">{formatDay(m.kickoff_at)}</span>
              <TeamName name={m.rival.name} logo={m.rival.logo_url} size={18} wrap />
              <span className="numeric font-semibold">{figure(m, streak)}</span>
              {m.happened === true ? (
                <Check aria-label={t("streaks.happened")} className="h-4 w-4 text-primary" />
              ) : m.happened === false ? (
                <X aria-label={t("streaks.notHappened")} className="h-4 w-4" />
              ) : (
                <Minus aria-label={t("streaks.unknown")} className="h-4 w-4" />
              )}
            </Link>
          </li>
        ))}
      </ul>
      {openEnded ? (
        <p className="text-caption text-muted-foreground">{t("streaks.openEnded")}</p>
      ) : null}
    </div>
  );
}
