/**
 * «Partidos relevantes» and «Qué se juega» of the general layer (plan de Inicio, 3.1b), both from GET /home and both with the
 * reason chosen on the server (./homeReason.ts words it):
 *
 *   Partidos relevantes  the matches in play that have a reason - a final, a second leg and how the tie goes, a fight for the
 *                        title, Europe, relegation or promotion, a comeback -, four at most, by competition priority;
 *   Qué se juega         the matches not yet started in the next 36 hours with something at stake, one sentence each.
 *
 * A match with no reason is not shown, and a block with nothing to show stays out of the page: nothing is made up to fill it.
 * A load that fails is shown by «En vivo», which reads the same query; these two only draw what came.
 */
import { Link } from "@tanstack/react-router";
import { Compass, Scale } from "lucide-react";
import type { ReactNode } from "react";
import { CompetitionTag, Matchup } from "@/components/football/Logos";
import { t } from "@/lib/i18n";
import { formatDate, formatTime, relativeDay } from "@/lib/time";
import type { Envelope } from "@/lib/api/v1/types";
import type { Home, HomeAtStake, HomeReason, HomeRelevant } from "@/lib/api/v1/types_product";
import type { TodayForecast } from "@/lib/api/v1/types_today";
import { countryLabel } from "@/product/matches/country";
import { MatchClock } from "@/product/live/LiveCard";
import { Card, SectionHeader } from "@/product/shared/States";
import { whole } from "@/product/shared/whole";
import type { UseQueryResult } from "@tanstack/react-query";
import { cn } from "@/lib/utils";
import { useFold } from "./fold";
import { reasonText } from "./homeReason";

type HomeQuery = UseQueryResult<Envelope<Home>>;

const ROW =
  "flex h-full items-start gap-3 px-4 py-3 transition-colors hover:bg-elevated/50 focus-visible:bg-elevated/60 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-ring max-[299px]:gap-2 max-[299px]:px-3 sm:px-5";

/** What a phone keeps of each list before «Ver más» (plan de Inicio, 4.1). */
const KEEP = 3;

function Rows({
  children,
  count,
  testId,
  more,
}: {
  children: ReactNode;
  count: number;
  testId: string;
  more: ReactNode;
}) {
  return (
    <>
      <Card className="mt-3 overflow-hidden">
        <ul className="grid grid-cols-1 gap-px bg-border/70 @3xl:grid-cols-2" data-testid={testId}>
          {children}
          {count % 2 === 1 ? <li aria-hidden className="hidden bg-card @3xl:block" /> : null}
        </ul>
      </Card>
      {more}
    </>
  );
}

/** The sentences of a match's reasons: the ones the client can word, in the server's order. */
export function Reasons({
  reasons,
  size = "sm",
}: {
  reasons: HomeReason[];
  /** `md` where the row has room (Partidos relevantes): the sentence reads at body size. */
  size?: "sm" | "md";
}) {
  const lines = reasons.map(reasonText).filter((x): x is string => x !== null);
  if (lines.length === 0) return null;
  return (
    <ul className="space-y-1 border-l-2 border-primary/30 pl-2.5" data-testid="reason-lines">
      {lines.map((line) => (
        <li
          key={line}
          className={cn(
            "leading-snug text-muted-foreground",
            size === "md" ? "text-sm" : "text-xs",
          )}
        >
          {line}
        </li>
      ))}
    </ul>
  );
}

