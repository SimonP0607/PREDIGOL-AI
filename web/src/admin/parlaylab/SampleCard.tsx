/**
 * The mandatory «muestra efectiva» card (Intelligence's contract): the combinations share selections and matches, so the evidence is
 * the independent groups, not the combinations. Under the minimum of settled combinations everything that follows is an observation.
 */
import { Stat, StatGrid, Note } from "@/live/AiBits";
import { StatusBadge } from "@/components/primitives/StatusBadge";
import { localInt } from "@/lib/i18n/format";
import type { LabEffectiveSample, LabSample } from "@/lib/api/v1/types_parlaylab";
import { DASH } from "@/lib/i18n/format";
import { t } from "./labText";
import { isInsufficient } from "./labFormat";

const n = (v: number | undefined) => (v === undefined ? DASH : localInt(v));

export function SampleCard({
  sample,
  min,
  settled,
  effective,
}: {
  /** From the daily report; absent before the first one. */
  sample: LabSample | undefined;
  min: number;
  /** Settled combinations (the summary's, when the report has none yet). */
  settled: number;
  /** The server's own judgement of the sample (IA-272): groups and days, not combinations. It rules when it comes. */
  effective?: LabEffectiveSample | undefined;
}) {
  const settledCombos = sample?.settled_combinations ?? settled;
  const insufficient = effective
    ? effective.status !== "suficiente"
    : isInsufficient(settledCombos, min);
  return (
    <section
      className="space-y-3 rounded-lg border border-border bg-card p-4"
      data-testid="lab-sample"
      aria-label={t("parlaylab.sample.title")}
    >
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="text-title">{t("parlaylab.sample.title")}</h3>
        {/* a sentence, not a word: on a phone it takes the lines it needs */}
        <StatusBadge
          tone={insufficient ? "warning" : "neutral"}
          className="h-auto min-h-6 whitespace-normal rounded-xl py-1"
        >
          {effective
            ? t(`parlaylab.sample.status.${effective.status}`)
            : insufficient
              ? t("parlaylab.sample.insufficient")
              : t("parlaylab.sample.enough", {
                  settled: localInt(settledCombos),
                  min: localInt(min),
                })}
        </StatusBadge>
      </div>
      <Note>{sample?.note ?? t("parlaylab.sample.hint")}</Note>
      <StatGrid>
        <Stat label={t("parlaylab.sample.combinations")} value={n(sample?.combinations)} />
        <Stat label={t("parlaylab.sample.settled")} value={n(settledCombos)} />
        <Stat label={t("parlaylab.sample.selections")} value={n(sample?.distinct_selections)} />
        <Stat label={t("parlaylab.sample.matches")} value={n(sample?.distinct_matches)} />
        <Stat label={t("parlaylab.sample.clusters")} value={n(sample?.clusters)} />
        <Stat label={t("parlaylab.sample.settledClusters")} value={n(sample?.settled_clusters)} />
        <Stat label={t("parlaylab.sample.days")} value={n(sample?.days_with_settled)} />
      </StatGrid>
      {effective ? (
        <p
          className={
            insufficient ? "text-caption text-warning" : "text-caption text-muted-foreground"
          }
          data-testid={insufficient ? "lab-sample-insufficient" : "lab-sample-progress"}
        >
          {t("parlaylab.sample.progress", {
            clusters: effective.settled_clusters,
            minClusters: effective.minimums.clusters,
            days: effective.days_with_settled,
            minDays: effective.minimums.days,
          })}
        </p>
      ) : insufficient ? (
        <p className="text-caption text-warning" data-testid="lab-sample-insufficient">
          {t("parlaylab.sample.insufficientHint", { settled: settledCombos, min })}
        </p>
      ) : null}
    </section>
  );
}
