/**
 * «Últimos resultados» (plan de Inicio, 3.1; UX-506), the last block of the page: the matches that ended in the last 24 hours, six at
 * most, of the competitions that come first - chosen by the server (GET /home), the most recent first. One of the reader's that
 * «Tus partidos» already shows is left out, and the next one by importance takes its place (UX-602). Each row says when it was
 * played («Hoy · 18:00», «Ayer · 21:30»), who against whom with the score, the competition and how it ended («Final», «Final
 * (prór.)», «Final (pen.)» and the shoot-out), and opens the match on its Postpartido. A refresh that fails keeps the rows
 * with a small notice (plan de Inicio, 1.4); a day without results says so.
 */
import { Link } from "@tanstack/react-router";
import { History } from "lucide-react";
import { Loading } from "@/components/system/Loading";
import { CompetitionTag, Matchup } from "@/components/football/Logos";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import type { HomeResult } from "@/lib/api/v1/types_product";
import { formatDate, formatTime, relativeDay } from "@/lib/time";
import { Card, ErrorState, SectionHeader, SkeletonBlock, StaleNote } from "@/product/shared/States";
import { whole } from "@/product/shared/whole";
import { useFold } from "./fold";
import { lineOf } from "./line";
import type { HomeQuery } from "./LiveBlock";

const NONE: ReadonlySet<number> = new Set();
const SHOWN = 6;

/** The six of the block: the first that «Tus partidos» does not show, in the order the server chose them, the newest first. */
export function resultsShown(
  all: readonly HomeResult[],
  hide: ReadonlySet<number> = NONE,
): HomeResult[] {
  return all
    .filter((r) => !hide.has(r.fixture_id))
    .slice(0, SHOWN)
    .sort((a, b) => Date.parse(b.kickoff_at) - Date.parse(a.kickoff_at));
}

/** «Hoy», «Ayer» or «sáb 4 oct», then the hour: «Hoy · 18:00». */
export function playedAt(at: string, now: number = Date.now()): string {
  const rel = relativeDay(at, undefined, now);
  const day =
    rel === "today"
      ? t("common.day.today")
      : rel === "yesterday"
        ? t("common.day.yesterday")
        : formatDate(at);
  return `${day} · ${formatTime(at)}`;
}

function ResultRow({ r, now }: { r: HomeResult; now: number }) {
  const pens =
    r.pens_home != null && r.pens_away != null ? { home: r.pens_home, away: r.pens_away } : null;
  const line = lineOf(r.highlight, r.highlight_en);
  return (
    <Link
      to="/matches/$fixtureId"
      params={{ fixtureId: String(r.fixture_id) }}
      hash="postmatch"
      data-testid="today-row"
      data-fixture={r.fixture_id}
      className="flex h-full items-start gap-3 px-4 py-3 transition-colors hover:bg-elevated/50 focus-visible:bg-elevated/60 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-ring max-[299px]:gap-2 max-[299px]:px-3 sm:px-5"
    >
      {/* the column of every list of Inicio, whatever the way of ending: the teams of all the rows start at the same place (UX-506) */}
      <div className="w-14 shrink-0 pt-0.5">
        <span className="flex flex-col leading-tight">
          <span className="text-xs font-medium text-muted-foreground">
            {t(`matches.clock.${r.status}`)}
          </span>
          {pens ? (
            <span className="numeric text-micro text-subtle-foreground">
              {t("matches.row.pens", pens)}
            </span>
          ) : null}
        </span>
      </div>
      <div className="min-w-0 flex-1 space-y-1.5">
        <Matchup
          home={{ name: r.home.name, logo: r.home.logo_url }}
          away={{ name: r.away.name, logo: r.away.logo_url }}
          score={{ home: r.goals_home, away: r.goals_away }}
          size={18}
          strong={false}
          className="font-medium"
        />
        <div className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1 text-caption">
          <CompetitionTag
            name={r.competition.name}
            logo={r.competition.logo_url}
            flag={r.competition.flag_url}
            country={r.competition.country}
            size={12}
            className="min-w-0"
          />
          <span className="numeric text-muted-foreground" data-testid="result-played-at">
            {playedAt(r.kickoff_at, now)}
          </span>
        </div>
        {line ? (
          <p className="text-xs leading-snug text-muted-foreground" data-testid="result-highlight">
            {whole(line)}
          </p>
        ) : null}
      </div>
    </Link>
  );
}

export function ResultsBlock({
  query,
  now,
  hide = NONE,
}: {
  query: HomeQuery;
  now: number;
  /** The matches «Tus partidos» already shows. */
  hide?: ReadonlySet<number>;
}) {
  const home = query.data?.data ?? null;
  const all = home?.results?.data ?? [];
  const rows = resultsShown(all, hide);
  // A phone keeps four of the six (plan de Inicio, 4.1).
  const fold = useFold(rows.length, 4);
  // the only ones are the reader's, said above: nothing is missing, so nothing is said
  if (all.length > 0 && rows.length === 0) return null;
  let body;
  if (query.isPending) {
    body = (
      <Loading className="mt-3 space-y-px">
        {[0, 1].map((i) => (
          <SkeletonBlock
            key={i}
            className="h-[4.5rem] rounded-none first:rounded-t-xl last:rounded-b-xl"
          />
        ))}
      </Loading>
    );
  } else if (!home) {
    body = (
      <Card className="mt-3">
        <ErrorState error={query.error} onRetry={() => void query.refetch()} />
      </Card>
    );
  } else if (rows.length === 0) {
    body = (
      <p
        data-empty-state
        data-testid="results-empty"
        className="mt-3 rounded-xl border border-border bg-card px-4 py-3 text-sm text-muted-foreground"
      >
        {t("home.results.empty")}
      </p>
    );
  } else {
    body = (
      <>
        <Card className="mt-3 overflow-hidden">
          <ul
            className="grid grid-cols-1 gap-px bg-border/70 @2xl:grid-cols-2"
            data-testid="results-list"
          >
            {rows.map((r, i) => (
              <li key={r.fixture_id} className={cn("bg-card", fold.row(i))}>
                <ResultRow r={r} now={now} />
              </li>
            ))}
            {rows.length % 2 === 1 ? (
              <li aria-hidden className="hidden bg-card @2xl:block" />
            ) : null}
          </ul>
        </Card>
        {fold.more}
      </>
    );
  }
  return (
    <section data-testid="home-results" data-guide="home-results">
      <SectionHeader
        title={t("home.results.title")}
        icon={<History aria-hidden className="h-4 w-4 shrink-0 text-primary" />}
      />
      {query.isError && home ? (
        <StaleNote className="mt-1" onRetry={() => void query.refetch()} />
      ) : null}
      {body}
    </section>
  );
}
