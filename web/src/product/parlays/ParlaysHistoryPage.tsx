/**
 * «Parlays anteriores de PrediGol» (lámina L05; UX-513): the ones it built in the last days, read day by day from the daily board (there is
 * no history route of them yet), by day and a line each, with how they ended and their selections one tap away. The reader's own are in Mis
 * picks, and this page leads there: until UX-513 it repeated them whole. Nothing is computed beyond counting the statuses that come.
 */
import { useQueries } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { ChevronLeft, ChevronRight, Layers } from "lucide-react";
import { live } from "@/lib/api/v1/queries";
import { usePreviewParam } from "@/lib/auth/AuthProvider";
import type { ParlayRecord } from "@/lib/api/v1/types_records";
import { formatDateLong } from "@/lib/time";
import { EvaluationBadge } from "@/product/records/Badges";
import { ParlayLine } from "@/product/records/mine/ParlayLine";
import { parlayOutcome } from "@/product/records/model";
import { HISTORY_DAYS } from "@/product/records/parlayDays";
import { isSettled } from "@/product/records/ParlayRecordCard";
import { PAGE_TITLE_QUIET } from "@/product/shared/pageTitle";
import { Card, EmptyState, LoadingBlock } from "@/product/shared/States";
import { t } from "./parlayHistText";
import { parlayTitle } from "./parlayText";

/** The last `n` product days, newest first, as YYYY-MM-DD in the product's zone (America/Bogota). */
export function lastDays(n: number, now = Date.now()): string[] {
  const fmt = new Intl.DateTimeFormat("en-CA", { timeZone: "America/Bogota" });
  return Array.from({ length: n }, (_, i) => fmt.format(new Date(now - i * 864e5)));
}

export interface Entry {
  day: string;
  kind: "daily" | "multiday";
  parlay: ParlayRecord;
  evaluation: boolean;
}

export function ourEntries(
  boards: ReadonlyArray<{
    day: string;
    data?:
      | undefined
      | {
          daily_parlay: ParlayRecord | null;
          multiday_parlay?: ParlayRecord | null;
          evaluation_mode: boolean;
        };
  }>,
): Entry[] {
  const seen = new Set<number>();
  const out: Entry[] = [];
  for (const b of boards) {
    if (!b.data) continue;
    for (const [kind, p] of [
      ["daily", b.data.daily_parlay],
      ["multiday", b.data.multiday_parlay ?? null],
    ] as const) {
      if (!p || p.legs.length === 0 || seen.has(p.id)) continue;
      seen.add(p.id);
      out.push({ day: b.day, kind, parlay: p, evaluation: b.data.evaluation_mode });
    }
  }
  return out;
}

export function EntriesView({ entries }: { entries: readonly Entry[] }) {
  const settled = entries.filter((e) => isSettled(e.parlay.status)).length;
  const won = entries.filter((e) => ["WON", "PARTIAL_VOID"].includes(e.parlay.status)).length;
  const open = entries.length - settled;
  if (entries.length === 0)
    return (
      <Card>
        <EmptyState
          compact
          icon={<Layers aria-hidden className="h-5 w-5" />}
          title={t("parlayhist.none")}
          body={t("parlayhist.noneBody")}
        />
      </Card>
    );
  return (
    <div className="space-y-4" data-testid="parlays-history-ours">
      <p className="numeric font-display text-lg font-bold" data-testid="parlays-history-summary">
        {[
          settled > 0 ? t("parlayhist.summary", { count: settled, settled, won }) : null,
          open > 0 ? t("parlayhist.open", { count: open }) : null,
        ]
          .filter(Boolean)
          .join(" · ")}
      </p>
      {[...new Set(entries.map((e) => e.day))].map((day) => (
        <section key={day} className="space-y-2" data-testid="parlays-history-day">
          <h2 className="text-overline text-subtle-foreground">
            {formatDateLong(`${day}T12:00:00-05:00`)}
          </h2>
          <Card className="divide-y divide-border/70 overflow-hidden">
            {entries
              .filter((e) => e.day === day)
              .map((e) => (
                <div key={e.parlay.id}>
                  {e.evaluation ? (
                    <div className="px-4 pt-3 sm:px-5">
                      <EvaluationBadge />
                    </div>
                  ) : null}
                  <ParlayLine
                    name={parlayTitle(e.kind)}
                    outcome={parlayOutcome(e.parlay.status, e.parlay.progress)}
                    parlay={e.parlay}
                    testId={`parlay-record-${e.kind}`}
                  />
                </div>
              ))}
          </Card>
        </section>
      ))}
    </div>
  );
}

export function ParlaysHistoryPage() {
  const preview = usePreviewParam();
  const days = lastDays(HISTORY_DAYS);
  const qs = useQueries({ queries: days.map((d) => live.daily(preview, d)) });
  const entries = ourEntries(days.map((day, i) => ({ day, data: qs[i]?.data?.data })));
  return (
    <div className="mx-auto w-full max-w-3xl space-y-5" data-testid="parlays-history">
      <Link
        to="/parlays"
        className="tap-y relative inline-flex items-center gap-1 text-sm font-medium text-muted-foreground hover:text-foreground"
      >
        <ChevronLeft aria-hidden className="h-4 w-4" />
        {t("parlayhist.back")}
      </Link>
      <div>
        <h1 className={PAGE_TITLE_QUIET}>{t("parlayhist.title")}</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          {t("parlayhist.days", { count: HISTORY_DAYS })}
        </p>
      </div>
      {/* a day that could not be read is left out; while one is on its way, what is here is not all */}
      {qs.some((q) => q.isPending) && entries.length === 0 ? (
        <LoadingBlock className="h-48 rounded-xl" />
      ) : (
        <EntriesView entries={entries} />
      )}
      <Link
        to="/my-picks"
        className="inline-flex min-h-11 items-center gap-1 text-sm font-semibold text-primary hover:underline focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
        data-testid="parlays-history-mine"
      >
        {t("parlayhist.mine")}
        <ChevronRight aria-hidden className="h-4 w-4" />
      </Link>
    </div>
  );
}
