/**
 * A team and what it has been repeating (UX-522): how many in a row and of what, its last ten matches, and the match it plays. A tap opens
 * its matches one by one, how often it happens in its league, what else it has been repeating, and the ways to the match and to the team.
 * At a desk the same row is a line of a table.
 */
import { useId, useState } from "react";
import { Link } from "@tanstack/react-router";
import { ChevronDown } from "lucide-react";
import { TeamLogo, TeamName } from "@/components/football/Logos";
import { buttonVariants } from "@/components/ui/button";
import type { StreakWindow } from "@/lib/api/v1/types_streaks";
import { formatKickoff, formatTime } from "@/lib/time";
import { cn } from "@/lib/utils";
import { inHundred, type Entry } from "./model";
import { alsoText, COLUMNS } from "./row";
import { Marks, StreakMatches } from "./StreakPieces";
import { t } from "./text";

export function StreakRow({
  entry,
  window,
  start = false,
}: {
  entry: Entry;
  window: StreakWindow;
  /** Open from the start (a test draws it). */
  start?: boolean;
}) {
  const [open, setOpen] = useState(start);
  const id = useId();
  const { row, league } = entry;
  const { team, main, next } = row;
  const when = window === "week" ? formatKickoff(next.kickoff_at) : formatTime(next.kickoff_at);
  return (
    <li
      className="border-b border-border last:border-0"
      data-testid="streak-row"
      data-team={team.id}
      data-key={main.key}
    >
      <button
        type="button"
        aria-expanded={open}
        aria-controls={id}
        onClick={() => setOpen((v) => !v)}
        className={cn(
          "block w-full px-4 py-3.5 text-left transition-colors hover:bg-elevated/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring",
          COLUMNS,
        )}
      >
        <span className="flex items-start justify-between gap-3 lg:items-center">
          <span className="min-w-0">
            <TeamName name={team.name} logo={team.logo_url} size={24} strong wrap />
            {league ? (
              <span className="mt-0.5 block break-words pl-8 text-caption text-muted-foreground">
                {league.name}
              </span>
            ) : null}
          </span>
          <span className="numeric font-display text-2xl font-bold leading-none text-primary lg:hidden">
            {main.count}
          </span>
        </span>
        <span className="mt-1.5 block text-sm lg:mt-0">
          <span className="numeric mr-1.5 hidden font-display text-2xl font-bold text-primary lg:inline">
            {main.count}
          </span>
          {t(`streaks.kind.${main.key}`)}
        </span>
        <Marks marks={main.last} className="mt-2 max-w-60 lg:mt-0" />
        <span className="numeric hidden text-sm lg:block">
          {main.league_rate === null ? "–" : t("streaks.rate", { n: inHundred(main.league_rate) })}
        </span>
        <span className="mt-2 flex items-center justify-between gap-3 text-caption text-muted-foreground lg:mt-0">
          <span className="flex min-w-0 flex-wrap items-center gap-x-1.5 gap-y-0.5">
            <span className="numeric font-semibold text-foreground-soft">{when}</span>
            <span className="flex min-w-0 items-center gap-1.5">
              <TeamLogo src={next.rival.logo_url} name={next.rival.name} size={16} />
              <span className="min-w-0 break-words">
                {t("streaks.against", { rival: next.rival.name })}
              </span>
            </span>
          </span>
          <ChevronDown
            aria-hidden
            className={cn(
              "h-4 w-4 shrink-0 text-subtle-foreground transition-transform lg:hidden",
              open && "rotate-180",
            )}
          />
        </span>
        <ChevronDown
          aria-hidden
          className={cn(
            "hidden h-4 w-4 text-subtle-foreground transition-transform lg:block",
            open && "rotate-180",
          )}
        />
      </button>
      {open ? (
        <div id={id} className="space-y-3 px-4 pb-4 lg:max-w-2xl" data-testid="streak-detail">
          <StreakMatches teamId={team.id} streak={main.key} />
          <div className="space-y-1 text-sm text-foreground-soft">
            {main.league_rate === null ? null : (
              <p>{t("streaks.rateLine", { n: inHundred(main.league_rate) })}</p>
            )}
            {row.more.length > 0 ? (
              <p>{t("streaks.also", { runs: alsoText(row.more.slice(0, 3)) })}</p>
            ) : null}
          </div>
          <div className="flex flex-wrap gap-2.5">
            <Link
              to="/matches/$fixtureId"
              params={{ fixtureId: String(next.fixture_id) }}
              className={buttonVariants({ variant: "primary", size: "sm" })}
            >
              {t("streaks.seeMatch")}
            </Link>
            <Link
              to="/teams/$teamId"
              params={{ teamId: String(team.id) }}
              className={buttonVariants({ variant: "secondary", size: "sm" })}
            >
              {t("streaks.seeTeam")}
            </Link>
          </div>
        </div>
      ) : null}
    </li>
  );
}
