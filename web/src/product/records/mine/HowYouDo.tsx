/**
 * «Cómo vas» (Mis picks, UX-512): of the parlays and the picks of the reader that are over in the days chosen, how many he won and - from
 * the sample the plan asks (25 settled; plan UX, B5, section 30) - his units, the hit rate and the return with how far luck alone can move
 * it; one tap away, the two charts day by day and the picks by kind of bet, league and odds. PrediGol's own of the same days go in a line
 * under them: until UX-512 they were two of four cards, and a reader without a pick saw three of them at zero. Every count is the server's
 * (GET /me/history, and GET /me/picks/summary over the same days).
 */
import { useEffect, useMemo, useState } from "react";
import { Link } from "@tanstack/react-router";
import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { ChevronDown, ChevronRight } from "lucide-react";
import { Loading } from "@/components/system/Loading";
import { GlossaryTerm } from "@/components/system/GlossaryTerm";
import { Segmented } from "@/components/ui/segmented";
import { live } from "@/lib/api/v1/queries";
import type { History, HistoryGroup, HistoryPeriod } from "@/lib/api/v1/types_records";
import { usePreviewParam } from "@/lib/auth/AuthProvider";
import { t } from "@/lib/i18n";
import { fmtInt, formatOdds, fmtPct, fmtSignedPct, toNumber } from "@/lib/i18n/format";
import { onDemand } from "@/lib/onDemand";
import { shiftDay, todayKey } from "@/lib/time";
import { cn } from "@/lib/utils";
import { SECTION_TITLE } from "@/product/shared/pageTitle";
import { useReducedMotion } from "@/product/shared/motion";
import { Card, ErrorState, LoadingBlock, SkeletonBlock } from "@/product/shared/States";
import { EvaluationBadge } from "../Badges";
import { PicksDetail, PicksDetailFold } from "../PicksSummary";
import { fromParlays, fromPicks, recap, within } from "../recapData";
import { CONCLUSIVE, MIN_SAMPLE, sampleLine } from "../sample";
import { fmtUnitsLong } from "../units";

/** The charts' place while they come (UX-364). */
function ChartsOutline() {
  return (
    <Loading className="grid gap-3">
      <SkeletonBlock className="h-64" />
      <SkeletonBlock className="h-64" />
    </Loading>
  );
}

const RecapCharts = onDemand(
  () => import("../RecapCharts").then((m) => m.RecapCharts),
  <ChartsOutline />,
);

type Kind = "parlays" | "picks";
const KINDS: readonly Kind[] = ["parlays", "picks"];
const PERIODS = ["7d", "30d", "all"] as const satisfies readonly HistoryPeriod[];
type Period = (typeof PERIODS)[number];
const DAYS: Record<Period, number | null> = { "7d": 7, "30d": 30, all: null };

const over = (g: HistoryGroup) => g.total - g.pending;

/**
 * The charts read every record of the account, page after page - the largest pages the API serves -, and only when the reader opens them:
 * a figure over part of the records would not be his (plan UX, A1, defect F53).
 */
function DayByDay({ kind, days }: { kind: Kind; days: number | null }) {
  const picks = useInfiniteQuery({ ...live.myPicksPages(500), enabled: kind === "picks" });
  const parlays = useInfiniteQuery({ ...live.myParlaysPages(200), enabled: kind === "parlays" });
  const q = kind === "picks" ? picks : parlays;
  const { hasNextPage, isFetchingNextPage, isError, fetchNextPage } = q;
  useEffect(() => {
    if (hasNextPage && !isFetchingNextPage && !isError) void fetchNextPage();
  }, [hasNextPage, isFetchingNextPage, isError, fetchNextPage]);
  const records = useMemo(
    () =>
      kind === "picks"
        ? fromPicks(picks.data?.pages.flatMap((p) => p.data) ?? [])
        : fromParlays(parlays.data?.pages.flatMap((p) => p.data) ?? []),
    [kind, picks.data, parlays.data],
  );
  const r = useMemo(() => recap(within(records, days)), [records, days]);
  const reduced = useReducedMotion();
  if (isError) return <ErrorState error={q.error} onRetry={() => void q.refetch()} />;
  if (q.isPending || hasNextPage) return <ChartsOutline />;
  return (
    <div className="space-y-3">
      {r.avgOdds !== null ? (
        <p className="text-caption text-muted-foreground" data-testid="recap-odds">
          {t("records.mine.how.avgOdds", { odds: formatOdds(r.avgOdds) })}
          {r.avgOddsWon !== null
            ? ` ${t("records.mine.how.avgOddsWon", { odds: formatOdds(r.avgOddsWon) })}`
            : ""}
        </p>
      ) : null}
      <RecapCharts r={r} animate={!reduced} />
    </div>
  );
}

