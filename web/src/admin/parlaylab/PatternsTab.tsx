/**
 * PATRONES: the pre-registered hypotheses of the laboratory against what the latest daily report measured. The unit is the independent
 * group, the p-value is shown beside the one adjusted for comparing many, the number of comparisons is always on the page, and a rung
 * never reads as a result: «sustentada» describes the sample and changes nothing by itself. Never sorted by effect.
 */
import { StatusBadge } from "@/components/primitives/StatusBadge";
import { WarningBanner } from "@/components/primitives/Panel";
import { useLiveQuery } from "@/components/system/dataSourcesContext";
import { live } from "@/lib/api/v1/queries";
import { DASH, localFixed } from "@/lib/i18n/format";
import { formatDateTime } from "@/lib/time";
import { Fact, Note } from "@/live/AiBits";
import type { LabHypothesisResult } from "@/lib/api/v1/types_parlaylab";
import { LabPanel, LabQuery } from "./LabShell";
import { SampleCard } from "./SampleCard";
import { t } from "./labText";
import { DEFAULT_MIN_SETTLED, rungName } from "./labFormat";

const num = (v: number | null, digits = 4) => (v === null ? DASH : localFixed(v, digits));
const interval = (ci: [number, number] | null) =>
  ci ? `${localFixed(ci[0], 3)} – ${localFixed(ci[1], 3)}` : DASH;

function Hypothesis({ h }: { h: LabHypothesisResult }) {
  return (
    <article
      className="min-w-0 space-y-2 rounded-md border border-border bg-card p-3"
      data-testid="lab-hypothesis"
    >
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="text-sm font-semibold">{h.title}</h3>
        <StatusBadge tone="neutral">{rungName(h.rung)}</StatusBadge>
      </div>
      <p className="text-xs text-muted-foreground">{h.statement}</p>
      <div>
        <Fact label={t("parlaylab.patterns.metric")} value={h.metric} />
        <Fact
          label={t("parlaylab.patterns.direction")}
          value={
            h.direction === "less" || h.direction === "greater" || h.direction === "different"
              ? t(`parlaylab.patterns.dir.${h.direction}`)
              : h.direction
          }
        />
        <Fact
          label={t("parlaylab.patterns.groupN", { n: h.n_group, c: h.clusters_group })}
          value={num(h.mean_group)}
        />
        <Fact
          label={t("parlaylab.patterns.baseN", { n: h.n_baseline, c: h.clusters_baseline })}
          value={num(h.mean_baseline)}
        />
        <Fact label={t("parlaylab.patterns.diff")} value={num(h.difference)} />
        <Fact label={t("parlaylab.patterns.ci")} value={interval(h.ci95)} />
        <Fact label={t("parlaylab.patterns.p")} value={num(h.p_value)} />
        <Fact label={t("parlaylab.patterns.q")} value={num(h.q_value)} />
        <Fact
          label={t("parlaylab.patterns.observed")}
          value={
            h.matches_expected_direction === null
              ? t("parlaylab.patterns.none")
              : h.matches_expected_direction
                ? t("parlaylab.patterns.matches")
                : t("parlaylab.patterns.contradicts")
          }
        />
      </div>
      {h.reason ? (
        <Note>{t("parlaylab.patterns.reason", { reason: h.reason.replaceAll("_", " ") })}</Note>
      ) : null}
      <Note>
        {t("parlaylab.patterns.registered", {
          when: `${formatDateTime(h.registered_at, "UTC")} UTC`,
        })}
      </Note>
    </article>
  );
}

export function PatternsTab() {
  const q = useLiveQuery(live.parlayLabPatterns);
  const summary = useLiveQuery(live.parlayLabSummary);
  return (
    <LabPanel
      title={t("parlaylab.patterns.title")}
      subtitle={t("parlaylab.patterns.hint")}
      testId="lab-patterns"
    >
      <LabQuery query={q} skeleton="h-64" emptyWhen={(d) => !d || d.available === false}>
        {(d) => {
          const list = d.hypotheses ?? [];
          const min = summary.data?.data.sample_minimum ?? DEFAULT_MIN_SETTLED;
          return (
            <div className="space-y-4">
              <WarningBanner tone="info">
                {d.caution ?? t("parlaylab.patterns.caution")}
              </WarningBanner>
              <SampleCard
                sample={d.sample}
                min={min}
                settled={summary.data?.data.totals?.settled ?? 0}
              />
              {d.latest_report ? (
                <p className="text-caption text-subtle-foreground">
                  {t("parlaylab.patterns.latest", { day: d.latest_report.day })} ·{" "}
                  {t("parlaylab.patterns.comparisons", { count: list.length })}
                </p>
              ) : (
                <Note>{t("parlaylab.patterns.noReport")}</Note>
              )}
              {d.by_rung ? (
                <div
                  role="group"
                  className="flex flex-wrap gap-1.5"
                  aria-label={t("parlaylab.patterns.rungs")}
                >
                  {Object.entries(d.by_rung).map(([rung, n]) => (
                    <StatusBadge key={rung} tone="neutral" dot={false}>
                      {rungName(rung)}: {n}
                    </StatusBadge>
                  ))}
                </div>
              ) : null}
              <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
                {list.map((h) => (
                  <Hypothesis key={h.key} h={h} />
                ))}
              </div>
            </div>
          );
        }}
      </LabQuery>
    </LabPanel>
  );
}
