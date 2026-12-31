/**
 * «Tus partidos» (plan UX, A9 and A13; UX-506): the matches of the leagues and teams the reader follows, from GET /today - today's, in play
 * first, then the ones to come, then the ones that ended with their score; once none is left to play, the next match of each favourite.
 * Every row says why it is theirs, and the way to change the favourites sits beside the title. What the block shows is not said again
 * by «En vivo ahora» or «Próximos partidos».
 *
 * A failure shows with its reference and a retry - never as an empty list; a refresh that fails keeps the rows with a small notice.
 */
import { Link } from "@tanstack/react-router";
import type { UseQueryResult } from "@tanstack/react-query";
import { CalendarDays, ChevronRight, Star } from "lucide-react";
import type { ReactNode } from "react";
import { Loading } from "@/components/system/Loading";
import { CompetitionTag, Matchup } from "@/components/football/Logos";
import { t } from "@/lib/i18n";
import { formatDate, formatTime, getTimeZone, isFar, relativeDay } from "@/lib/time";
import { cn } from "@/lib/utils";
import type { Envelope } from "@/lib/api/v1/types";
import type { NextFixture, Today } from "@/lib/api/v1/types_today";
import { Card, ErrorState, SectionHeader, SkeletonBlock, StaleNote } from "@/product/shared/States";
import { useFold } from "./fold";
import { followedOf, TODAY_PHONE, type MyMatches } from "./today";
import { TodayRow } from "./TodayRow";
import { namesText } from "./why";

export type TodayQuery = UseQueryResult<Envelope<Today>>;

const NO_LINES: ReadonlyMap<number, string> = new Map();

/** Rows with hairlines between them (and between the two columns where the block has the room). */
export function Rows({
  children,
  count,
  testId,
  className,
}: {
  children: ReactNode;
  count: number;
  testId: string;
  className?: string;
}) {
  return (
    <Card className={cn("overflow-hidden", className)}>
      <ul className="grid grid-cols-1 gap-px bg-border/70 @2xl:grid-cols-2" data-testid={testId}>
        {children}
        {count % 2 === 1 ? <li aria-hidden className="hidden bg-card @2xl:block" /> : null}
      </ul>
    </Card>
  );
}

function nextDay(at: string, now: number): string {
  const rel = relativeDay(at, undefined, now);
  if (rel === "today") return formatTime(at);
  if (rel === "tomorrow") return `${t("common.day.tomorrow")} · ${formatTime(at)}`;
  return isFar(at, now) ? formatDate(at) : `${formatDate(at)} · ${formatTime(at)}`;
}

/** A favourite's next match (beyond today's board too): when, who, where, and whose next it is - a league's, its own name already says it (UX-618). */
export function NextRow({ n, now = Date.now() }: { n: NextFixture; now?: number }) {
  return (
    <Link
      to="/matches/$fixtureId"
      params={{ fixtureId: String(n.fixture_id) }}
      data-testid="today-next-row"
      data-fixture={n.fixture_id}
      className="flex h-full items-start gap-3 px-4 py-3 transition-colors hover:bg-elevated/50 focus-visible:bg-elevated/60 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-ring sm:px-5"
    >
      <CalendarDays aria-hidden className="mt-0.5 h-4 w-4 shrink-0 text-subtle-foreground" />
      <div className="min-w-0 flex-1 space-y-1.5">
        <Matchup
          home={{ name: n.home.name, logo: n.home.logo_url }}
          away={{ name: n.away.name, logo: n.away.logo_url }}
          score={null}
          size={18}
          strong={false}
          className="font-medium"
        />
        <div className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1 text-caption">
          <span className="numeric font-semibold text-foreground">
            {nextDay(n.kickoff_at, now)}
          </span>
          <CompetitionTag
            name={n.competition.name}
            logo={n.competition.logo_url}
            flag={n.competition.flag_url}
            country={n.competition.country}
            size={12}
            className="min-w-0"
          />
          {n.followed.kind === "team" ? (
            <span
              data-testid="today-next-of"
              className="flex min-w-0 max-w-full items-center gap-1 truncate rounded-full border border-primary/30 bg-primary/10 px-2 py-px font-medium text-primary"
            >
              <Star aria-hidden className="h-3 w-3 shrink-0" />
              {t("home.today.nextOf", { name: namesText(n.followed.names) })}
            </span>
          ) : null}
        </div>
      </div>
    </Link>
  );
}

