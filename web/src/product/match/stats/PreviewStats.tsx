/**
 * The match in statistics before kick-off (plan EA, EA-203; maqueta V2·11): the two sides each in its own context - the home side's
 * home matches, the away side's away matches - against its own league: the goal pulse of both, goals by interval in mirror, the
 * percentiles side by side, the game states and the trends of the match with their sample. Inside the existing «Estadísticas» tab:
 * no tab is added. Shown while FBI_STATS_V2 is on; otherwise the tab is what it was.
 */
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { live } from "@/lib/api/v1/queries";
import { LiveApiError } from "@/lib/api/v1/client";
import { present } from "@/lib/api/v1/types_intelligence";
import type { StatsScope, TeamBody } from "@/lib/api/v1/types_stats";
import { t } from "@/lib/i18n";
import { EvidenceChart } from "@/components/analytics/EvidenceChart";
import { READER_REVIEW } from "@/components/analytics/readerReview";
import { ChartCard, ChipChoice } from "@/components/analytics/stats/ChartCard";
import { Segmented } from "@/components/ui/segmented";
import { ChipGroup } from "@/product/picks/Controls";
import {
  compareRadarReading,
  intervalsReading,
  pulseReading,
  survivalReading,
  together,
} from "@/components/analytics/stats/howToRead";
import { CARD_COLUMNS } from "@/components/analytics/stats/layout";
import { t as r } from "@/components/analytics/stats/readText";
import { PulseChart } from "@/components/analytics/stats/PulseChart";
import { MirrorBins } from "@/components/analytics/stats/MirrorBins";
import { SurvivalCurve } from "@/components/analytics/stats/SurvivalCurve";
import { FigurePairs } from "@/components/analytics/stats/FigurePairs";
import { repeats, toldAxes } from "@/components/analytics/stats/format";
import { RadarBars } from "@/components/analytics/stats/RadarBars";
import { StatsFooter } from "@/product/teams/stats/TeamStatsHub";
import { teamColor } from "@/product/teams/stats/shared";

const CROSS_TRENDS = ["btts", "over_2_5", "scores_first", "corners_over_9_5", "cards_over_4_5"];
const CROSS_FIGURES = [
  "goals_for",
  "goals_against",
  "xg_for",
  "xg_against",
  "shots_for",
  "corners_for",
  "cards",
];

/** What the section shows, one at a time on a phone and a tablet - five charts one under another were four screens -, all of it at the desk. */
const VIEWS = ["figures", "trends", "goals", "first", "profile"] as const;
type View = (typeof VIEWS)[number];