function RelevantRow({ x }: { x: HomeRelevant }) {
  const m = x.match;
  const score =
    m.goals_home !== null && m.goals_away !== null
      ? { home: m.goals_home, away: m.goals_away }
      : null;
  return (
    <Link
      to="/matches/$fixtureId"
      params={{ fixtureId: String(m.fixture_id) }}
      data-testid="relevant-row"
      data-fixture={m.fixture_id}
      className={ROW}
    >
      <div className="min-w-0 flex-1 space-y-1.5">
        {/* Second audit: the live minute goes beside the score, not in a column of its own. */}
        <div className="flex flex-wrap items-start gap-2">
          <Matchup
            home={{ name: m.home.name, logo: m.home.logo_url }}
            away={{ name: m.away.name, logo: m.away.logo_url }}
            score={score}
            live
            size={18}
            strong={false}
            // «Descanso» goes under the names when it would leave them no room (UX-482)
            className="min-w-0 flex-1 basis-36 font-medium"
          />
          <div className="shrink-0 pt-0.5" data-testid="relevant-clock">
            <MatchClock m={m} />
          </div>
        </div>
        <CompetitionTag
          name={m.competition}
          logo={m.competition_logo}
          flag={m.competition_flag}
          country={countryLabel(m.country, m.country_code) ?? m.country}
          size={12}
          className="min-w-0 text-caption"
        />
        <Reasons reasons={x.reasons} size="md" />
        {x.analysis ? (
          <p className="text-sm leading-snug text-muted-foreground" data-testid="relevant-analysis">
            {whole(x.analysis)}
          </p>
        ) : null}
      </div>
    </Link>
  );
}

/** Partidos relevantes: the matches in play with a reason; out of the page when there are none. */
export function RelevantNowBlock({ query }: { query: HomeQuery }) {
  const rows = query.data?.data?.relevant?.data ?? [];
  const fold = useFold(rows.length, KEEP);
  if (rows.length === 0) return null;
  return (
    <section data-testid="home-relevant">
      <SectionHeader
        title={t("home.relevant.title")}
        subtitle={t("home.relevant.subtitle")}
        icon={<Compass aria-hidden className="h-4 w-4 shrink-0 text-primary" />}
        action={{ label: t("common.seeAll"), to: "/live" }}
      />
      <Rows count={rows.length} testId="relevant-list" more={fold.more}>
        {rows.map((x, i) => (
          <li key={x.match.fixture_id} className={cn("bg-card", fold.row(i))}>
            <RelevantRow x={x} />
          </li>
        ))}
      </Rows>
    </section>
  );
}

/** «Hoy · 21:00», «Mañana · 03:00» or the date, then the hour. */
export function kickoffAt(at: string, now: number = Date.now()): string {
  const rel = relativeDay(at, undefined, now);
  const day =
    rel === "today"
      ? t("common.day.today")
      : rel === "tomorrow"
        ? t("common.day.tomorrow")
        : formatDate(at);
  return `${day} · ${formatTime(at)}`;
}

function AtStakeRow({ x, now }: { x: HomeAtStake; now: number }) {
  return (
    <Link
      to="/matches/$fixtureId"
      params={{ fixtureId: String(x.fixture_id) }}
      data-testid="at-stake-row"
      data-fixture={x.fixture_id}
      className={ROW}
    >
      <div className="min-w-0 flex-1 space-y-1.5">
        <Matchup
          home={{ name: x.home.name, logo: x.home.logo_url }}
          away={{ name: x.away.name, logo: x.away.logo_url }}
          score={null}
          size={18}
          strong={false}
          className="font-medium"
        />
        <div className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1 text-caption">
          <span className="numeric font-semibold text-foreground" data-testid="at-stake-kickoff">
            {kickoffAt(x.kickoff_at, now)}
          </span>
          <CompetitionTag
            name={x.competition.name}
            logo={x.competition.logo_url}
            flag={x.competition.flag_url}
            country={x.competition.country}
            size={12}
            className="min-w-0"
          />
        </div>
        <Reasons reasons={[x.reason]} />
      </div>
    </Link>
  );
}

/** The forecast of a match as Inicio has it (GET /today): the likeliest outcome, its figure and its seal. */
export type StakeForecast = TodayForecast;

function forecastLabel(x: HomeAtStake, f: StakeForecast): string {
  if (f.outcome === "draw") return t("home.atStake.draw");
  return t("home.atStake.wins", { team: f.outcome === "home" ? x.home.name : x.away.name });
}

/**
 * Qué se juega: the matches of the next 36 hours with something at stake; out of the page when there are none. From a
 * 48 rem column it is the sheet's table (I06): time, match, PrediGol's forecast with its seal (the figure as /today gives
 * it, never computed here) and what is at stake.
 */
