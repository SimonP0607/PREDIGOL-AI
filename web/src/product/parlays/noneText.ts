/** Why the builder has no parlay, and what to change, in the reader's words (UX-513): the same lines on the page and in its sheet. */
import { t } from "@/lib/i18n";
import { formatOdds, localDecimalText } from "@/lib/i18n/format";
import type { BuiltParlay } from "@/lib/api/v1/types_builder";
import { adviceFor, ofReadings } from "./builderForm";

const plain = (odds: string) => localDecimalText(String(Number(odds)));

/** The builder of the readings (IA-726) looks for some odds in one house, and only at matches already read. */
function readingNone(body: BuiltParlay): string | null {
  const f = body.filters;
  const words = "parlays.builder.reading";
  if (body.reason === null || body.reason === "no_candidates")
    return t(`${words}.noneRead`, { hours: f.hours });
  if (body.reason !== "total_odds_cap") return null;
  const legs = { min: f.min_legs, max: f.max_legs };
  return f.total_odds
    ? t(`${words}.noneTotal`, { ...legs, total: plain(f.total_odds) })
    : t(`${words}.noneAny`, legs);
}

export function noneText(body: BuiltParlay): string {
  const f = body.filters;
  const reason = body.reason ?? "no_candidates";
  const ofReading = ofReadings(body) ? readingNone(body) : null;
  if (ofReading) return ofReading;
  if (reason === "too_few_legs")
    return t("parlays.builder.none.too_few_legs", { count: body.funnel.matches, min: f.min_legs });
  return t(`parlays.builder.none.${reason}`, {
    min: f.min_legs,
    hours: f.hours,
    cap: f.max_total_odds ? plain(f.max_total_odds) : "",
    max: formatOdds(body.funnel.max_odds ?? null),
  });
}

/** What to change to have one. */
export function adviceText(body: BuiltParlay): string {
  return ofReadings(body) && body.reason === "total_odds_cap"
    ? t("parlays.builder.reading.advice")
    : t(`parlays.builder.advice.${adviceFor(body.reason)}`);
}
