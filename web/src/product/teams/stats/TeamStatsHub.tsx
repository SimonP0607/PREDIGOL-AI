/**
 * The advanced statistics of a team (plan EA, EA-102, EA-106 and EA-107; maquetas V2·1, V2·5, V2·6 and V2·7): the «Estadísticas»
 * tab of the profile turned into its centre of analysis. Scope (last 5/10/20, season) and context (all, home, away) change the series
 * the server already computed (C-13); nothing is recomputed here. On a phone and a tablet, one part at a time, as in a match (UX-511):
 * nine charts one under another were seven screens. A chart without data is not drawn, and a part without charts has no chip. Shown while
 * FBI_STATS_V2 is on; otherwise the tab stays as it was.
 */
import { useState, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { ArrowLeftRight } from "lucide-react";
import { live } from "@/lib/api/v1/queries";
import { LiveApiError } from "@/lib/api/v1/client";
import { isMissing, present } from "@/lib/api/v1/types_intelligence";
import type { StatsContext, StatsEntity, StatsScope, TeamBody } from "@/lib/api/v1/types_stats";
import { t } from "@/lib/i18n";
import { formatRelative } from "@/lib/time";
import { cn } from "@/lib/utils";
import { Card, EmptyState, ErrorState, SkeletonCards } from "@/product/shared/States";
import { EvidenceChart } from "@/components/analytics/EvidenceChart";
import { READER_REVIEW } from "@/components/analytics/readerReview";
import { ChartCard } from "@/components/analytics/stats/ChartCard";
import { Segmented } from "@/components/ui/segmented";
import { ChipGroup } from "@/product/picks/Controls";
import {
  halvesReading,
  intervalsReading,
  performanceReading,
  pulseReading,
  radarReading,
  statesReading,
  survivalReading,
  teamForm,
  trendsReading,
  xgReading,
} from "@/components/analytics/stats/howToRead";
import { t as r } from "@/components/analytics/stats/readText";
import {
  matrixTitle,
  repeats,
  toldAxes,
  toldMatrix,
  unmeasured,
} from "@/components/analytics/stats/format";
import { PercentileBars } from "@/components/analytics/stats/PercentileBars";
import { PulseChart } from "@/components/analytics/stats/PulseChart";
import { MirrorBins } from "@/components/analytics/stats/MirrorBins";
import { SurvivalCurve } from "@/components/analytics/stats/SurvivalCurve";
import { TrendMatrix, WilsonRow } from "@/components/analytics/stats/Trends";
import { RadarBars } from "@/components/analytics/stats/RadarBars";
import { Halves, StateBar, XgLine } from "@/components/analytics/stats/SmallCharts";
import { MATRIX_KEYS } from "./shared";

const KEY_FIGURES = ["xg_for", "xg_against", "shots_for", "corners_for", "cards"];
const STREAK_KEYS = ["btts", "over_2_5", "scores_first", "clean_sheet", "win"];

export function StatsFooter({ entity }: { entity: StatsEntity }) {
  return (
    <p className="text-small text-subtle-foreground" data-testid="stats-footer">
      {t("stats.updated", { when: formatRelative(entity.computed_at) })}
    </p>
  );
}

function Controls({
  entity,
  scope,
  context,
  onScope,
  onContext,
  season,
  onSeason,
}: {
  entity: StatsEntity;
  scope: StatsScope;
  context: StatsContext;
  onScope: (s: StatsScope) => void;
  onContext: (c: StatsContext) => void;
  season: number | undefined;
  onSeason: (s: number | undefined) => void;
}) {
  return (
    <div
      className="flex min-w-0 max-w-full flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-center sm:gap-x-5"
      data-testid="stats-controls"
    >
      <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1.5">
        <span className="text-small text-muted-foreground" aria-hidden>
          {t("stats.scopeLabel")}
        </span>
        <Segmented<StatsScope>
          value={scope}
          onChange={onScope}
          label={t("stats.scopeLabel")}
          testId="stats-scope"
          options={(["u5", "u10", "u20", "season"] as const)
            .filter((s) => s === "season" || entity.available_scopes.includes(s) || s === scope)
            .map((s) => ({ value: s, label: t(`stats.scopeShort.${s}`) }))}
        />
      </div>
      <Segmented<StatsContext>
        full
        // beside the others it is as wide as its words, in three equal parts: «Todos» was cut by 2 px
        className="sm:w-60"
        value={context}
        onChange={onContext}
        label={t("stats.contextLabel")}
        testId="stats-context"
        options={(["all", "home", "away"] as const).map((c) => ({
          value: c,
          label: t(`stats.context.${c}`),
        }))}
      />
      {entity.available_competitions.length > 1 ? (
        <label className="flex min-h-11 min-w-0 max-w-full items-center gap-2 text-small text-muted-foreground">
          <span className="sr-only">{t("stats.competitionLabel")}</span>
          {/* «World Cup - Qualification South America 2026» is wider than a phone: the list says it whole */}
          <select
            className="min-h-11 w-full min-w-0 max-w-full truncate rounded-full border border-border bg-elevated px-3 text-sm font-medium text-foreground sm:w-auto"
            value={season ?? entity.competition.competition_season_id}
            onChange={(e) => onSeason(Number(e.target.value))}
          >
            {entity.available_competitions.map((c) => (
              <option key={c.competition_season_id} value={c.competition_season_id}>
                {c.competition.name} {c.season}
              </option>
            ))}
          </select>
        </label>
      ) : null}
    </div>
  );
}

/** What the tab shows, one at a time on a phone and a tablet; all of it at the desk. */
const VIEWS = ["league", "trends", "goals", "first", "profile"] as const;
type View = (typeof VIEWS)[number];

export function TeamSections({ entity, body }: { entity: StatsEntity; body: TeamBody }) {
  const [allFigures, setAllFigures] = useState(false);
  const [picked, setPicked] = useState<View>("league");
  // what its league measures. Where that is only the goals and the points, those are the card, and not five rows of «—» (UX-557)
  const measured = body.figures.filter((f) => !unmeasured(f));
  const keyFigures = measured.filter((f) => KEY_FIGURES.includes(f.key));
  const short = keyFigures.length > 0 ? keyFigures : measured;
  const figures = allFigures ? measured : short;
  const teams = body.figures.find((f) => !isMissing(f.distribution))?.distribution;
  const pulseFor = present(body.pulse_for);
  const pulseAgainst = present(body.pulse_against);
  const intervals = present(body.intervals);
  const survival = present(body.survival);
  const states = present(body.states);
  const halves = present(body.halves);
  const name = body.team.name;
  const matches = body.record.matches;
  const matrix = toldMatrix(present(body.matrix) ?? [], MATRIX_KEYS);
  const repeated = body.trends.items.filter((r) => repeats(r, matches));
  const streaks = repeated.filter((r) => STREAK_KEYS.includes(r.key));
  const xg = xgReading(name, body.series);
  // what stands out, of the matches chosen: a row of the table under it is of a few of them, and the sentence did not say which (UX-559)
  const trends = trendsReading(
    name,
    repeated.filter((r) => STREAK_KEYS.includes(r.key) || MATRIX_KEYS.includes(r.key)),
    matches,
  );
  const common = { evidence: "E1", review: READER_REVIEW } as const;
  const charts: Array<{ key: string; view: View; node: ReactNode }> = [
    {
      key: "performance",
      view: "league",
      node: (
        <EvidenceChart
          {...common}
          title={r("readchart.perf.title")}
          axes={r("readchart.perf.axis")}
          reading={performanceReading(
            name,
            figures,
            matches,
            teams && !isMissing(teams) ? teams.entities : "—",
          )}
          testId="stats-performance"
        >
          <PercentileBars figures={figures} />
          {measured.length > short.length ? (
            <button
              type="button"
              className="mt-2 inline-flex min-h-11 items-center text-small font-semibold text-primary hover:underline focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
              onClick={() => setAllFigures((v) => !v)}
              aria-expanded={allFigures}
            >
              {allFigures ? t("stats.fewerFigures") : t("stats.allFigures", { n: measured.length })}
            </button>
          ) : null}
        </EvidenceChart>
      ),
    },
    ...(streaks.length > 0 || matrix.keys.length > 0
      ? [
          {
            key: "trends",
            view: "trends" as const,
            node: (
              <TrendsCard reading={trends}>
                <div className="space-y-2.5">
                  {streaks.map((row) => (
                    <WilsonRow key={row.key} label={t(`stats.trend.${row.key}`)} row={row} />
                  ))}
                </div>
                {matrix.keys.length > 0 ? (
                  <div className="space-y-2 pt-3">
                    <h3 className="text-small font-semibold text-muted-foreground">
                      {matrixTitle(matrix.columns)}
                    </h3>
                    <TrendMatrix columns={matrix.columns} keys={matrix.keys} />
                  </div>
                ) : null}
              </TrendsCard>
            ),
          },
        ]
      : []),
    ...(intervals
      ? [
          {
            key: "intervals",
            view: "goals" as const,
            node: (
              <EvidenceChart
                {...common}
                title={r("readchart.intervals.title")}
                axes={r("readchart.intervals.axis")}
                reading={intervalsReading(name, intervals)}
                testId="stats-intervals"
              >
                <MirrorBins intervals={intervals} list={false} />
              </EvidenceChart>
            ),
          },
        ]
      : []),
    ...(halves
      ? [
          {
            key: "halves",
            view: "goals" as const,
            node: (
              <EvidenceChart
                {...common}
                title={r("readchart.halves.title")}
                axes={r("readchart.halves.axis")}
                reading={halvesReading(name, halves)}
                testId="stats-halves"
              >
                <Halves halves={halves} />
              </EvidenceChart>
            ),
          },
        ]
      : []),
    ...(pulseFor
      ? [
          {
            key: "pulse",
            view: "goals" as const,
            node: (
              <EvidenceChart
                {...common}
                title={r("readchart.pulse.title")}
                axes={r("readchart.pulse.axis")}
                reading={pulseReading(name, pulseFor, pulseAgainst)}
                testId="stats-pulse"
              >
                <PulseChart
                  label={r("readchart.pulse.title")}
                  series={[
                    { name: t("stats.pulseFor"), pulse: pulseFor, color: "var(--color-primary)" },
                    ...(pulseAgainst
                      ? [
                          {
                            name: t("stats.pulseAgainst"),
                            pulse: pulseAgainst,
                            color: "var(--color-negative)",
                            band: false,
                          },
                        ]
                      : []),
                  ]}
                />
              </EvidenceChart>
            ),
          },
        ]
      : []),
    ...(survival
      ? [
          {
            key: "survival",
            view: "first" as const,
            node: (
              <EvidenceChart
                {...common}
                title={r("readchart.survival.title")}
                axes={r("readchart.survival.axis")}
                reading={survivalReading(name, survival)}
                testId="stats-survival"
              >
                <SurvivalCurve
                  series={[
                    { name, points: survival.points, color: "var(--color-primary)" },
                    {
                      name: t("stats.survivalLeague"),
                      points: survival.league_points,
                      color: "var(--color-subtle-foreground)",
                      dashed: true,
                    },
                  ]}
                />
              </EvidenceChart>
            ),
          },
        ]
      : []),
    ...(states
      ? [
          {
            key: "states",
            view: "first" as const,
            node: (
              <EvidenceChart
                {...common}
                title={r("readchart.states.title")}
                axes={r("readchart.states.axis")}
                reading={statesReading(name, states)}
                testId="stats-states"
              >
                <StateBar states={states} />
              </EvidenceChart>
            ),
          },
        ]
      : []),
    ...(toldAxes([{ axes: body.radar }]).length > 0
      ? [
          {
            key: "radar",
            view: "profile" as const,
            node: (
              <EvidenceChart
                {...common}
                title={r("readchart.radar.title")}
                axes={r("readchart.radar.axis")}
                reading={radarReading(name, body.radar, matches)}
                footer={r("readchart.radar.how")}
                testId="stats-radar"
              >
                <RadarBars sides={[{ name, axes: body.radar, color: "var(--color-primary)" }]} />
              </EvidenceChart>
            ),
          },
        ]
      : []),
    ...(xg
      ? [
          {
            key: "xg",
            view: "profile" as const,
            node: (
              <EvidenceChart
                {...common}
                title={r("readchart.xg.title")}
                terms={["xg"]}
                axes={r("readchart.xg.axis")}
                reading={xg}
                testId="stats-xg"
              >
                <XgLine series={body.series} />
              </EvidenceChart>
            ),
          },
        ]
      : []),
  ];
  const views = VIEWS.filter((v) => charts.some((c) => c.view === v));
  const view = views.includes(picked) ? picked : "league";
  return (
    <div className="space-y-4">
      <p
        className="rounded-2xl border border-border bg-card p-4 text-sm text-foreground-soft"
        data-testid="stats-summary"
      >
        {teamForm(body.record)}
      </p>
      <ChipGroup<View>
        label={t("stats.viewLabel")}
        value={view}
        onChange={setPicked}
        testId="stats-views"
        className="relative lg:hidden max-sm:-mx-4 max-sm:flex-nowrap max-sm:overflow-x-auto max-sm:px-4 max-sm:py-1 max-sm:[scrollbar-width:none] max-sm:[&>button]:shrink-0"
        options={views.map((v) => ({ value: v, label: t(`stats.view.${v}`) }))}
      />
      {/* On a wide screen, one under another in two columns: by rows, a short card left a hole as tall as its neighbour (UX-580) */}
      <div className="gap-4 max-lg:grid lg:-mb-4 lg:columns-2">
        {charts.map((c) => (
          <div
            key={c.key}
            className={cn(
              "min-w-0 lg:mb-4 lg:break-inside-avoid",
              c.view !== view && "max-lg:hidden",
            )}
          >
            {c.node}
          </div>
        ))}
      </div>
      <StatsFooter entity={entity} />
    </div>
  );
}

/** What repeats, with the sentence of what stands out from the league when there is one. */
function TrendsCard({
  reading,
  children,
}: {
  reading: ReturnType<typeof trendsReading>;
  children: ReactNode;
}) {
  const title = r("readchart.trends.title");
  if (!reading)
    return (
      <ChartCard title={title} testId="stats-trends">
        {children}
      </ChartCard>
    );
  return (
    <EvidenceChart
      evidence="E1"
      review={READER_REVIEW}
      title={title}
      axes={r("readchart.trends.axis")}
      reading={reading}
      testId="stats-trends"
    >
      {children}
    </EvidenceChart>
  );
}

export function TeamStatsHub({ teamId }: { teamId: string }) {
  const [scope, setScope] = useState<StatsScope>("u10");
  const [context, setContext] = useState<StatsContext>("all");
  const [season, setSeason] = useState<number | undefined>(undefined);
  const q = useQuery(live.teamStats(teamId, { scope, context, ...(season ? { season } : {}) }));
  const fallback = useQuery({
    ...live.teamStats(teamId, { scope: "season", context, ...(season ? { season } : {}) }),
    enabled:
      q.isError && q.error instanceof LiveApiError && q.error.status === 404 && scope !== "season",
  });
  const data = q.data ?? fallback.data;
  if (q.isPending) return <SkeletonCards count={3} />;
  if (!data) {
    if (
      q.error instanceof LiveApiError &&
      q.error.status === 404 &&
      (scope === "season" || fallback.isError)
    )
      return (
        <Card className="p-4">
          <EmptyState title={t("stats.none")} />
        </Card>
      );
    if (fallback.isPending && scope !== "season") return <SkeletonCards count={2} />;
    return (
      <Card>
        <ErrorState error={q.error} onRetry={() => void q.refetch()} />
      </Card>
    );
  }
  const entity = data.data.entities[0];
  const body = entity ? present(entity.team) : null;
  if (!entity || !body)
    return (
      <Card className="p-4">
        <EmptyState title={t("stats.none")} />
      </Card>
    );
  return (
    <div className="flex flex-col gap-4" data-testid="team-stats-hub">
      {data.data.freshness.stale ? (
        <p className="rounded-xl bg-warning-soft p-3 text-small text-warning">{t("stats.stale")}</p>
      ) : null}
      <Controls
        entity={entity}
        scope={entity.scope}
        context={context}
        onScope={setScope}
        onContext={setContext}
        season={season}
        onSeason={setSeason}
      />
      <TeamSections entity={entity} body={body} />
      <Link
        to="/compare/teams"
        search={{ a: Number(teamId) }}
        className="inline-flex min-h-11 items-center gap-2 self-start rounded-xl border border-border bg-card px-4 text-sm font-semibold hover:border-primary hover:text-primary focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
        data-testid="stats-compare"
      >
        <ArrowLeftRight aria-hidden className="h-4 w-4" /> {t("stats.compareTeam")}
      </Link>
    </div>
  );
}
