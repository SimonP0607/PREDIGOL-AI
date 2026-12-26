/**
 * The words of the saved picks (plan UX, B5): an odds range, the counts of a tally, a signed share and what the odds of one were worth.
 * Pure: no React here.
 */
import { t } from "@/lib/i18n";
import { DASH, fmtInt, fmtPct, formatOdds, toNumber } from "@/lib/i18n/format";
import type { OddsBand, PicksTally } from "@/lib/api/v1/types_mypicks";
import type { UserPick } from "@/lib/api/v1/types_records";

export function bandLabel(band: OddsBand): string {
  return t(`records.mine.filters.band.${band}`);
}

/** «+3,1 %» / «−2,0 %»: a share with its sign, in the reader's language; a dash without a value. */
export function signedPct(value: string | number | null): string {
  const n = toNumber(value);
  if (n === null) return DASH;
  const sign = n > 0 ? "+" : n < 0 ? "−" : "";
  return `${sign}${fmtPct(Math.abs(n), 1)}`;
}

/** «12 ganados · 10 perdidos · 2 devueltos …»: how the finished ones of a tally ended, the zero ones left out. */
export function countsText(x: PicksTally): string {
  const parts: string[] = [
    t("records.mine.summary.counts.won", { count: x.won, n: fmtInt(x.won) }),
    t("records.mine.summary.counts.lost", { count: x.lost, n: fmtInt(x.lost) }),
  ];
  for (const key of ["half_won", "half_lost", "push", "void"] as const) {
    if (x[key] > 0)
      parts.push(t(`records.mine.summary.counts.${key}`, { count: x[key], n: fmtInt(x[key]) }));
  }
  return parts.join(" · ");
}

/**
 * What the selection was worth when its match began (clv-v1: the bookmakers' odds without their margin at the last reading before
 * kick-off): «Al empezar valía 1,83», to read beside the odds he took. Only of a pick the server measured.
 */
export function lineValueText(pick: Pick<UserPick, "line_value" | "p_close">): string | null {
  const p = toNumber(pick.p_close ?? null);
  if (toNumber(pick.line_value ?? null) === null || p === null || p <= 0) return null;
  return t("records.mine.picks.close", { fair: formatOdds(1 / p) });
}
