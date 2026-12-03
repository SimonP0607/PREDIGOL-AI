/**
 * Pure helpers of the parlay laboratory's views: what the contract says, said plainly. Nothing here recomputes a number of the
 * laboratory: it chooses the words and the label a figure must travel with (hypothetical, insufficient sample, not computed).
 */
import { DASH, fmtPct, localFixed } from "@/lib/i18n/format";
import { t } from "./labText";
import type { LabGroup, LabGroupKey, LabInterval, LabNoData } from "@/lib/api/v1/types_parlaylab";

/** The sample is enough to compare only from this many settled combinations (the server's minimum; 100 when it does not say). */
export const DEFAULT_MIN_SETTLED = 100;

export function isInsufficient(settled: number, min: number = DEFAULT_MIN_SETTLED): boolean {
  return settled < min;
}

/** The server marks a group's sample itself: `muestra_insuficiente` or a sufficient one; the count is only the fallback. */
export function groupInsufficient(g: Pick<LabGroup, "sample" | "settled">, min: number): boolean {
  return g.sample === "muestra_insuficiente" || isInsufficient(g.settled, min);
}

/** A probability from the laboratory as a percentage, «—» when it has none. */
export function pctOrDash(v: number | null | undefined, digits = 1): string {
  return v === null || v === undefined ? DASH : fmtPct(v, digits);
}

export function intervalText(ci: LabInterval | null | undefined): string {
  return ci ? `${fmtPct(ci[0], 1)} – ${fmtPct(ci[1], 1)}` : DASH;
}

/** A return per nominal unit, signed, in units (never «%», never a currency). */
export function unitsText(v: number | null | undefined): string {
  if (v === null || v === undefined) return DASH;
  const sign = v > 0 ? "+" : v < 0 ? "−" : "";
  return `${sign}${localFixed(Math.abs(v), 2)} u`;
}

export function unitsInterval(ci: LabInterval | null | undefined): string {
  return ci ? `${unitsText(ci[0])} – ${unitsText(ci[1])}` : DASH;
}

/** Percentage points, signed: the optimism of the joint probability against what happened. */
export function ppText(v: number | null | undefined): string {
  if (v === null || v === undefined) return DASH;
  const sign = v > 0 ? "+" : v < 0 ? "−" : "";
  return `${sign}${localFixed(Math.abs(v), 1)} pp`;
}

/** A joint probability only when the laboratory computed one; a combination without it never gets one made up here. */
export function jointText(p: number | null | undefined, method: string | undefined): string | null {
  if (method === "not_computed" || p === null || p === undefined) return null;
  return fmtPct(p, 1);
}

export function methodName(method: string | undefined): string {
  if (method === "product_independent") return t("parlaylab.history.method_product_independent");
  if (method === "not_computed") return t("parlaylab.history.method_not_computed");
  return method ?? DASH;
}

export function bandName(band: string): string {
  return band === "lt2_5" ||
    band === "2_5_to_5" ||
    band === "5_to_10" ||
    band === "10_to_25" ||
    band === "ge25"
    ? t(`parlaylab.group.band.${band}`)
    : band;
}

export function structureName(v: string): string {
  return v === "distinct" || v === "same_match" ? t(`parlaylab.group.structure.${v}`) : v;
}

export function scopeName(v: string): string {
  return v === "same_day" || v === "multiday" ? t(`parlaylab.group.scope.${v}`) : v;
}

/** The dimensions of a group's key, as short labels in a fixed order (the eligible flag first: it is never mixed). */
export function keyParts(key: LabGroupKey): string[] {
  if (key.all) return [t("parlaylab.group.all")];
  const parts: string[] = [];
  if (key.eligible !== undefined)
    parts.push(key.eligible ? t("parlaylab.group.eligible") : t("parlaylab.group.exploratory"));
  if (key.n_legs !== undefined) parts.push(t("parlaylab.group.legs", { count: key.n_legs }));
  if (key.structure !== undefined) parts.push(structureName(key.structure));
  if (key.scope !== undefined) parts.push(scopeName(key.scope));
  if (key.band !== undefined) parts.push(bandName(key.band));
  return parts;
}

export function rungName(rung: string): string {
  return rung === "registrada" ||
    rung === "observacion" ||
    rung === "exploratoria" ||
    rung === "sustentada" ||
    rung === "no_sustentada"
    ? t(`parlaylab.rung.${rung}`)
    : rung;
}

export function modeName(mode: string | undefined): string {
  return mode === "off" || mode === "shadow" || mode === "on"
    ? t(`parlaylab.mode.${mode}`)
    : t("parlaylab.mode.unknown");
}

export function noDataReason(
  nd: LabNoData | string | null | undefined,
  reason?: string | null,
): string | null {
  if (typeof nd === "string") return nd;
  return nd?.reason ?? nd?.note ?? reason ?? null;
}

/** A block with nothing to show: the laboratory is off or young. */
export function isEmpty(
  d: { available: boolean; no_data?: LabNoData | string | null } | undefined,
): boolean {
  return !d || d.available === false || (d.no_data !== null && d.no_data !== undefined);
}

export function resultName(result: string | null | undefined): string {
  if (result === "won" || result === "lost" || result === "void")
    return t(`parlaylab.history.${result}`);
  return t("parlaylab.history.pending");
}

export function stoppedByName(v: string): string {
  return v === "quota" || v === "time" || v === "pool" || v === "exhausted" || v === "error"
    ? t(`parlaylab.generation.stopped.${v}`)
    : v;
}

export function bytesText(n: number): string {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${localFixed(n / 1024, 1)} KB`;
  return `${localFixed(n / (1024 * 1024), 1)} MB`;
}
