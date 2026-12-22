/**
 * «Dificultad del calendario» in a team's profile (plan PM, PM-08-05; BE-123; lámina I05, approved by the owner on 18-dic-2026;
 * UX-332): what may be drawn of the difficulty of its coming matches, and how. The index is the mean Elo of the next rivals as the
 * team faces them, with its 95 % interval; it is read against the mean of its league, never turned into labels («muy alta») the
 * contract does not have. An answer that is not `ok`, an index the API could not compute and a state `sin_partidos` draw nothing.
 */
import type { Envelope } from "@/lib/api/v1/types";
import type { ScheduleDifficultyOut } from "@/lib/api/v1/types_difficulty";
import { localInt } from "@/lib/i18n/format";

export type LeagueSide = "inside" | "above" | "below";
export type DifficultySentence = "above" | "below" | "inside" | "gapOnly";

export interface DifficultyView {
  data: ScheduleDifficultyOut;
  index: number;
  /** The 95 % interval, or null when the API has none (some rival's movement unknown). */
  low: number | null;
  high: number | null;
  /** The league's mean, or null when the team plays in no league or it has no ratings. */
  mean: number | null;
  /** Index minus the league's mean, in Elo points. */
  gap: number | null;
  /** Where the league's mean falls against the interval. */
  side: LeagueSide | null;
  sentence: DifficultySentence | null;
  /** The axis of the chart, in Elo points. */
  axis: [number, number];
  /** The rivals rated on few matches (`pocas_partidas`), by name. */
  few: string[];
}

function finite(v: unknown): v is number {
  return typeof v === "number" && Number.isFinite(v);
}

/** An axis a little wider than everything drawn, on round numbers (50 Elo points). */
export function difficultyAxis(values: readonly number[]): [number, number] {
  const lo = Math.min(...values);
  const hi = Math.max(...values);
  const pad = Math.max(25, (hi - lo) * 0.1);
  return [Math.floor((lo - pad) / 50) * 50, Math.ceil((hi + pad) / 50) * 50];
}

/** The block to draw, or null: an answer `ok` with an index computed from at least one rated rival. */
export function difficultyToShow(
  answer: Envelope<ScheduleDifficultyOut> | undefined,
): DifficultyView | null {
  if (!answer || answer.status !== "ok" || !answer.data) return null;
  const data = answer.data;
  const d = data.difficulty;
  if (!d || d.state === "sin_partidos" || !finite(d.index) || d.n < 1) return null;
  const [l, h] = d.interval95 ?? [];
  const sound = finite(l) && finite(h) && l <= d.index && d.index <= h;
  const low = sound ? l : null;
  const high = sound ? h : null;
  const mean = finite(data.league?.mean) ? (data.league?.mean ?? null) : null;
  const gap = mean === null ? null : d.index - mean;
  let side: LeagueSide | null = null;
  if (mean !== null && low !== null && high !== null)
    side = mean < low ? "below" : mean > high ? "above" : "inside";
  let sentence: DifficultySentence | null = null;
  if (gap !== null)
    sentence =
      side === "below"
        ? "above"
        : side === "above"
          ? "below"
          : side === "inside"
            ? "inside"
            : "gapOnly";
  const faced = data.rivals.map((r) => r.elo_faced).filter(finite);
  const axis = difficultyAxis([
    d.index,
    ...faced,
    ...(low !== null && high !== null ? [low, high] : []),
    ...(mean !== null ? [mean] : []),
  ]);
  const few = data.rivals.filter((r) => r.flag === "pocas_partidas").map((r) => r.opponent.name);
  return { data, index: d.index, low, high, mean, gap, side, sentence, axis, few };
}

/** An Elo number as the reader reads it: whole points («1562»). */
export function eloNumber(v: number): string {
  return localInt(Math.round(v));
}

/** A gap in Elo points with its sign: «+50», «−40», «0». */
export function gapNumber(v: number): string {
  const n = Math.round(v);
  if (n > 0) return `+${localInt(n)}`;
  if (n < 0) return `\u2212${localInt(-n)}`;
  return "0";
}
