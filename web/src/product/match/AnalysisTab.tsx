/**
 * Análisis, the centre of PrediGol's reading of a match (UX-275), told in the order of the match's own moments:
 *
 * before the match  its comparisons drawn, at a glance; the whole chronicle - or, without one, the structured reading as sentences -
 *                   with its lead to read and the rest folded by parts; and the table around the two (UX-623);
 * during the match  the reading as it was written before the kick-off, kept apart, and what PrediGol says about the match
 *                   under way (nothing written afresh while it is played: the confirmed facts are in the Resumen);
 * after the match   what happened, the forecast against the result, why each pick ended as it did, the owner's post-mortem and
 *                   what the reader saved - then the reading as it was written BEFORE the match, labelled as such.
 *
 * Nothing here is rewritten in light of the result: what was said before the kick-off stays as it was said, with its hour.
 *
 * In «solo fútbol» or a pause it is the same Análisis without its markets and its picks (UX-456).
 */
import { useId, type ReactNode } from "react";
import { ReadingBlock } from "@/product/reading/ReadingBlock";
import { useReading } from "@/product/reading/useReading";
import { useNoPrices } from "@/lib/auth/AuthProvider";
import { t } from "@/lib/i18n";
import { AnalysisBlock } from "./AnalysisBlock";
import type { MatchCtx } from "./context";
import { Glance } from "./glance/Glance";
import { NearTable } from "./glance/NearTable";
import { MatchNeeds } from "./needs/MatchNeeds";
import { PostmatchAnalysis } from "./PostmatchTab";
import { Fold, MoreButton } from "./ui";

/** One moment of the match: its title, a line under it saying what the section is, and what it holds. */
function Phase({
  phase,
  subtitle,
  children,
}: {
  phase: "before" | "during" | "after";
  subtitle?: string | undefined;
  children: ReactNode;
}) {
  const id = useId();
  return (
    <section aria-labelledby={id} data-testid={`analysis-${phase}`} className="min-w-0 space-y-3">
      <header>
        <h2 id={id} className="font-display text-lg font-semibold tracking-tight">
          {t(`match.phase.${phase}`)}
        </h2>
        {subtitle ? <p className="text-caption text-muted-foreground">{subtitle}</p> : null}
      </header>
      {children}
    </section>
  );
}

/** The reading written before the kick-off, and the markets PrediGol analysed then - as a reference once the match is on. */
export function PriorReading({ ctx }: { ctx: MatchCtx }) {
  const noPrices = useNoPrices();
  return (
    <div className="space-y-4">
      <ReadingBlock ctx={ctx} />
      <MatchNeeds ctx={ctx} />
      {noPrices ? null : <AnalysisBlock ctx={ctx} variant="reference" />}
    </div>
  );
}

/** The comparisons of a match to come, from the same reading its chronicle is in. */
function BeforeGlance({ ctx }: { ctx: MatchCtx }) {
  return <Glance ctx={ctx} load={useReading(ctx)} />;
}

export function AnalysisTab({ ctx }: { ctx: MatchCtx }) {
  switch (ctx.phase) {
    case "scheduled":
      return (
        // one moment only, so no heading of its own (UX-505): the match at a glance, the chronicle folded by its parts and the table around
        // the two (UX-623)
        <div
          className="grid gap-4 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)] lg:grid-rows-[auto_1fr] lg:items-start lg:gap-5"
          data-testid="analysis-tab"
          data-phase="before"
        >
          <BeforeGlance ctx={ctx} />
          {/* at a desk the words go beside the drawings, and the table under these: one column was half a screen longer than the other */}
          <div className="min-w-0 space-y-4 lg:col-start-2 lg:row-span-2 lg:row-start-1 lg:space-y-5">
            <ReadingBlock ctx={ctx} folded />
            {/* what each side needs of the other matches (UX-409): its last one of a table, almost never */}
            <MatchNeeds ctx={ctx} />
          </div>
          <div className="min-w-0" data-testid="analysis-standings">
            <NearTable ctx={ctx} />
          </div>
        </div>
      );
    case "live":
      return (
        <div className="space-y-8" data-testid="analysis-tab" data-phase="during">
          <Phase phase="during">
            <div
              className="space-y-2 rounded-xl border border-border bg-card px-4 py-3.5"
              data-testid="analysis-during"
            >
              <p className="text-sm text-muted-foreground">{t("match.analysisTab.duringBody")}</p>
              <MoreButton onClick={() => ctx.goTo("summary")}>
                {t("match.analysisTab.duringAction")}
              </MoreButton>
            </div>
          </Phase>
          <Phase phase="before">
            <PriorReading ctx={ctx} />
          </Phase>
        </div>
      );
    case "finished":
    case "awaiting":
      return (
        <div className="space-y-8" data-testid="analysis-tab" data-phase="after">
          <Phase phase="after" subtitle={t("match.analysisTab.afterIntro")}>
            <PostmatchAnalysis ctx={ctx} />
          </Phase>
          {/* once it is over, what was written before is one tap away and not three screens of the past (UX-505) */}
          <Fold
            title={t("match.analysisTab.priorTitle")}
            subtitle={t("match.analysisTab.priorBody")}
            testId="analysis-before"
          >
            <PriorReading ctx={ctx} />
          </Fold>
        </div>
      );
    default: {
      // postponed, cancelled, abandoned, not played: the reading that was written before it, said as such (UX-325, Intelligence's
      // third request of 14-dic); a match that will not be played does not keep an analysis of a game that will not happen
      const gone = ctx.phase === "cancelled" || ctx.phase === "not_played";
      return (
        <div
          className="space-y-8"
          data-testid="analysis-tab"
          data-phase="before"
          data-not-played={ctx.phase}
        >
          <Phase phase="before" subtitle={t(`match.analysisTab.notPlayed.${ctx.phase}`)}>
            {gone ? null : <PriorReading ctx={ctx} />}
          </Phase>
        </div>
      );
    }
  }
}