export function PreviewStats({ fixtureId }: { fixtureId: string }) {
  const [scope, setScope] = useState<StatsScope>("u10");
  const [side, setSide] = useState<0 | 1>(0);
  const [picked, setPicked] = useState<View>("figures");
  const q = useQuery(live.matchStatsPreview(fixtureId, scope));
  if (q.isPending) return null;
  if (q.isError) {
    if (q.error instanceof LiveApiError && q.error.status === 404)
      return <p className="text-small text-subtle-foreground">{t("stats.previewNone")}</p>;
    return null;
  }
  const entities = q.data.data.entities;
  const bodies = entities.map((e) => present(e.team));
  if (bodies.length < 2 || bodies.some((b) => !b)) return null;
  const [home, away] = bodies as [TeamBody, TeamBody];
  const pulses = [home, away]
    .map((b, i) => ({ b, i, p: present(b.pulse_for) }))
    .filter((x) => x.p !== null)
    .map((x) => ({ name: x.b.team.name, pulse: x.p!, color: teamColor(x.i), band: x.i === 0 }));
  const chosen = side === 0 ? home : away;
  const intervals = present(chosen.intervals);
  const sh = present(home.survival);
  const sa = present(away.survival);
  const common = { evidence: "E1", review: READER_REVIEW } as const;
  const pulseReadings = [home, away]
    .map((b) => ({ b, p: present(b.pulse_for) }))
    .filter((x) => x.p !== null)
    .map((x) => pulseReading(x.b.team.name, x.p!, present(x.b.pulse_against)));
  const there: Record<View, boolean> = {
    figures: true,
    trends: true,
    goals: pulses.length > 0 || intervals !== null,
    first: sh !== null && sa !== null,
    profile: toldAxes([{ axes: home.radar }, { axes: away.radar }]).length > 0,
  };
  const views = VIEWS.filter((v) => there[v]);
  const view = there[picked] ? picked : "figures";
  const only = (v: View) => (v === view ? undefined : "max-lg:hidden");
  return (
    <section
      className="space-y-3"
      data-testid="match-stats-preview"
      aria-label={t("stats.previewTitle")}
    >
      <div>
        <h2 className="text-subheading">{t("stats.previewTitle")}</h2>
        <p className="text-small text-subtle-foreground">
          {t("stats.previewSub", { home: home.team.name, away: away.team.name })}
        </p>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1.5">
        <span className="text-small text-muted-foreground" aria-hidden>
          {t("stats.scopeLabel")}
        </span>
        <Segmented<StatsScope>
          value={scope}
          onChange={setScope}
          label={t("stats.scopeLabel")}
          options={(["u5", "u10", "u20", "season"] as const).map((s) => ({
            value: s,
            label: t(`stats.scopeShort.${s}`),
          }))}
          testId="stats-preview-scope"
        />
      </div>
      <ChipGroup<View>
        label={t("stats.previewTitle")}
        value={view}
        onChange={setPicked}
        testId="stats-preview-views"
        className="relative lg:hidden max-sm:-mx-4 max-sm:flex-nowrap max-sm:overflow-x-auto max-sm:px-4 max-sm:py-1 max-sm:[scrollbar-width:none] max-sm:[&>button]:shrink-0"
        options={views.map((v) => ({ value: v, label: t(`stats.previewView.${v}`) }))}
      />
      <ul className="flex flex-wrap gap-x-4 gap-y-1 text-small font-semibold" aria-hidden>
        {[home, away].map((b, i) => (
          <li key={b.team.id} className="flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full" style={{ background: teamColor(i) }} />
            {b.team.name}
          </li>
        ))}
      </ul>
      <div className={CARD_COLUMNS}>
        <ChartCard title={r("readchart.compare.figuresTitle")} className={only("figures")}>
          <FigurePairs
            keys={CROSS_FIGURES}
            short
            sides={[
              { name: home.team.name, color: teamColor(0), figures: home.figures },
              { name: away.team.name, color: teamColor(1), figures: away.figures },
            ]}
          />
        </ChartCard>
        <ChartCard
          title={t("stats.previewTrends")}
          footer={t("stats.previewTrendsNote")}
          className={only("trends")}
        >
          <ul className="divide-y divide-border text-small">
            {CROSS_TRENDS.map((k) => {
              const rh = home.trends.items.find((x) => x.key === k);
              const ra = away.trends.items.find((x) => x.key === k);
              // the league hardly counts it: one match of eight is not what repeats (UX-559)
              if (
                !(rh && repeats(rh, home.record.matches)) &&
                !(ra && repeats(ra, away.record.matches))
              )
                return null;
              return (
                <li key={k} className="flex items-center justify-between gap-3 py-2">
                  <span className="min-w-0 text-foreground-soft">{t(`stats.trend.${k}`)}</span>
                  <span className="numeric flex shrink-0 gap-4 font-semibold">
                    {[
                      { b: home, row: rh, i: 0 },
                      { b: away, row: ra, i: 1 },
                    ].map(({ b, row, i }) => (
                      <span key={b.team.id} style={{ color: teamColor(i) }}>
                        <span className="sr-only">{b.team.name}: </span>
                        {row ? t("stats.previewOf", { hits: row.hits, n: row.n }) : "—"}
                      </span>
                    ))}
                  </span>
                </li>
              );
            })}
          </ul>
        </ChartCard>
        {intervals ? (
          <EvidenceChart
            {...common}
            title={r("readchart.intervals.title")}
            axes={r("readchart.intervals.axis")}
            reading={intervalsReading(chosen.team.name, intervals)}
            className={only("goals")}
            actions={
              <ChipChoice
                value={String(side) as "0" | "1"}
                onChange={(v) => setSide(v === "0" ? 0 : 1)}
                label={t("stats.intervalsTitle")}
                options={[
                  { value: "0", label: home.team.name },
                  { value: "1", label: away.team.name },
                ]}
              />
            }
          >
            <MirrorBins intervals={intervals} list={false} />
          </EvidenceChart>
        ) : null}
        {pulses.length ? (
          <EvidenceChart
            {...common}
            title={r("readchart.pulse.title")}
            axes={r("readchart.pulse.axis")}
            reading={together(pulseReadings)}
            className={only("goals")}
          >
            <PulseChart label={r("readchart.pulse.title")} series={pulses} />
          </EvidenceChart>
        ) : null}
        {sh && sa ? (
          <EvidenceChart
            {...common}
            title={r("readchart.survival.title")}
            axes={r("readchart.survival.axis")}
            reading={together([
              survivalReading(home.team.name, sh),
              survivalReading(away.team.name, sa),
            ])}
            className={only("first")}
          >
            <SurvivalCurve
              series={[
                { name: home.team.name, points: sh.points, color: teamColor(0) },
                { name: away.team.name, points: sa.points, color: teamColor(1) },
              ]}
            />
          </EvidenceChart>
        ) : null}
        {there.profile ? (
          <EvidenceChart
            {...common}
            title={r("readchart.compare.radarTitle")}
            axes={r("readchart.radar.axis")}
            reading={compareRadarReading(
              { name: home.team.name, axes: home.radar },
              { name: away.team.name, axes: away.radar },
              Math.min(home.record.matches, away.record.matches),
            )}
            footer={r("readchart.radar.how")}
            className={only("profile")}
          >
            <RadarBars
              sides={[
                { name: home.team.name, axes: home.radar, color: teamColor(0) },
                { name: away.team.name, axes: away.radar, color: teamColor(1) },
              ]}
            />
          </EvidenceChart>
        ) : null}
      </div>
      {entities[0] ? <StatsFooter entity={entities[0]} /> : null}
    </section>
  );
}
