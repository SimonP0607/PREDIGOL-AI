/**
 * «Historial de parlays» (lámina L05): «Mis parlays» - the reader's own, as Mis picks keeps them - and «De PrediGol» - the parlays
 * PrediGol built in the last days, read day by day from the daily board (there is no history route of PrediGol's parlays yet),
 * grouped by day with their result. Nothing is computed beyond counting the statuses that come.
 */
import { useState } from "react";
import { useQueries } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { ChevronLeft } from "lucide-react";
import { live } from "@/lib/api/v1/queries";
import { usePreviewParam } from "@/lib/auth/AuthProvider";
import type { ParlayRecord } from "@/lib/api/v1/types_records";
import { formatDateLong } from "@/lib/time";
import { Segmented } from "@/components/ui/segmented";
import { ParlayRecordCard } from "@/product/records/ParlayRecordCard";
import { MyParlays } from "@/product/records/MyPicksPage";
import { PAGE_TITLE_QUIET } from "@/product/shared/pageTitle";
import { EmptyState, LoadingBlock } from "@/product/shared/States";
import { t } from "./parlayHistText";

const DAYS = 7;
type Who = "mine" | "ours";
type Filter = "all" | "pending" | "settled";

const SETTLED = new Set(["WON", "LOST", "VOID", "PARTIAL_VOID"]);

/** The last `n` product days, newest first, as YYYY-MM-DD in the product's zone (America/Bogota). */
export function lastDays(n: number, now = Date.now()): string[] {
  const fmt = new Intl.DateTimeFormat("en-CA", { timeZone: "America/Bogota" });
  return Array.from({ length: n }, (_, i) => fmt.format(new Date(now - i * 864e5)));
}

interface Entry {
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

function Ours() {
  const preview = usePreviewParam();
  const days = lastDays(DAYS);
  const qs = useQueries({ queries: days.map((d) => live.daily(preview, d)) });
  const [filter, setFilter] = useState<Filter>("all");
  const pending = qs.some((q) => q.isPending);
  const entries = ourEntries(days.map((day, i) => ({ day, data: qs[i]?.data?.data })));
  const settled = entries.filter((e) => SETTLED.has(e.parlay.status));
  const won = entries.filter((e) => e.parlay.status === "WON").length;
  const shown = entries.filter((e) =>
    filter === "all"
      ? true
      : filter === "settled"
        ? SETTLED.has(e.parlay.status)
        : !SETTLED.has(e.parlay.status),
  );
  return (
    <div className="space-y-4" data-testid="parlays-history-ours">
      <Segmented
        label={t("parlayhist.title")}
        value={filter}
        onChange={setFilter}
        options={[
          { value: "all", label: `${t("parlayhist.all")} · ${entries.length}` },
          {
            value: "pending",
            label: `${t("parlayhist.pending")} · ${entries.length - settled.length}`,
          },
          { value: "settled", label: `${t("parlayhist.settled")} · ${settled.length}` },
        ]}
        testId="parlays-history-filter"
        className="max-[339px]:flex max-[339px]:flex-wrap max-[339px]:rounded-2xl"
      />
      <div className="card-surface rounded-xl p-4">
        <p className="text-caption text-muted-foreground">
          {t("parlayhist.days", { count: DAYS })}
        </p>
        <p className="numeric mt-1 font-display text-lg font-bold">
          {t("parlayhist.summary", { settled: settled.length, won })}
        </p>
      </div>
      {pending && entries.length === 0 ? (
        <LoadingBlock className="h-48 rounded-xl" />
      ) : shown.length === 0 ? (
        <EmptyState
          title={t(entries.length === 0 ? "parlayhist.none" : "parlayhist.none_filter")}
        />
      ) : (
        <div className="space-y-5">
          {[...new Set(shown.map((e) => e.day))].map((day) => (
            <section key={day} className="space-y-2" data-testid="parlays-history-day">
              <h2 className="text-overline text-muted-foreground">
                {formatDateLong(`${day}T12:00:00-05:00`)}
              </h2>
              {shown
                .filter((e) => e.day === day)
                .map((e) => (
                  <ParlayRecordCard
                    key={e.parlay.id}
                    kind={e.kind}
                    parlay={e.parlay}
                    evaluation={e.evaluation}
                    variant="compact"
                  />
                ))}
            </section>
          ))}
        </div>
      )}
    </div>
  );
}

export function ParlaysHistoryPage() {
  const [who, setWho] = useState<Who>("mine");
  return (
    <div className="mx-auto w-full max-w-3xl space-y-5" data-testid="parlays-history">
      <Link
        to="/parlays"
        className="tap-y relative inline-flex items-center gap-1 text-sm font-medium text-muted-foreground hover:text-foreground"
      >
        <ChevronLeft aria-hidden className="h-4 w-4" />
        {t("parlayhist.back")}
      </Link>
      <h1 className={PAGE_TITLE_QUIET}>{t("parlayhist.title")}</h1>
      <Segmented
        label={t("parlayhist.title")}
        value={who}
        onChange={setWho}
        size="lg"
        full
        options={[
          { value: "mine", label: t("parlayhist.mine") },
          { value: "ours", label: t("parlayhist.ours") },
        ]}
        testId="parlays-history-who"
      />
      {who === "mine" ? <MyParlays /> : <Ours />}
    </div>
  );
}
