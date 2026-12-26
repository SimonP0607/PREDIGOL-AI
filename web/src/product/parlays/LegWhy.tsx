/**
 * Why a selection is in a parlay (REVIEW PREDIGOL, point 15; in plain words since UX-513): PrediGol's probability against the
 * bookmakers', and its cautious end - the one the legs are chosen by -; what the odds pay against what they are worth; how many offer
 * them; and what the review said, where the reader may see it. The same for PrediGol's own parlays and for the one the builder puts
 * together now.
 */
import { Check } from "lucide-react";
import { cn } from "@/lib/utils";
import { t } from "@/lib/i18n";
import { formatOdds, fmtPct, toNumber } from "@/lib/i18n/format";
import type { Dec } from "@/lib/api/v1/types";
import type { ItemAi } from "@/lib/api/v1/types_records";
import { AiNote } from "@/product/records/AiNote";
import { fairOf } from "./why";

export interface WhyNumbers {
  p_model: Dec;
  /** The pessimistic end of the model's interval; absent where the source has none. */
  p_low?: Dec | null | undefined;
  p_market: Dec;
  odds: Dec;
  /** The one that pays them: a parlay's odds come from several, and each selection says whose they are. */
  bookmaker?: string | null | undefined;
  /** Books quoting it now (the builder's legs). */
  books?: number | null | undefined;
  ai?: ItemAi | null | undefined;
}

export function LegWhy({ why, className }: { why: WhyNumbers; className?: string | undefined }) {
  const fair = fairOf(why.p_market);
  const low = toNumber(why.p_low);
  const lines = [
    t("parlays.why.model", { model: fmtPct(why.p_model, 0), market: fmtPct(why.p_market, 0) }),
    low !== null ? t("parlays.why.low", { low: fmtPct(low, 0) }) : null,
    fair !== null
      ? t(why.bookmaker ? "parlays.why.priceAt" : "parlays.why.price", {
          odds: formatOdds(why.odds),
          fair: formatOdds(fair),
          book: why.bookmaker,
        })
      : null,
    why.books ? t("parlays.why.books", { count: why.books }) : null,
  ].filter((x): x is string => x !== null);
  return (
    <div className={cn("space-y-1.5", className)} data-testid="leg-why">
      <ul className="space-y-1 text-caption text-muted-foreground">
        {lines.map((line) => (
          <li key={line} className="flex items-start gap-1.5">
            <Check aria-hidden className="mt-0.5 h-3 w-3 shrink-0 text-primary" />
            <span>{line}</span>
          </li>
        ))}
      </ul>
      {why.ai && (why.ai.decision || why.ai.by_llm) ? (
        <div className="rounded-md border border-border/70 bg-background/40 px-2.5 py-2">
          <AiNote ai={why.ai} />
        </div>
      ) : null}
    </div>
  );
}
