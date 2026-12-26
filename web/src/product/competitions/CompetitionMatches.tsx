/**
 * «Partidos» of a competition (UX-511): the matches of today - played, in play and to come - and the next ones, by day with their round
 * said once, and then the latest results. Each match is the row of Partidos, with what it says there. Until then they were two lists of
 * twenty with «Jornada 17» in every line, and a match in play was in neither.
 */
import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ChevronRight } from "lucide-react";
import { live } from "@/lib/api/v1/queries";
import type { MatchSummary } from "@/lib/api/v1/types";
import type { LiveMatch } from "@/lib/api/v1/types_center";
import { dayBounds, formatDate, relativeDay, todayKey } from "@/lib/time";
import { t as translate } from "@/lib/i18n";
import { MatchRow } from "@/product/matches/MatchRow";
import { toItems, wantsLiveBoard } from "@/product/matches/model";
import { SECTION_TITLE } from "@/product/shared/pageTitle";
import { matchRound } from "@/product/shared/rounds";
import { Card, ErrorState, SkeletonCards } from "@/product/shared/States";
import { byDay, wholeDays, type MatchDay } from "./matchDays";
import { t } from "./text";

/** How many matches open a list: whole days until there are as many. */
const FIRST = 8;
const ASKED = 40;
const NO_LIVE: readonly LiveMatch[] = [];

/** «Hoy · Jornada 18», «sáb 27 dic»: the round only when every match of the day is of it. */
function dayLabel(d: MatchDay, competition: string): string {
  const rel = relativeDay(d.at);
  const rounds = new Set(d.matches.map((m) => matchRound(m, competition)));
  const [round] = rounds;
  return [
    rel ? translate(`common.day.${rel}`) : formatDate(d.at),
    rounds.size === 1 && round ? round : null,
  ]
    .filter(Boolean)
    .join(" · ");
}

export function MatchDays({
  title,
  rows,
  name,
  none,
  more,
  board = NO_LIVE,
  testId,
}: {
  title: string;
  rows: readonly MatchSummary[];
  /** The competition's name, which its rounds are read with. */
  name: string;
  none: string;
  more: string;
  board?: readonly LiveMatch[];
  testId: string;
}) {
  const [all, setAll] = useState(false);
  const days = useMemo(() => byDay(rows), [rows]);
  const shown = all ? days : wholeDays(days, FIRST);
  return (
    <section className="min-w-0 space-y-3" data-testid={testId}>
      <h2 className={SECTION_TITLE}>{title}</h2>
      {rows.length === 0 ? (
        <Card className="p-4 text-sm text-muted-foreground">{none}</Card>
      ) : (
        shown.map((d) => (
          <div key={d.key} className="space-y-1.5">
            <h3 className="px-1 text-label text-muted-foreground">{dayLabel(d, name)}</h3>
            <div className="card-surface divide-y divide-border overflow-hidden rounded-card">
              {toItems(d.matches, board).map((item) => (
                <MatchRow key={item.match.id} item={item} />
              ))}
            </div>
          </div>
        ))
      )}
      {shown.length < days.length ? (
        <button
          type="button"
          onClick={() => setAll(true)}
          className="inline-flex min-h-11 items-center gap-1 text-sm font-semibold text-primary hover:underline focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
        >
          {more}
          <ChevronRight aria-hidden className="h-4 w-4" />
        </button>
      ) : null}
    </section>
  );
}

export function CompetitionMatches({ id, name }: { id: number; name: string }) {
  // the reader's day: what was played earlier today stays with today's matches
  const from = dayBounds(todayKey()).from;
  const coming = useQuery(
    live.matches({ competition_id: id, kickoff_after: from, order: "asc", limit: ASKED }),
  );
  const past = useQuery(
    live.matches({
      competition_id: id,
      kickoff_before: from,
      status: "finished",
      order: "desc",
      limit: ASKED,
    }),
  );
  const next = coming.data?.data ?? [];
  const inPlay = wantsLiveBoard(next, Date.now());
  const board = useQuery({ ...live.liveBoard, enabled: inPlay });
  const list = (
    q: typeof coming,
    rows: readonly MatchSummary[],
    words: { title: string; none: string; more: string; testId: string },
  ) =>
    q.isPending ? (
      <SkeletonCards count={2} />
    ) : q.isError ? (
      <Card>
        <ErrorState error={q.error} onRetry={() => void q.refetch()} />
      </Card>
    ) : (
      <MatchDays
        {...words}
        rows={rows}
        name={name}
        board={inPlay ? (board.data?.data.matches ?? NO_LIVE) : NO_LIVE}
      />
    );
  return (
    <div className="max-lg:settles grid grid-cols-1 gap-6 lg:grid-cols-2 lg:items-start">
      {list(coming, next, {
        title: t("competitions.calendar.upcoming"),
        none: t("competitions.calendar.upcomingNone"),
        more: t("competitions.calendar.more"),
        testId: "competition-upcoming",
      })}
      {list(past, past.data?.data ?? [], {
        title: t("competitions.calendar.results"),
        none: t("competitions.calendar.resultsNone"),
        more: t("competitions.calendar.moreResults"),
        testId: "competition-results",
      })}
    </div>
  );
}
