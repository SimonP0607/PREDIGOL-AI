/**
 * Análisis, the centre of PrediGol's reading of a match (UX-275), told in the order of the match's own moments:
 *
 * before the match  the whole chronicle - or, without one, the structured reading as sentences - with its key figures, then
 *                   the competition's context (form and table as they were known before the kick-off);
 * during the match  the reading as it was written before the kick-off, kept apart, and what PrediGol says about the match
 *                   under way (nothing written afresh while it is played: the confirmed facts are in the Resumen);
 * after the match   what happened, the forecast against the result, why each pick ended as it did, the owner's post-mortem and
 *                   what the reader saved - then the reading as it was written BEFORE the match, labelled as such.
 *
 * Nothing here is rewritten in light of the result: what was said before the kick-off stays as it was said, with its hour.
 */
import { useId, type ReactNode } from "react";
import { ReadingBlock } from "@/product/reading/ReadingBlock";
import { t } from "@/lib/i18n";
import { AnalysisBlock } from "./AnalysisBlock";
import type { MatchCtx } from "./context";
import { FormBlock, StandingsBlock } from "./ContextBlocks";
import { PostmatchAnalysis } from "./PostmatchTab";
import { MoreButton } from "./ui";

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

function CompetitionContext({ ctx }: { ctx: MatchCtx }) {
  return (
    <div className="space-y-3" data-testid="analysis-context">
      <div>
        <h3 className="text-xs font-semibold uppercase tracking-[0.08em] text-muted-foreground">
          {t("match.analysisTab.contextTitle")}
        </h3>
        <p className="text-caption text-muted-foreground">{t("match.analysisTab.contextBody")}</p>
      </div>
      <div className="@container">
        <div className="grid grid-cols-1 items-start gap-4 @[40rem]:grid-cols-2">
          <div className="min-w-0">
            <FormBlock ctx={ctx} />
          </div>
          <div className="min-w-0">
            <StandingsBlock ctx={ctx} />
          </div>
        </div>
      </div>
    </div>
  );
}

/** The reading written before the kick-off, and the markets PrediGol analysed then - as a reference once the match is on. */
function PriorReading({ ctx }: { ctx: MatchCtx }) {
  return (
    <div className="space-y-4">
      <ReadingBlock ctx={ctx} />
      <AnalysisBlock ctx={ctx} variant="reference" />
    </div>
  );
}

export function AnalysisTab({ ctx }: { ctx: MatchCtx }) {
  switch (ctx.phase) {
    case "scheduled":
      return (
        <div className="space-y-8" data-testid="analysis-tab" data-phase="before">
          <Phase phase="before">
            <ReadingBlock ctx={ctx} />
            <CompetitionContext ctx={ctx} />
          </Phase>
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
          <Phase phase="before" subtitle={t("match.analysisTab.priorBody")}>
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
          <Phase phase="before" subtitle={t("match.analysisTab.priorBody")}>
            <PriorReading ctx={ctx} />
          </Phase>
        </div>
      );
    default:
      // postponed, cancelled, abandoned, not played: only the reading that was written before it
      return (
        <div className="space-y-8" data-testid="analysis-tab" data-phase="before">
          <Phase phase="before">
            <PriorReading ctx={ctx} />
          </Phase>
        </div>
      );
  }
}
