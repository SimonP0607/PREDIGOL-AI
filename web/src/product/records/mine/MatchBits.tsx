/**
 * The match of something the reader keeps (Mis picks, UX-512), in two pieces: the two sides with the score once there is one, and - in a
 * column of its own at the right - when it starts, its minute or how it stands. Apart, a row says each thing in its place: together in one
 * line, half the rows of a parlay broke in two and the other half did not.
 */
import type { ReactNode } from "react";
import { Ban, Check, ChevronRight, Undo2, X, type LucideIcon } from "lucide-react";
import { TeamLogo } from "@/components/football/Logos";
import type { MatchRef, ResultStatus } from "@/lib/api/v1/types_records";
import { t } from "@/lib/i18n";
import { formatDate, formatTime, relativeDay } from "@/lib/time";
import { cn } from "@/lib/utils";
import { liveLabel } from "@/product/matches/status";
import { phaseNow } from "./standing";

/** The match of a selection, as the line that leads to it: the arrow says that it opens (UX-490). */
export function MatchLine({ children }: { children: ReactNode }) {
  return (
    <span className="block break-words text-caption text-muted-foreground transition-colors group-hover/match:text-foreground">
      {children}
      {/* a word joiner holds the arrow to the last word: on a phone it never goes to a line of its own */}
      <span className="whitespace-nowrap">
        {"\u2060"}
        <ChevronRight aria-hidden className="ml-1 inline h-3.5 w-3.5 align-[-0.1875rem]" />
      </span>
    </span>
  );
}

const MARK: Partial<Record<ResultStatus, { icon: LucideIcon; tone: string }>> = {
  WIN: { icon: Check, tone: "bg-positive text-primary-foreground" },
  HALF_WIN: { icon: Check, tone: "text-positive ring-[1.5px] ring-inset ring-positive/60" },
  LOSS: { icon: X, tone: "bg-negative/[0.16] text-negative" },
  HALF_LOSS: { icon: X, tone: "text-negative ring-[1.5px] ring-inset ring-negative/50" },
  PUSH: { icon: Undo2, tone: "bg-info/15 text-info" },
  VOID: { icon: Ban, tone: "bg-foreground/[0.05] text-muted-foreground" },
};

/** How a selection ended, as a drawing with its word for who cannot see it; while it is open, its number. */
export function ResultMark({
  status,
  n,
  testId,
}: {
  status: ResultStatus;
  /** The number of a leg still to be decided. */
  n?: number | undefined;
  testId: string;
}) {
  const mark = MARK[status];
  const Icon = mark?.icon;
  return (
    <span
      className={cn(
        "numeric mt-px flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-micro font-semibold",
        mark?.tone ?? "border border-border-strong text-muted-foreground",
      )}
      data-testid={testId}
      data-status={status}
    >
      {Icon ? (
        <>
          <Icon aria-hidden className="h-3.5 w-3.5" />
          <span className="sr-only">{t(`records.status.${status}`)}</span>
        </>
      ) : (
        n
      )}
    </span>
  );
}

/** A match that did not go as planned: said with its word, whatever became of the pick. */
const ODD = new Set(["postponed", "cancelled", "abandoned", "not_played", "suspended"]);

/** A side with its crest before the first word of its name: the two never part at the end of a line. */
function Side({ team }: { team: MatchRef["home"] }) {
  const [first = "", ...rest] = team.name.split(" ");
  return (
    <>
      <span className="whitespace-nowrap">
        <TeamLogo
          src={team.logo_url}
          name={team.name}
          size={15}
          className="mr-1 inline-flex align-[-0.1875rem]"
        />
        {first}
      </span>
      {rest.length > 0 ? ` ${rest.join(" ")}` : ""}
    </>
  );
}

/** The two sides, with the score once there is one; why it was not played, when the pick is already decided without it. */
export function MatchSides({ match: m, status }: { match: MatchRef; status: ResultStatus }) {
  const phase = phaseNow(m);
  const live = phase === "live" && status === "PENDING";
  const [home, away] = live ? [m.live_home, m.live_away] : [m.score_home, m.score_away];
  const known = home !== null && home !== undefined && away !== null && away !== undefined;
  return (
    <>
      <Side team={m.home} />{" "}
      {known ? (
        <b className="numeric whitespace-nowrap text-foreground">
          {home}–{away}
        </b>
      ) : (
        "–"
      )}{" "}
      <Side team={m.away} />
      {status !== "PENDING" && ODD.has(phase) ? (
        <span className="whitespace-nowrap text-warning">
          {"\u00a0· "}
          {t(`records.matchState.${phase}`)}
        </span>
      ) : null}
    </>
  );
}

/** While it is still to be decided: the hour - with its day over it unless it is today -, the minute, or how it stands. */
export function MatchWhen({ match: m, className }: { match: MatchRef; className?: string }) {
  const phase = phaseNow(m);
  const planned = phase === "scheduled" || phase === "unknown";
  const rel = relativeDay(m.kickoff_at);
  return (
    <span
      className={cn(
        "numeric block text-caption",
        phase === "live"
          ? "font-semibold text-primary"
          : ODD.has(phase)
            ? "text-warning"
            : "text-muted-foreground",
        className,
      )}
      data-testid="record-match-now"
      data-phase={phase}
    >
      {planned ? (
        <>
          {rel === "today" ? null : (
            <span className="block whitespace-nowrap">
              {rel ? t(`common.day.${rel}`) : formatDate(m.kickoff_at)}{" "}
            </span>
          )}
          <span className="whitespace-nowrap">{formatTime(m.kickoff_at)}</span>
        </>
      ) : phase === "live" ? (
        (liveLabel(m.status_short, m.live_minute, m.live_extra) ?? t("records.matchState.live"))
      ) : (
        t(phase === "finished" ? "records.mine.open.waiting" : `records.matchState.${phase}`)
      )}
    </span>
  );
}