export function AtStakeBlock({
  query,
  now,
  forecasts,
}: {
  query: HomeQuery;
  now: number;
  forecasts?: ReadonlyMap<number, StakeForecast> | undefined;
}) {
  const rows = query.data?.data?.at_stake?.data ?? [];
  const fold = useFold(rows.length, KEEP);
  if (rows.length === 0) return null;
  return (
    <section data-testid="home-at-stake" className="@container">
      <SectionHeader
        title={t("home.atStake.title")}
        subtitle={t("home.atStake.subtitle")}
        icon={<Scale aria-hidden className="h-4 w-4 shrink-0 text-primary" />}
        action={{ label: t("home.atStake.all"), to: "/matches" }}
      />
      <div className="@2xl:hidden">
        <Rows count={rows.length} testId="at-stake-list" more={fold.more}>
          {rows.map((x, i) => (
            <li key={x.fixture_id} className={cn("bg-card", fold.row(i))}>
              <AtStakeRow x={x} now={now} />
            </li>
          ))}
        </Rows>
      </div>
      <Card className="mt-3 hidden overflow-hidden @2xl:block" data-testid="at-stake-table">
        <div
          // for the eye: each row is a link that says all of it
          aria-hidden
          className="grid grid-cols-[4.5rem_minmax(10rem,1.2fr)_minmax(9rem,1fr)_minmax(10rem,1.3fr)] gap-x-4 border-b border-border px-4 py-2.5 text-label text-subtle-foreground"
        >
          <span>{t("home.atStake.time")}</span>
          <span>{t("home.atStake.match")}</span>
          <span>{t("home.atStake.forecast")}</span>
          <span>{t("home.atStake.stakes")}</span>
        </div>
        <ul className="divide-y divide-border/70">
          {rows.map((x) => {
            const f = forecasts?.get(x.fixture_id) ?? null;
            const share = f ? Math.min(1, Math.max(0, Number(f.probability))) : null;
            return (
              <li key={x.fixture_id}>
                <Link
                  to="/matches/$fixtureId"
                  params={{ fixtureId: String(x.fixture_id) }}
                  data-testid="at-stake-table-row"
                  className="grid grid-cols-[4.5rem_minmax(10rem,1.2fr)_minmax(9rem,1fr)_minmax(10rem,1.3fr)] items-center gap-x-4 px-4 py-3 transition-colors hover:bg-elevated/50 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-ring"
                >
                  <span className="numeric text-sm font-semibold">
                    {kickoffAt(x.kickoff_at, now)}
                  </span>
                  <Matchup
                    home={{ name: x.home.name, logo: x.home.logo_url }}
                    away={{ name: x.away.name, logo: x.away.logo_url }}
                    score={null}
                    size={18}
                    strong={false}
                    className="font-medium"
                  />
                  {f && share !== null ? (
                    <span className="min-w-0 space-y-1">
                      <span className="block h-1.5 overflow-hidden rounded-full bg-muted">
                        <span
                          className="block h-full rounded-full bg-primary"
                          style={{ width: `${share * 100}%` }}
                        />
                      </span>
                      <span className="block text-caption">
                        <span className="numeric font-semibold text-primary">
                          {Math.round(share * 100)}&nbsp;%
                        </span>{" "}
                        <span className="text-muted-foreground">{forecastLabel(x, f)}</span>{" "}
                        {f.calibrated ? null : (
                          <span className="font-semibold text-warning">
                            · {t("intelligence.calibration.uncalibrated")}
                          </span>
                        )}
                      </span>
                    </span>
                  ) : (
                    <span className="text-caption text-subtle-foreground">
                      {t("home.atStake.noForecast")}
                    </span>
                  )}
                  <span className="min-w-0 text-small text-muted-foreground">
                    <Reasons reasons={[x.reason]} />
                  </span>
                </Link>
              </li>
            );
          })}
        </ul>
      </Card>
    </section>
  );
}
