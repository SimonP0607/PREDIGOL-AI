/**
 * «Próximos partidos» (UX-506): one list, by day, of what is worth a look in the next 36 hours (./upcoming chooses it from what GET /home and
 * GET /today already say). On a phone each match is the row of «Tus partidos»; from a 42 rem column it is the table of sheet I06:
 * the hour, the match, PrediGol's forecast - the figure as /today gives it, never computed here - and what is at stake.
 * Out of the page when there is nothing to show; GET /today that cannot be read is said here when no block above says it
 * (GET /home's is «En vivo ahora»'s to tell).
 */
import { Link } from "@tanstack/react-router";
import { CalendarDays } from "lucide-react";
import { Loading } from "@/components/system/Loading";
import { CompetitionTag, Matchup } from "@/components/football/Logos";
import { t } from "@/lib/i18n";
import { formatDate, getTimeZone, relativeDay } from "@/lib/time";
import { cn } from "@/lib/utils";
import type { TodayMatch } from "@/lib/api/v1/types_today";
import { Card, ErrorState, SectionHeader, SkeletonBlock, StaleNote } from "@/product/shared/States";
import { Hour } from "@/product/shared/Hour";
import { whole } from "@/product/shared/whole";
import { useFold } from "./fold";
import type { TodayQuery } from "./TodayBlocks";
import { Soon, TodayRow } from "./TodayRow";
import { byDay, UPCOMING_PHONE, type UpcomingMatch } from "./upcoming";

/** «Hoy», «Mañana» or the date. */
function dayName(at: string, now: number): string {
  const rel = relativeDay(at, undefined, now);
  if (rel === "today") return t("common.day.today");
  return rel === "tomorrow" ? t("common.day.tomorrow") : formatDate(at);
}

function forecastText(m: TodayMatch): string {
  const f = m.forecast;
  if (!f) return "";
  if (f.outcome === "draw") return t("home.upcoming.draw");
  return t("home.upcoming.wins", { team: f.outcome === "home" ? m.home.name : m.away.name });
}

/** PrediGol's forecast of a row of the table: its share as a bar and in words; nothing while the match's day has not been read. */
function ForecastCell({ m, known }: { m: TodayMatch; known: boolean }) {
  const f = m.forecast;
  if (!f) {
    return (
      <span className="text-caption text-subtle-foreground">
        {known ? t("home.upcoming.noForecast") : null}
      </span>
    );
  }
  const share = Math.min(1, Math.max(0, Number(f.probability)));
  return (
    <span className="min-w-0 space-y-1">
      <span aria-hidden className="block h-1.5 overflow-hidden rounded-full bg-muted">
        <span
          className="block h-full rounded-full bg-primary"
          style={{ width: `${share * 100}%` }}
        />
      </span>
      <span className="block text-caption">
        <span className="numeric font-semibold text-primary">{Math.round(share * 100)}&nbsp;%</span>{" "}
        <span className="text-muted-foreground">{forecastText(m)}</span>{" "}
        {f.calibrated ? null : (
          <span className="font-semibold text-warning">
            · {t("intelligence.calibration.uncalibrated")}
          </span>
        )}
      </span>
    </span>
  );
}

const COLUMNS =
  "grid grid-cols-[4rem_minmax(10rem,1.2fr)_minmax(9rem,1fr)_minmax(9rem,1.1fr)] gap-x-4 px-4";
const DAY = "bg-elevated/40 px-4 py-2 text-label text-muted-foreground";

export function UpcomingBlock({
  rows,
  now,
  query,
}: {
  rows: readonly UpcomingMatch[];
  now: number;
  /** GET /today, while no block above says how its reading goes: that it is still being read, or that it failed. */
  query: TodayQuery | null;
}) {
  const fold = useFold(rows.length, UPCOMING_PHONE);
  const retry = () => void query?.refetch();
  // nothing was read yet, or at all: that is no day without matches
  const unread = rows.length === 0 && query !== null && !query.data;
  if (rows.length === 0 && !unread) return null;
  const heading = (
    <SectionHeader
      title={t("home.upcoming.title")}
      icon={<CalendarDays aria-hidden className="h-4 w-4 shrink-0 text-primary" />}
      action={{ label: t("home.upcoming.all"), to: "/matches" }}
    />
  );
  if (unread) {
    return (
      <section data-testid="home-upcoming">
        {heading}
        {query.isError ? (
          <Card className="mt-3">
            <ErrorState error={query.error} onRetry={retry} />
          </Card>
        ) : (
          <Loading className="mt-3">
            <SkeletonBlock className="h-72 rounded-xl" />
          </Loading>
        )}
      </section>
    );
  }
  const days = byDay(rows, getTimeZone());
  return (
    <section data-testid="home-upcoming" data-guide="home-upcoming" className="@container">
      {heading}
      {query?.isError ? <StaleNote className="mt-1" onRetry={retry} /> : null}
      <Card className="mt-3 overflow-hidden @2xl:hidden" data-testid="upcoming-list">
        {days.map((d) => (
          <div key={d.key}>
            <h3 className={cn(DAY, "sm:px-5", fold.row(d.from))}>{dayName(d.at, now)}</h3>
            <ul className="divide-y divide-border/70">
              {d.rows.map((x, i) => (
                <li key={x.match.fixture_id} className={fold.row(d.from + i)}>
                  <TodayRow m={x.match} now={now} line={x.stakes} dayNamed />
                </li>
              ))}
            </ul>
          </div>
        ))}
      </Card>
      {fold.more}
      <Card className="mt-3 hidden overflow-hidden @2xl:block" data-testid="upcoming-table">
        <div
          // for the eye: each row is a link that says all of it
          aria-hidden
          className={cn(COLUMNS, "border-b border-border py-2.5 text-label text-subtle-foreground")}
        >
          <span>{t("home.upcoming.time")}</span>
          <span>{t("home.upcoming.match")}</span>
          <span>{t("home.upcoming.forecast")}</span>
          <span>{t("home.upcoming.stakes")}</span>
        </div>
        {days.map((d) => (
          <div key={d.key}>
            <h3 className={DAY}>{dayName(d.at, now)}</h3>
            <ul className="divide-y divide-border/70">
              {d.rows.map(({ match: m, stakes, known }) => (
                <li key={m.fixture_id}>
                  <Link
                    to="/matches/$fixtureId"
                    params={{ fixtureId: String(m.fixture_id) }}
                    data-testid="upcoming-table-row"
                    data-fixture={m.fixture_id}
                    className={cn(
                      COLUMNS,
                      "items-center py-3 transition-colors hover:bg-elevated/50 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-ring",
                    )}
                  >
                    <span className="flex flex-col leading-tight">
                      <span className="numeric text-sm font-semibold">
                        <Hour at={m.kickoff_at} />
                      </span>
                      <Soon at={m.kickoff_at} now={now} />
                    </span>
                    <span className="min-w-0 space-y-1">
                      <Matchup
                        home={{ name: m.home.name, logo: m.home.logo_url }}
                        away={{ name: m.away.name, logo: m.away.logo_url }}
                        score={null}
                        size={18}
                        strong={false}
                        className="font-medium"
                      />
                      <CompetitionTag
                        name={m.competition.name}
                        logo={m.competition.logo_url}
                        flag={m.competition.flag_url}
                        country={m.competition.country}
                        size={12}
                        className="min-w-0 text-caption"
                      />
                    </span>
                    <ForecastCell m={m} known={known} />
                    <span className="min-w-0 text-xs leading-snug text-muted-foreground">
                      {stakes ? whole(stakes) : null}
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </Card>
    </section>
  );
}
