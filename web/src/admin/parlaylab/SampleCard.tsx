/**
 * The mandatory «muestra efectiva» card (Intelligence's contract): the combinations share selections and matches, so the evidence is
 * the independent groups, not the combinations. Under the minimum of settled combinations everything that follows is an observation.
 */
import { Stat, StatGrid, Note } from "@/live/AiBits";
import { StatusBadge } from "@/components/primitives/StatusBadge";
import { localInt } from "@/lib/i18n/format";
import type { LabSample } from "@/lib/api/v1/types_parlaylab";
import { DASH } from "@/lib/i18n/format";
import { t } from "./labText";
import { isInsufficient } from "./labFormat";

const n = (v: number | undefined) => (v === undefined ? DASH : localInt(v));

export function SampleCard({
  sample,
  min,
  settled,
}: {
  /** From the daily report; absent before the first one. */
  sample: LabSample | undefined;
  min: number;
  /** Settled combinations (the summary's, when the report has none yet). */
  settled: number;
}) {
  const settledCombos = sample?.settled_combinations ?? settled;
  const insufficient = isInsufficient(settledCombos, min);
  return (
    <section
      className="space-y-3 rounded-lg border border-border bg-card p-4"
      data-testid="lab-sample"
      aria-label={t("parlaylab.sample.title")}
    >
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="text-title">{t("parlaylab.sample.title")}</h3>
        <StatusBadge tone={insufficient ? "warning" : "neutral"}>
          {insufficient
            ? t("parlaylab.sample.insufficient")
            : t("parlaylab.sample.enough", { settled: settledCombos, min })}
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
      {insufficient ? (
        <p className="text-caption text-warning" data-testid="lab-sample-insufficient">
          {t("parlaylab.sample.insufficientHint", { settled: settledCombos, min })}
        </p>
      ) : null}
    </section>
  );
}
