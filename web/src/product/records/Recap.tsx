/**
 * "Tu recapitulación" (REVIEW PREDIGOL, point 19): the user's own settled picks - or parlays - over time: how many, how
 * they went, the average odds, and - from the sample the plan asks (plan UX, B5, section 30: «con menos de 25 liquidados
 * solo se muestran los conteos») - the hit rate, the units, the return with its margin and the two charts of units, day by
 * day. No streaks (section 30: «rachas que inviten a apostar», never); the breakdown by kind of bet, league and odds
 * range is the server's, under the filter of «Picks guardados» (PicksSummary). Figures count up and charts draw in;
 * nothing moves with reduced motion. One unit per record, at the profit each was settled at: PrediGol handles no money.
 * The two charts are in RecapCharts.tsx: they come only when there are enough records to draw them (UX-364).
 */
import { useEffect, useMemo, useState, type ReactNode } from "react";
import { useInfiniteQuery } from "@tanstack/react-query";
import { BarChart3 } from "lucide-react";
import { Loading } from "@/components/system/Loading";
import { cn } from "@/lib/utils";
import { t } from "@/lib/i18n";
import { DASH, fmtInt, formatOdds, fmtPct } from "@/lib/i18n/format";
import { live } from "@/lib/api/v1/queries";
import { onDemand } from "@/lib/onDemand";
import { GlossaryTerm } from "@/components/system/GlossaryTerm";
import { Card, ErrorState, SectionHeader, SkeletonBlock } from "@/product/shared/States";
import { useReducedMotion } from "@/product/shared/motion";
import { ChipGroup } from "@/product/picks/Controls";
import { fromParlays, fromPicks, recap, within, type Recap as RecapData } from "./recapData";
import { fmtUnits } from "./units";
import { MIN_SAMPLE, enough, marginOf, sampleLine } from "./sample";

/** The charts' place while they come (UX-364): the outline this block already draws while it reads the records. */
function ChartsOutline() {
  return (
    <Loading className="grid gap-3 lg:grid-cols-2">
      <SkeletonBlock className="h-64" />
      <SkeletonBlock className="h-64" />
    </Loading>
  );
}

const RecapCharts = onDemand(
  () => import("./RecapCharts").then((m) => m.RecapCharts),
  <ChartsOutline />,
);

type Scope = "picks" | "parlays";
const PERIODS: readonly number[] = [30, 90, 0];
const units = (n: number) => fmtUnits(Math.round(n * 100) / 100);

function Counted({ value, format }: { value: number | null; format: (n: number) => string }) {
  return <>{value === null ? DASH : format(value)}</>;
}

function tone(n: number | null): string | undefined {
  if (n === null || n === 0) return undefined;
  return n > 0 ? "text-positive" : "text-negative";
}

function Big({
  label,
  value,
  tone,
  testId,
}: {
  label: ReactNode;
  value: ReactNode;
  tone?: string | undefined;
  testId: string;
}) {
  return (
    <div className="min-w-0">
      <div
        className={cn("numeric font-display text-[1.75rem] font-extrabold leading-none", tone)}
        data-testid={`recap-kpi-${testId}`}
      >
        {value}
      </div>
      <div className="mt-1.5 text-caption text-muted-foreground">{label}</div>
    </div>
  );
}

/** Lámina K06: one card, the three figures large, the record and the average price under them. */
function Kpis({ r }: { r: RecapData }) {
  const shown = enough(r.staked);
  return (
    <div className="card-surface rounded-xl p-4 sm:p-5" data-testid="recap-kpis">
      <div className="grid grid-cols-3 gap-3">
        <Big
          label={<GlossaryTerm term="settlement">{t("records.recap.kpi.settled")}</GlossaryTerm>}
          testId="settled"
          value={<Counted value={r.settled} format={(n) => fmtInt(Math.round(n))} />}
        />
        <Big
          label={t("records.recap.kpi.hitRate")}
          testId="hit-rate"
          value={<Counted value={shown ? r.hitRate : null} format={(n) => fmtPct(n, 0)} />}
        />
        <Big
          label={t("records.recap.kpi.profit")}
          testId="profit"
          value={<Counted value={shown ? r.profit : null} format={units} />}
          tone={shown ? tone(r.profit) : undefined}
        />
      </div>
      <div className="mt-3 flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 text-caption text-muted-foreground">
        <span>{t("records.recap.kpi.record", { won: r.wins, lost: r.losses, void: r.voids })}</span>
        {/* gap-y: the two words with a definition are 24 px apart for a finger (WCAG 2.5.8) */}
        <span className="inline-flex flex-wrap items-baseline gap-x-1.5 gap-y-2">
          <GlossaryTerm term="roi">{t("records.recap.kpi.roi")}</GlossaryTerm>
          <b className={cn("numeric", shown ? tone(r.roi) : undefined)} data-testid="recap-kpi-roi">
            <Counted value={shown ? r.roi : null} format={(n) => fmtPct(n, 1)} />
          </b>
          {/* The sample on a line of its own: in parentheses beside the ROI, a long sentence broke on a phone into «(», the
              sentence and «)» on three lines (Mis picks at 390, 6-dic). */}
          {r.staked > 0 ? (
            <span data-testid="recap-roi-sample" className="w-full text-subtle-foreground">
              <GlossaryTerm term="sample">
                {sampleLine({ n: r.staked, margin: shown ? marginOf(r.staked) : null })}
              </GlossaryTerm>
            </span>
          ) : null}
        </span>
        <span data-testid="recap-kpi-avg-odds">
          {t("records.recap.kpi.avgOdds")}{" "}
          <b className="numeric text-foreground">
            <Counted value={r.avgOdds} format={(n) => formatOdds(n)} />
          </b>
        </span>
      </div>
      {shown ? null : <SampleProgress staked={r.staked} />}
    </div>
  );
}

