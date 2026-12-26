/**
 * «Cómo le va a PrediGol» (plan UX, A12), the words and numbers of the page - pure, so a test reads them without a page.
 * Every figure comes from the API with its sample; nothing here computes a return, it only says what the server counted.
 */
import { t } from "@/lib/i18n";
import { DASH, localFixed, localInt, localPct, toNumber } from "@/lib/i18n/format";
import { formatDateYear } from "@/lib/time";
import type {
  CalibrationBin,
  DecisionStop,
  NoPickDayReason,
  NoPickDays,
  PublishedPickResult,
  Transparency,
  TransparencyTally,
} from "@/lib/api/v1/types_transparency";

/** The decision layer's filters in their order (a tie of commonest stops goes to the earlier one, as on the server). */
export const STOP_ORDER: readonly DecisionStop[] = [
  "data",
  "model",
  "market",
  "calibration",
  "ev",
  "context",
  "risk",
  "correlation",
  "price",
  "final",
];
export const REASON_ORDER: readonly NoPickDayReason[] = [
  "no_qualified_candidates",
  "not_chosen",
  "no_matches",
];
/** The outcomes of a tally, in the order the page shows them (pending last). */
export const COUNT_ORDER = [
  "won",
  "lost",
  "half_won",
  "half_lost",
  "push",
  "void",
  "pending",
] as const;
export type CountKey = (typeof COUNT_ORDER)[number];

/** A day (YYYY-MM-DD, no hour) as «4 oct 2026», never moved by the reader's time zone. */
export function dayText(day: string | null | undefined): string {
  if (!day) return DASH;
  return formatDateYear(`${day}T12:00:00Z`, "UTC");
}

/** The outcomes with at least one pick, in order. */
export function countsOf(tally: TransparencyTally): Array<[CountKey, number]> {
  return COUNT_ORDER.map((k) => [k, tally[k]] as [CountKey, number]).filter(([, n]) => n > 0);
}

/** How a tally ended, in words: «14 ganados · 11 perdidos · 1 devuelto · 1 por jugar» - only what there is. */
export function countsText(tally: TransparencyTally): string {
  return countsOf(tally)
    .map(([key, n]) => t(`transparency.picks.counts.${key}`, { count: n }))
    .join(" · ");
}

/** «+2,4 %» - the return of the settled stakes; a dash below the sample. */
export function roiText(tally: TransparencyTally): string {
  const roi = toNumber(tally.roi);
  return roi === null ? DASH : localPct(roi, 1, true);
}

/** «18» - one standard error of the return, in points. */
export function marginPoints(tally: TransparencyTally): string {
  const margin = toNumber(tally.margin);
  return margin === null ? DASH : localFixed(margin * 100, 0);
}

/** What the reader is told about a tally's sample: figures withheld (with how many picks there are), or figures that luck still
 * moves. Null when there is nothing to say: no picks, none finished, or enough of them. */
export function sampleNote(tally: TransparencyTally, conclusive: number): string | null {
  if (tally.settled === 0) return null;
  if (tally.units === null) return t("transparency.picks.small", { count: tally.settled });
  return tally.conclusive ? null : t("transparency.picks.inconclusive", { count: conclusive });
}

/**
 * What was missing on the days without picks, as the key of its words and how many days, the commonest first (a tie goes to the
 * earlier filter): what stopped the options each day and, for the days that had none measured, the day's own reason.
 */
export function missingOf(days: NoPickDays): Array<[string, number]> {
  const out: Array<[string, number]> = STOP_ORDER.map((k) => [`stops.${k}`, days.stops[k] ?? 0]);
  for (const r of REASON_ORDER) {
    out.push([`reasons.${r}`, days.items.filter((d) => d.stop === null && d.reason === r).length]);
  }
  return out.filter(([, n]) => n > 0).sort((a, b) => b[1] - a[1]);
}

/** The matches PrediGol went through on the days without picks. */
export function matchesOf(days: NoPickDays): number {
  return days.items.reduce((sum, d) => sum + d.matches, 0);
}

/** One of the forecasts the page checks: a kind of bet or, once there are enough, the picks themselves. */
export interface Checked {
  key: "1X2" | "OU" | "BTTS" | "picks";
  /** off: its figure is not published yet; small: published, with too few matches to show the check. */
  state: "ok" | "off" | "small";
  bins: readonly CalibrationBin[];
  omitted: number;
  /** Finished matches (or picks) behind it. */
  count: number;
}

/** What can be checked of what PrediGol said: each forecast with finished matches, and the picks from their first range. */
export function checkedOf(data: Transparency): Checked[] {
  const out: Checked[] = data.forecasts
    .filter((f) => f.matches > 0)
    .map((f) => ({
      key: f.market,
      state: f.state !== "CALIBRATED" ? "off" : f.bins.length === 0 ? "small" : "ok",
      bins: f.bins,
      omitted: f.omitted,
      count: f.calibrated,
    }));
  const picks = data.picks_calibration;
  if (picks && picks.bins.length > 0) {
    out.push({
      key: "picks",
      state: "ok",
      bins: picks.bins,
      omitted: picks.omitted,
      count: picks.n,
    });
  }
  return out;
}

/** The range that opens the check in a sentence: the fifties, which everybody reads; without them, the one with most cases. */
export function leadBin(bins: readonly CalibrationBin[]): CalibrationBin | null {
  const fifties = bins.find((b) => toNumber(b.low) === 0.5);
  if (fifties) return fifties;
  return bins.reduce<CalibrationBin | null>((best, b) => (best && best.n >= b.n ? best : b), null);
}

/** A share as a percentage in the reader's language («80 %» / «80%»), signed when asked («+2,6 %»). */
export function pctText(
  share: string | number | null | undefined,
  digits = 0,
  signed = false,
): string {
  const n = toNumber(share);
  return n === null ? DASH : localPct(n, digits, signed);
}

/** A share as a whole percentage («35»). */
export function percentOf(share: string | number | null | undefined): string {
  const n = toNumber(share);
  return n === null ? DASH : localFixed(n * 100, 0);
}

export function intText(n: number | null | undefined): string {
  return n === null || n === undefined ? DASH : localInt(n);
}

/** How a published pick ended, as the tone its badge takes: the ones that paid, the ones that did not, the rest. */
export function resultTone(result: PublishedPickResult): "positive" | "negative" | "neutral" {
  if (result === "WIN" || result === "HALF_WIN") return "positive";
  if (result === "LOSS" || result === "HALF_LOSS") return "negative";
  return "neutral";
}

/** The score of a finished match, «2–1»; null before it has one. */
export function scoreText(home: number | null, away: number | null): string | null {
  return home === null || away === null ? null : `${home}–${away}`;
}
