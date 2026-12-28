/**
 * Words and numbers of the advanced statistics (plan EA): how a figure, a missing value or a percentile reads. Pure.
 */
import { t } from "@/lib/i18n";
import { localFixed } from "@/lib/i18n/format";
import { isMissing, type Maybe, type Missing } from "@/lib/api/v1/types_intelligence";
import type {
  RadarAxis,
  RadarKey,
  StatFigure,
  TrendColumn,
  TrendRow,
} from "@/lib/api/v1/types_stats";

/** A number in the reader's language, or the dash for a value that is not there. */
export function num(v: Maybe<number> | null | undefined, digits = 2): string {
  if (v === null || v === undefined || isMissing(v)) return "—";
  return localFixed(v, digits);
}

export function pct(v: Maybe<number> | null | undefined, digits = 0): string {
  if (v === null || v === undefined || isMissing(v)) return "—";
  return `${localFixed(v, digits)}\u00a0%`;
}

/** Why a value is missing, in words. */
export function missingText(m: Missing): string {
  if (m.missing_reason === "muestra_insuficiente")
    return t("stats.missing.muestra_insuficiente", {
      sample: m.sample ?? 0,
      min: m.min_sample ?? 0,
    });
  if (m.missing_reason === "sin_cobertura") return t("stats.missing.sin_cobertura");
  if (m.missing_reason === "no_entregado") return t("stats.missing.no_entregado");
  return t("stats.missing.sin_datos");
}

/**
 * A figure its league does not write down (no match brought it, or too few): a row of it says «—» in every team of that league, so it is
 * not drawn (UX-557). A short sample is another thing: it says how many matches there are, and the figure comes.
 */
export function unmeasured(f: StatFigure | undefined): boolean {
  return (
    !f ||
    (isMissing(f.value) &&
      (f.value.missing_reason === "sin_datos" || f.value.missing_reason === "sin_cobertura"))
  );
}

const RADAR_ORDER: readonly RadarKey[] = [
  "ataque",
  "pegada",
  "volumen",
  "presencia",
  "defensa",
  "disciplina",
];

/** The axes at least one of the sides has, in their order. None: a league without match figures, whose card is not drawn (UX-557). */
export function toldAxes(sides: readonly { axes: readonly RadarAxis[] }[]): RadarKey[] {
  return RADAR_ORDER.filter((key) =>
    sides.some((s) => s.axes.some((a) => a.key === key && !isMissing(a.percentile))),
  );
}

/** A rate of the matches it names: at least half of them say it. «10 córners o más, 1 de 1» of ten matches is not what repeats (UX-559). */
export function repeats(row: Pick<TrendRow, "n">, matches: number): boolean {
  return row.n > 0 && 2 * row.n >= matches;
}

/** «En casa, fuera y como favorito», or without the last where no house said who was: a league without odds (UX-559). */
export function matrixTitle(columns: readonly Pick<TrendColumn, "context">[]): string {
  const favorite = columns.some((c) => c.context === "favorite");
  return t(favorite ? "stats.matrixTitle" : "stats.matrixTitlePlaces");
}

/**
 * The table of what repeats, with what its matches say: a row or a column of nothing but dashes is not drawn (UX-559), nor a row that
 * all the matches together do not say and one of its places does, with a single match («— · — · 0 de 1», UX-562).
 */
export function toldMatrix(
  columns: readonly TrendColumn[],
  keys: readonly string[],
): { columns: TrendColumn[]; keys: string[] } {
  const told = columns
    .map((c) => ({
      ...c,
      rows: c.rows.filter((r) => keys.includes(r.key) && repeats(r, c.matches)),
    }))
    .filter((c) => c.rows.length > 0);
  const all = told.filter((c) => c.context === "all");
  return {
    columns: told,
    keys: keys.filter((key) =>
      (all.length > 0 ? all : told).some((c) => c.rows.some((r) => r.key === key)),
    ),
  };
}

export function figName(key: string): string {
  return t(`stats.fig.${key}`);
}

/** The figure's value with its unit's digits: a proportion with one decimal, a rate with two. */
export function figValue(f: StatFigure): string {
  if (isMissing(f.value)) return "—";
  return f.unit === "porcentaje" ? pct(f.value, 1) : num(f.value, 2);
}

/**
 * The figures of a player that have where to be put: the band of his position in the league (UX-562). A league with few sheets has none,
 * and its rows were a loose dot on an empty rail with «0,00» beside ten goals: they said a comparison there was not.
 */
export function banded<T extends Pick<StatFigure, "value" | "distribution">>(
  figures: readonly T[],
): T[] {
  return figures.filter((f) => !isMissing(f.distribution) && !isMissing(f.value));
}

/** The percentile oriented so that higher is better (a «less is better» figure turns round); null when there is none. */
export function goodness(f: StatFigure): number | null {
  if (isMissing(f.percentile)) return null;
  return f.better === "menos" ? 100 - f.percentile : f.percentile;
}