/**
 * Lámina K06: under the figures, how far the sample is from the charts - «Las gráficas aparecen con 25 liquidados · 16 de
 * 25», a bar and why (plan UX, B5: with fewer, only the counts).
 */
function SampleProgress({ staked }: { staked: number }) {
  const share = Math.max(0, Math.min(1, staked / MIN_SAMPLE));
  return (
    <div className="mt-4 border-t border-border pt-3" data-testid="recap-sample-note">
      <p className="flex items-baseline justify-between gap-3 text-[0.8125rem]">
        <span className="font-semibold">
          {t("records.recap.chartsFrom", { min: fmtInt(MIN_SAMPLE) })}
        </span>
        <span className="numeric shrink-0 text-muted-foreground">
          {t("records.recap.ofMin", { n: fmtInt(staked), min: fmtInt(MIN_SAMPLE) })}
        </span>
      </p>
      <div
        className="mt-2 h-1.5 overflow-hidden rounded-full bg-elevated"
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={MIN_SAMPLE}
        aria-valuenow={Math.min(staked, MIN_SAMPLE)}
        aria-label={t("records.recap.chartsFrom", { min: fmtInt(MIN_SAMPLE) })}
      >
        <div className="h-full rounded-full bg-primary" style={{ width: `${share * 100}%` }} />
      </div>
      <p className="mt-2 text-caption text-muted-foreground">{t("records.recap.whySample")}</p>
    </div>
  );
}

/**
 * The recap reads every record, page after page - the largest pages the API serves, 500 picks or 200 parlays (plan
 * UX, A1, defect F53: it read the first 500 picks and the first 200 parlays and added those up as if they were all).
 * Until the last page is in, it says how many it has read of how many there are, and shows no figure: a figure over
 * part of the records would not be the user's.
 */
const PICKS_PAGE = 500;
const PARLAYS_PAGE = 200;

function loadedOf(pages: ReadonlyArray<{ data: readonly unknown[] }> | undefined): number {
  return pages?.reduce((n, p) => n + p.data.length, 0) ?? 0;
}

export function Recap() {
  const picks = useInfiniteQuery(live.myPicksPages(PICKS_PAGE));
  const parlays = useInfiniteQuery(live.myParlaysPages(PARLAYS_PAGE));
  const [scope, setScope] = useState<Scope>("picks");
  const [period, setPeriod] = useState<number>(30);
  const reduced = useReducedMotion();
  const query = scope === "picks" ? picks : parlays;
  const { hasNextPage, isFetchingNextPage, isError, fetchNextPage } = query;
  useEffect(() => {
    if (hasNextPage && !isFetchingNextPage && !isError) void fetchNextPage();
  }, [hasNextPage, isFetchingNextPage, isError, fetchNextPage]);
  const loaded = loadedOf(query.data?.pages);
  const total = query.data?.pages[0]?.meta.total ?? loaded;
  const records = useMemo(
    () =>
      scope === "picks"
        ? fromPicks(picks.data?.pages.flatMap((p) => p.data) ?? [])
        : fromParlays(parlays.data?.pages.flatMap((p) => p.data) ?? []),
    [scope, picks.data, parlays.data],
  );
  const r = useMemo(() => recap(within(records, period || null)), [records, period]);
  const animate = !reduced;

  let body: ReactNode;
  if (query.isPending) {
    body = <ChartsOutline />;
  } else if (query.isError) {
    body = (
      <Card>
        <ErrorState error={query.error} onRetry={() => void query.refetch()} />
      </Card>
    );
  } else if (hasNextPage) {
    body = (
      <div className="space-y-3" data-testid="recap-loading">
        <p className="numeric text-caption text-muted-foreground" role="status">
          {t("records.recap.loading", { loaded: fmtInt(loaded), total: fmtInt(total) })}
        </p>
        <ChartsOutline />
      </div>
    );
  } else if (r.settled === 0) {
    body = (
      <p
        className="rounded-xl border border-border bg-card px-4 py-4 text-sm text-muted-foreground"
        data-testid="recap-empty"
      >
        {t(scope === "picks" ? "records.recap.emptyPicks" : "records.recap.emptyParlays")}
      </p>
    );
  } else {
    // A new scope or period draws everything again.
    const key = `${scope}|${period}`;
    body = (
      <div key={key} className="space-y-3">
        <Kpis r={r} />
        {enough(r.staked) ? <RecapCharts r={r} animate={animate} /> : null}
        <p className="text-caption text-subtle-foreground">
          {t("records.recap.note")}{" "}
          <GlossaryTerm term="units">{t("records.unitsLink")}</GlossaryTerm>
        </p>
      </div>
    );
  }

  return (
    <section className="space-y-3" data-testid="my-recap">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <SectionHeader
          title={t("records.recap.title")}
          subtitle={t("records.recap.subtitle")}
          icon={<BarChart3 aria-hidden className="h-4 w-4 text-primary" />}
        />
        <div className="flex flex-wrap items-center gap-2">
          <ChipGroup
            label={t("records.recap.scope")}
            value={scope}
            options={[
              { value: "picks" as Scope, label: t("records.recap.scopePicks") },
              { value: "parlays" as Scope, label: t("records.recap.scopeParlays") },
            ]}
            onChange={setScope}
            testId="recap-scope"
          />
          <ChipGroup
            label={t("records.recap.period")}
            value={period}
            options={PERIODS.map((p) => ({
              value: p,
              label: p ? t("records.recap.days", { count: p }) : t("records.recap.all"),
            }))}
            onChange={setPeriod}
            testId="recap-period"
          />
        </div>
      </div>
      {body}
    </section>
  );
}
