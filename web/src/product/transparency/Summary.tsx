/**
 * «Nuestros picks» (plan maestro UX/UI 2026, sheets T01 and T07; UX-516): for the period the reader chooses, how many PrediGol
 * published, how they ended as one bar and in words, and three figures - hit rate, units and return, each with what stands behind
 * it. Under the minimum sample there are counts only and the sentence that says why; the hit rate always carries its sample.
 */
import { useState } from "react";
import { t } from "@/lib/i18n";
import { DASH } from "@/lib/i18n/format";
import { Segmented } from "@/components/ui/segmented";
import { cn } from "@/lib/utils";
import type { Transparency, TransparencyPeriod } from "@/lib/api/v1/types_transparency";
import { fmtUnits } from "@/product/records/units";
import { MethodologyLink } from "./MethodologyLink";
import { countsText, intText, marginPoints, pctText, roiText, sampleNote } from "./model";
import { ANCHOR, Figure } from "./parts";

const PERIODS: readonly TransparencyPeriod[] = ["7d", "30d", "all"];

export function TransparencySummary({ data }: { data: Transparency }) {
  const [period, setPeriod] = useState<TransparencyPeriod>("30d");
  const tally = data.periods.find((p) => p.period === period) ?? data.periods[0];
  if (!tally) return null;
  const won = tally.won + tally.half_won;
  const lost = tally.lost + tally.half_lost;
  const other = tally.push + tally.void;
  const decided = won + lost;
  const bar = decided + other;
  const note = sampleNote(tally, data.conclusive);
  const ends = [
    ["bg-positive", won],
    ["bg-negative", lost],
    ["bg-info", other],
  ] as const;
  return (
    <section
      id="transparency-picks"
      aria-labelledby="transparency-picks-title"
      data-testid="transparency-picks"
      data-period={period}
      className={cn("surface-pitch relative overflow-hidden rounded-feature p-4 sm:p-5", ANCHOR)}
    >
      <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-2">
        <h2
          id="transparency-picks-title"
          className="font-display text-base font-semibold sm:text-lg"
        >
          {t("transparency.picks.title")}
        </h2>
        <Segmented
          value={period}
          onChange={setPeriod}
          label={t("transparency.picks.period")}
          testId="transparency-period"
          options={PERIODS.map((p) => ({ value: p, label: t(`transparency.picks.periods.${p}`) }))}
        />
      </div>
      {tally.published === 0 ? (
        <p className="mt-3 text-sm text-muted-foreground" data-testid="transparency-picks-none">
          {t("transparency.picks.none")}
        </p>
      ) : (
        <>
          <div className="mt-3 flex flex-wrap items-end gap-x-4 gap-y-2">
            <p className="flex items-baseline gap-2 leading-none">
              <span
                className="numeric font-display text-[3.25rem] font-bold leading-none"
                data-testid="transparency-published"
              >
                {intText(tally.published)}
              </span>
              <span className="text-sm font-semibold">
                {t("transparency.picks.published", { count: tally.published })}
              </span>
            </p>
            <p
              className="min-w-0 flex-1 basis-40 pb-1 text-sm text-muted-foreground"
              data-testid="transparency-counts"
            >
              {countsText(tally)}
            </p>
          </div>
          {bar > 0 ? (
            <div
              aria-hidden
              className="mt-3 flex h-2 gap-0.5 overflow-hidden rounded-full bg-elevated"
            >
              {ends.map(([tone, n]) =>
                n > 0 ? (
                  <span key={tone} className={tone} style={{ width: `${(n / bar) * 100}%` }} />
                ) : null,
              )}
            </div>
          ) : null}
          {decided > 0 ? (
            <dl className="mt-4 grid grid-cols-3 gap-2 max-[339px]:grid-cols-2">
              <Figure
                label={t("transparency.picks.hit")}
                value={pctText(won / decided)}
                note={t("transparency.picks.hitOf", { won: intText(won), count: intText(decided) })}
                testId="transparency-hit"
              />
              {tally.units === null ? null : (
                <>
                  <Figure
                    label={t("transparency.picks.units")}
                    value={fmtUnits(tally.units)}
                    testId="transparency-units-total"
                  />
                  <Figure
                    label={t("transparency.picks.roi")}
                    value={roiText(tally)}
                    note={
                      marginPoints(tally) === DASH
                        ? null
                        : t("transparency.picks.margin", { points: marginPoints(tally) })
                    }
                    testId="transparency-roi"
                  />
                </>
              )}
            </dl>
          ) : null}
          {note ? (
            <p
              className="mt-3 text-caption text-muted-foreground"
              data-testid="transparency-picks-note"
            >
              {note}
            </p>
          ) : null}
        </>
      )}
      <p className="mt-3">
        <MethodologyLink />
      </p>
    </section>
  );
}
