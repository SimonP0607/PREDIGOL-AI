/** Why the builder has no parlay, in the reader's words (UX-513): the same line on the page and in its sheet. */
import { t } from "@/lib/i18n";
import { formatOdds, localDecimalText } from "@/lib/i18n/format";
import type { BuiltParlay } from "@/lib/api/v1/types_builder";

export function noneText(body: BuiltParlay): string {
  const f = body.filters;
  const reason = body.reason ?? "no_candidates";
  if (reason === "too_few_legs")
    return t("parlays.builder.none.too_few_legs", { count: body.funnel.matches, min: f.min_legs });
  return t(`parlays.builder.none.${reason}`, {
    min: f.min_legs,
    hours: f.hours,
    cap: f.max_total_odds ? localDecimalText(String(Number(f.max_total_odds))) : "",
    max: formatOdds(body.funnel.max_odds ?? null),
  });
}