function Group({
  kind,
  g,
  period,
  min,
  conclusive,
}: {
  kind: Kind;
  g: HistoryGroup;
  period: Period;
  /** Settled records from which the figures are shown, and from which they allow a conclusion. */
  min: number;
  conclusive: number;
}) {
  const [open, setOpen] = useState(false);
  const name = `my_${kind}`;
  const decided = g.won + g.lost;
  const back = g.push + g.void;
  const staked = Number(g.staked_units);
  const roi = toNumber(g.roi);
  const profit = toNumber(g.profit_units);
  return (
    <div className="space-y-2 border-t border-border/60 pt-4" data-testid={`history-${name}`}>
      <h3 className="text-label text-muted-foreground">{t(`records.mine.how.${kind}`)}</h3>
      <p className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-0.5">
        <span
          className="numeric font-display text-xl font-bold leading-tight"
          data-testid={`history-${name}-record`}
        >
          {t("records.mine.how.won", {
            won: fmtInt(g.won),
            count: decided,
            total: fmtInt(decided),
          })}
        </span>
        {profit === null ? null : (
          <span
            className={cn(
              "numeric whitespace-nowrap font-semibold",
              profit > 0 ? "text-positive" : profit < 0 ? "text-negative" : "text-muted-foreground",
            )}
            data-testid={`history-${name}-profit`}
          >
            {fmtUnitsLong(profit)}
          </span>
        )}
      </p>
      {decided > 0 ? (
        <span aria-hidden className="flex h-1.5 gap-0.5 overflow-hidden rounded-full">
          {g.won > 0 ? <span className="bg-positive" style={{ flex: g.won }} /> : null}
          {g.lost > 0 ? <span className="bg-negative/70" style={{ flex: g.lost }} /> : null}
        </span>
      ) : null}
      {roi === null && back === 0 ? null : (
        <p className="numeric text-caption text-muted-foreground">
          {[
            roi === null ? null : t("records.mine.how.hit", { pct: fmtPct(g.hit_rate, 0) }),
            back > 0 ? t("records.mine.how.back", { count: back }) : null,
          ]
            .filter(Boolean)
            .join(" · ")}
          {roi === null ? null : (
            <>
              {" · "}
              <span className="whitespace-nowrap">
                <GlossaryTerm term="roi">{t("records.mine.how.roi")}</GlossaryTerm>{" "}
                <b
                  className={roi > 0 ? "text-positive" : roi < 0 ? "text-negative" : undefined}
                  data-testid={`history-${name}-roi`}
                >
                  {fmtSignedPct(roi, 1)}
                </b>
              </span>
            </>
          )}
        </p>
      )}
      {staked > 0 ? (
        <p
          className="text-caption text-subtle-foreground"
          data-testid={`history-${name}-roi-sample`}
        >
          {sampleLine({ n: staked, margin: g.margin ?? null, min, conclusive })}
          {kind === "parlays" && g.lost > g.won ? ` ${t("records.mine.how.losing")}` : ""}
        </p>
      ) : null}
      {staked >= min ? (
        <details
          className="group/d"
          onToggle={(e) => setOpen((e.currentTarget as HTMLDetailsElement).open)}
          data-testid={`history-${name}-days`}
        >
          <summary className="inline-flex min-h-11 cursor-pointer list-none items-center gap-1 text-sm font-semibold text-primary focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring [&::-webkit-details-marker]:hidden">
            {t("records.mine.how.days")}
            <ChevronDown
              aria-hidden
              className="h-4 w-4 transition-transform group-open/d:rotate-180"
            />
          </summary>
          {open ? (
            <div className="pt-1">
              <DayByDay key={period} kind={kind} days={DAYS[period]} />
            </div>
          ) : null}
        </details>
      ) : null}
      {kind === "picks" ? <ByKind key={period} days={DAYS[period]} /> : null}
    </div>
  );
}

