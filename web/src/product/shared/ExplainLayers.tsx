/**
 * Forecast ≠ value ≠ pick (plan UX, A3): the three questions PrediGol answers apart - what is likely, whether it is
 * well paid, and whether PrediGol recommends it. The audit found readers taking a probable result for a
 * recommendation; this says, in three steps, why one does not make the other. Each step's word opens its definition.
 */
import { useId } from "react";
import { cn } from "@/lib/utils";
import { t } from "@/lib/i18n";
import { GlossaryTerm } from "@/components/system/GlossaryTerm";
import type { TermKey } from "@/lib/glossary";

const LAYERS: ReadonlyArray<readonly ["forecast" | "value" | "pick", TermKey]> = [
  ["forecast", "forecast"],
  ["value", "value"],
  ["pick", "pick"],
];

/**
 * The three questions as three tiles in a row, each with its number (plan maestro UX/UI 2026, sheets P03 and P11): what is
 * likely, whether it is well paid, whether PrediGol recommends it - the last one in the pick's gold. A word opens its
 * definition, as everywhere.
 */
export function ExplainSteps({ className }: { className?: string | undefined }) {
  return (
    // by the room of its container: one tile per row when three would break a word, three in a row from 26rem
    <div className={cn("@container", className)}>
      <ol
        aria-label={t("glossary.layers.title")}
        data-testid="explain-steps"
        className="grid grid-cols-1 gap-2 @[26rem]:grid-cols-3 @[40rem]:gap-3"
      >
        {LAYERS.map(([layer, term], i) => (
          <li
            key={layer}
            className={cn(
              "card-surface flex min-w-0 flex-row items-center gap-3 rounded-card p-3 @[26rem]:flex-col @[26rem]:items-start @[26rem]:gap-2 @[40rem]:flex-row @[40rem]:items-center @[40rem]:gap-3 @[40rem]:p-3.5",
              layer === "pick" && "border-gold/45",
            )}
          >
            <span
              aria-hidden
              className={cn(
                "numeric flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-xs font-bold",
                layer === "pick" ? "bg-gold-soft text-gold-strong" : "bg-primary-soft text-primary",
              )}
            >
              {i + 1}
            </span>
            <span className="min-w-0">
              <span className="block text-sm font-semibold">
                <GlossaryTerm term={term}>{t(`glossary.layers.${layer}.title`)}</GlossaryTerm>
              </span>
              <span className="block text-caption text-muted-foreground">
                {t(`glossary.layers.${layer}.question`)}
              </span>
            </span>
          </li>
        ))}
      </ol>
    </div>
  );
}

/** The same three questions with their answer, for «Cómo funciona PrediGol», which explains what the numbers mean. */
export function ExplainLayers({ className }: { className?: string | undefined }) {
  const titleId = useId();
  return (
    <section
      aria-labelledby={titleId}
      data-testid="explain-layers"
      className={cn("card-surface rounded-card p-4", className)}
    >
      <h3 id={titleId} className="text-title">
        {t("glossary.layers.title")}
      </h3>
      <ol className="mt-3 grid gap-3 sm:grid-cols-3 sm:gap-4">
        {LAYERS.map(([layer, term], i) => (
          <li key={layer} className="flex min-w-0 items-start gap-3 sm:block">
            <span
              aria-hidden
              className={cn(
                "numeric flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-xs font-bold",
                layer === "pick" ? "bg-gold-soft text-gold-strong" : "bg-primary-soft text-primary",
              )}
            >
              {i + 1}
            </span>
            <span className="block min-w-0 sm:mt-2">
              <span className="block text-sm font-semibold">
                <GlossaryTerm term={term}>{t(`glossary.layers.${layer}.title`)}</GlossaryTerm>
                {": "}
                {t(`glossary.layers.${layer}.question`)}
              </span>
              <span className="mt-0.5 block text-sm leading-relaxed text-muted-foreground">
                {t(`glossary.layers.${layer}.body`)}
              </span>
            </span>
          </li>
        ))}
      </ol>
    </section>
  );
}
