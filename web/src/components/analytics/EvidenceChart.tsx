/**
 * The card every NEW chart lives in (plan PM, PM-10-06, OP-16; FE-004): the advanced statistics' `ChartCard` (plan EA, EA-101) plus
 * the three things a chart may not go without - its evidence level E0-E4, its reading sentence (visible, and the chart's description
 * for a screen reader) and its accessibility review of the 14 critical checks. `evidence`, `reading` and `review` are
 * required props, so a chart without them does not compile; `chartGuard.test.ts` makes every new chart file use this card.
 *
 * Nothing new to look at: the sentence is the card's caption type. The level is capped by the sample (`cappedLevel`): under the minimum
 * a chart is an anecdote (E0) whatever it claims, and the reader is told «Pocos partidos».
 */
import { useId, type ReactNode } from "react";
import { GlossaryTerm } from "@/components/system/GlossaryTerm";
import type { TermKey } from "@/lib/glossary";
import { StatusBadge } from "@/components/primitives/StatusBadge";
import { whole } from "@/product/shared/whole";
import { ChartCard } from "./stats/ChartCard";
import {
  cappedLevel,
  readingSentence,
  reviewProblems,
  type ChartReview,
  type EvidenceLevel,
  type Reading,
} from "./evidence";
import { t } from "./evidenceText";

/**
 * What a reader is told of the level (UX-505): only that the matches are few, in words. «E1 · descriptivo» on every chart said nothing
 * to who reads it; the level stays in the page (`data-evidence`), where the review and the tests read it.
 */
export function FewMatches() {
  return (
    <StatusBadge tone="neutral" dot={false}>
      {t("evidence.few")}
    </StatusBadge>
  );
}

export function EvidenceChart({
  title,
  subtitle,
  evidence,
  reading,
  readingBeside = false,
  review,
  method,
  terms,
  axes,
  actions,
  footer,
  children,
  className,
  testId,
}: {
  title: string;
  subtitle?: string | undefined;
  /** The level the piece earned in its protocol (DOC-007 §5.3); C-13 may carry it as `evidence_level`. */
  evidence: EvidenceLevel;
  /** The figures the sentence says, as the contract gives them. */
  reading: Reading;
  /** Each drawing has its own words beside it (UX-514): the whole sentence would say them twice, and is for who cannot see them. */
  readingBeside?: boolean;
  /** The hand review of the 14 checks; an incomplete one fails the piece's test (`reviewProblems`). */
  review: ChartReview;
  method?: string | undefined;
  /** «¿Qué significa?»: the glossary terms the chart uses, each one opening its definition (AP-T03). */
  terms?: readonly TermKey[] | undefined;
  /** What the two axes are, with their unit, in a sentence (AP-T03): «Horizontal: minuto del partido · Vertical: …». */
  axes?: string | undefined;
  actions?: ReactNode;
  footer?: ReactNode;
  children: ReactNode;
  className?: string | undefined;
  testId?: string | undefined;
}) {
  const id = useId();
  const level = cappedLevel(evidence, reading);
  const sentence = readingSentence(reading);
  return (
    <ChartCard
      title={title}
      subtitle={subtitle}
      method={method}
      footer={
        terms?.length || footer ? (
          <div className="space-y-1.5">
            {terms?.length ? (
              <p className="flex flex-wrap items-center gap-x-3 gap-y-1">
                <span className="text-small font-semibold text-foreground-soft">
                  {t("evidence.explain")}
                </span>
                {terms.map((term) => (
                  <GlossaryTerm key={term} term={term} />
                ))}
              </p>
            ) : null}
            {footer}
          </div>
        ) : undefined
      }
      className={className}
      testId={testId}
      actions={
        <>
          {level === "E0" ? <FewMatches /> : null}
          {actions}
        </>
      }
    >
      <div
        data-evidence={level}
        data-review={reviewProblems(review).length === 0 ? "completa" : "incompleta"}
        className="space-y-3"
      >
        {/* one match's figures say themselves (UX-505): «lo que pasó en este partido» is for who cannot see them */}
        <p
          id={id}
          className={
            reading.kind === "match" || readingBeside
              ? "sr-only"
              : "text-small text-foreground-soft"
          }
        >
          {whole(sentence)}
        </p>
        {children ? <figure aria-describedby={id}>{children}</figure> : null}
        {axes ? <p className="text-small text-subtle-foreground">{axes}</p> : null}
      </div>
    </ChartCard>
  );
}
