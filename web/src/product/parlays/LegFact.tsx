/**
 * The line of why under a leg of a recorded parlay (plan de Inicio, 2.4b): one fact of the match's reading that stands behind the
 * side the leg backs - a run without defeat, a key player out for the other side, what the side plays for - worded by the same
 * templates the match's reading uses. A leg without such a fact has no line: nothing is made up to fill it.
 */
import { Lightbulb, TriangleAlert } from "lucide-react";
import { cn } from "@/lib/utils";
import type { ReadingFact } from "@/lib/api/v1/types_reading";
import { factText } from "@/product/reading/text";
import { t } from "@/lib/i18n";
import { factSubject, leaning } from "@/product/picks/factSubject";

export function LegFact({
  fact,
  pick,
  size = "sm",
  className,
}: {
  fact: ReadingFact | null | undefined;
  /** What the leg backs: with it a fact about the other side says so («Rival:»), so a run of the opponent is not read as the reason. */
  pick?: { market_key: string; selection: string } | undefined;
  /** `md` where the card has room (Inicio's parlay): the line reads at body size. */
  size?: "sm" | "md";
  className?: string | undefined;
}) {
  const text = fact ? factText(fact) : null;
  if (!text || !fact) return null;
  const subject = pick ? factSubject(pick, fact) : null;
  // A fact that points against the leg (the backed side's run without a win, the rival's without a loss) is shown as a warning,
  // never as the reason for it.
  const against = leaning(fact.code, subject, fact.params) === "against";
  return (
    <p
      data-testid="leg-fact"
      data-leaning={against ? "against" : undefined}
      className={cn(
        "flex items-start gap-1.5 text-muted-foreground",
        size === "md" ? "text-sm leading-snug" : "text-caption",
        className,
      )}
    >
      {against ? (
        <TriangleAlert aria-hidden className="mt-0.5 h-3 w-3 shrink-0 text-warning" />
      ) : (
        <Lightbulb aria-hidden className="mt-0.5 h-3 w-3 shrink-0 text-gold-strong" />
      )}
      <span className="min-w-0">
        {subject ? (
          <b className="mr-1 font-semibold text-foreground">
            {t(`records.card.subject.${subject}`)}
          </b>
        ) : null}
        {text}
      </span>
    </p>
  );
}