function NextRows({
  next,
  now,
  className,
}: {
  next: NextFixture[];
  now: number;
  className?: string;
}) {
  return (
    <Rows count={next.length} testId="today-next" className={className ?? "mt-3"}>
      {next.map((n) => (
        <li key={n.fixture_id} className="bg-card">
          <NextRow n={n} now={now} />
        </li>
      ))}
    </Rows>
  );
}

export function TodayBlock({
  query,
  mine,
  now,
  lines = NO_LINES,
  action = null,
  suggestion = null,
}: {
  query: TodayQuery;
  /** What the block shows (./today, `myMatches`); null while the board is not known. */
  mine: MyMatches | null;
  now: number;
  /** What «En vivo ahora» would say of a match in play (GET /home), by match: it takes the place of its reading's line. */
  lines?: ReadonlyMap<number, string>;
  /** The way to change the favourites, beside the title. */
  action?: ReactNode;
  /** One league or team to add, with its reason (plan UX, B2: the page's SuggestionCard). */
  suggestion?: ReactNode;
}) {
  const rows = mine?.today ?? [];
  const next = mine?.next ?? [];
  const fold = useFold(rows.length, TODAY_PHONE);
  let body: ReactNode;
  if (query.isPending) {
    body = (
      <Loading className="mt-3 space-y-px">
        {[0, 1, 2, 3].map((i) => (
          <SkeletonBlock
            key={i}
            className="h-[4.5rem] rounded-none first:rounded-t-xl last:rounded-b-xl"
          />
        ))}
      </Loading>
    );
  } else if (!mine) {
    body = (
      <Card className="mt-3">
        <ErrorState error={query.error} onRetry={() => void query.refetch()} />
      </Card>
    );
  } else if (rows.length === 0 && next.length === 0) {
    body = (
      <p
        data-empty-state
        data-testid="today-empty"
        className="mt-3 flex items-start gap-2.5 rounded-xl border border-border bg-card px-4 py-3 text-sm text-muted-foreground"
      >
        <CalendarDays aria-hidden className="mt-0.5 h-4 w-4 shrink-0 text-subtle-foreground" />
        <span className="min-w-0">{t("home.today.none")}</span>
      </p>
    );
  } else {
    body = (
      <>
        {rows.length > 0 ? (
          <Rows count={rows.length} testId="today-list" className="mt-3">
            {rows.map((m, i) => (
              <li key={m.fixture_id} className={cn("bg-card", fold.row(i))}>
                <TodayRow m={m} now={now} why={followedOf(m)} line={lines.get(m.fixture_id)} />
              </li>
            ))}
          </Rows>
        ) : (
          <NextRows next={next} now={now} />
        )}
        {fold.more}
        {mine.more > 0 ? (
          <Link
            to="/matches"
            data-testid="today-all"
            className={cn(
              "tap-y relative mt-2 inline-flex min-h-9 items-center gap-1 text-sm font-medium text-primary hover:underline",
              // on a phone, only once the whole list is open: two ways to «the others» at once would read as the same ones
              fold.more && "max-sm:hidden",
            )}
          >
            {t("home.today.more", { count: mine.more })}
            <ChevronRight aria-hidden className="h-4 w-4" />
          </Link>
        ) : null}
        {rows.length > 0 && next.length > 0 ? (
          <div className="mt-4">
            <h3 className="text-xs font-semibold uppercase tracking-[0.08em] text-muted-foreground">
              {t("home.today.then")}
            </h3>
            <NextRows next={next} now={now} className="mt-2" />
          </div>
        ) : null}
      </>
    );
  }
  return (
    <section data-testid="home-today" data-guide="home-today">
      <SectionHeader
        title={t(mine && rows.length === 0 ? "home.today.titleNext" : "home.today.title")}
        icon={<Star aria-hidden className="h-4 w-4 shrink-0 text-primary" />}
        aside={action}
      />
      {query.isError && query.data ? (
        <StaleNote className="mt-1" onRetry={() => void query.refetch()} />
      ) : null}
      {suggestion}
      {body}
    </section>
  );
}