/** The picks of the same days by kind of bet, league and odds, asked for once the reader opens it. */
function ByKind({ days }: { days: number | null }) {
  const [open, setOpen] = useState(false);
  const until = todayKey();
  const q = useQuery({
    ...live.myPicksSummary(days === null ? {} : { since: shiftDay(until, -(days - 1)), until }),
    enabled: open,
  });
  return (
    <PicksDetailFold onOpen={setOpen}>
      {q.data ? (
        <PicksDetail s={q.data.data} />
      ) : q.isError ? (
        <ErrorState error={q.error} onRetry={() => void q.refetch()} />
      ) : (
        <LoadingBlock className="h-40" />
      )}
    </PicksDetailFold>
  );
}

/** PrediGol's own picks and parlays of the same days, in a line; nothing when none is over. */
function Ours({ groups, all }: { groups: History["groups"]; all: boolean }) {
  const parts = KINDS.map((kind) => {
    const g = groups[`predigol_${kind}`];
    const decided = g.won + g.lost;
    return decided > 0
      ? t(`records.mine.how.ours.${kind}`, { won: fmtInt(g.won), total: fmtInt(decided) })
      : null;
  }).filter(Boolean);
  return (
    <div className="border-t border-border/60 pt-2 text-caption text-muted-foreground">
      {parts.length > 0 ? (
        <p data-testid="history-ours">
          {t(all ? "records.mine.how.ours.sinceStart" : "records.mine.how.ours.sameDays")}{" "}
          <span className="numeric">{parts.join(" · ")}</span>
        </p>
      ) : null}
      <Link
        to="/transparency"
        className="inline-flex min-h-11 items-center gap-1 text-sm font-semibold text-primary hover:underline focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
      >
        {t("records.mine.how.ours.see")}
        <ChevronRight aria-hidden className="h-4 w-4" />
      </Link>
    </div>
  );
}

export function HowYouDoView({
  history,
  period,
  only,
}: {
  history: History;
  period: Period;
  only?: "parlays" | undefined;
}) {
  const mine = KINDS.filter((k) => !only || k === only).filter(
    (k) => over(history.groups[`my_${k}`]) > 0,
  );
  return (
    <div className="space-y-4">
      {mine.map((k) => (
        <Group
          key={k}
          kind={k}
          g={history.groups[`my_${k}`]}
          period={period}
          min={history.min_sample ?? MIN_SAMPLE}
          conclusive={history.conclusive ?? CONCLUSIVE}
        />
      ))}
      {mine.length === 0 ? (
        <p
          className="border-t border-border/60 pt-4 text-sm text-muted-foreground"
          data-testid="history-empty"
        >
          {t("records.mine.how.none")}
        </p>
      ) : (
        <p className="text-caption text-subtle-foreground">
          <GlossaryTerm term="units">{t("records.unitsLink")}</GlossaryTerm>{" "}
          {t("records.mine.how.noMoney")}
        </p>
      )}
      {only ? null : <Ours groups={history.groups} all={period === "all"} />}
    </div>
  );
}

export function HowYouDo({ only }: { only?: "parlays" | undefined }) {
  const preview = usePreviewParam();
  const [period, setPeriod] = useState<Period>("30d");
  const q = useQuery(live.history(period, preview));
  const history = q.data?.data;
  return (
    <section
      className="space-y-3"
      aria-labelledby="mine-how-title"
      data-testid="my-results"
      data-guide="mine-results"
    >
      {/* level with «Por jugar» beside it, which carries a button */}
      <h2 id="mine-how-title" className={cn(SECTION_TITLE, "lg:flex lg:min-h-9 lg:items-center")}>
        {t("records.mine.how.title")}
      </h2>
      <Card className="space-y-4 p-4 sm:p-5">
        <Segmented<Period>
          label={t("records.mine.how.periods")}
          value={period}
          options={PERIODS.map((p) => ({ value: p, label: t(`records.mine.how.period.${p}`) }))}
          onChange={setPeriod}
          testId="history-period"
          full
        />
        {history?.evaluation_mode ? <EvaluationBadge /> : null}
        {q.isError ? (
          <ErrorState error={q.error} onRetry={() => void q.refetch()} />
        ) : history ? (
          <div className={cn("transition-opacity", q.isFetching && "opacity-80")}>
            <HowYouDoView history={history} period={period} only={only} />
          </div>
        ) : (
          <LoadingBlock className="h-40" />
        )}
      </Card>
    </section>
  );
}
