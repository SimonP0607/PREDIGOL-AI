/**
 * The block «Árbitro designado» (plan PM, PM-08-02; BE-122; lámina I03; UX-330): what may be drawn of the referee's figures, and
 * how. Only what the API marks `visible` and sends with its numbers is drawn: a figure the matrix does not grade B or better, a
 * referee the provider has not named or the identity has not placed, and an answer `not_available` draw nothing. Never a referee
 * crossed with a team (the contract has no such figure).
 */
import type { Envelope } from "@/lib/api/v1/types";
import type { RefereeBlockOut, RefereeFigure } from "@/lib/api/v1/types_referees";
import { localFixed, localPct } from "@/lib/i18n/format";

export interface ShownFigure {
  figure: RefereeFigure;
  value: number;
  low: number;
  high: number;
  /** His league's figure in the same window; null when the API has none. */
  league: number | null;
  /** The axis runs from 0 to this. */
  max: number;
}

function finite(v: unknown): v is number {
  return typeof v === "number" && Number.isFinite(v);
}

/** Where the axis ends: a little past the largest number drawn, so nothing touches the edge. */
export function axisMax(kind: RefereeFigure["kind"], values: readonly number[]): number {
  const hi = Math.max(0, ...values);
  if (kind === "rate") return Math.max(2, Math.ceil(hi * 1.25));
  return Math.min(1, Math.max(0.4, Math.ceil(hi * 1.25 * 10) / 10));
}

/** The figures to draw, in the API's order: visible, with a value and its 95 % interval. */
export function shownFigures(block: RefereeBlockOut): ShownFigure[] {
  const out: ShownFigure[] = [];
  for (const f of block.figures) {
    if (block.visibility[f.key] !== "visible" || f.state === "sin_datos") continue;
    const [low, high] = f.interval95 ?? [];
    if (!finite(f.value) || !finite(low) || !finite(high) || low > high) continue;
    const league = finite(f.league.value) ? f.league.value : null;
    out.push({
      figure: f,
      value: f.value,
      low,
      high,
      league,
      max: axisMax(f.kind, [f.value, high, league ?? 0]),
    });
  }
  return out;
}

/** The block to draw, or null: an answer `ok`, a referee named and placed, and at least one figure to show. */
export function refereeToShow(
  answer: Envelope<RefereeBlockOut> | undefined,
): { block: RefereeBlockOut; figures: ShownFigure[] } | null {
  if (!answer || answer.status !== "ok") return null;
  const block = answer.data;
  if (!block || block.state !== "construido" || !block.referee?.name) return null;
  const figures = shownFigures(block);
  return figures.length > 0 ? { block, figures } : null;
}

/** A rate per match with one decimal («3,9»); a share as a whole percent («21 %»). */
export function figureNumber(kind: RefereeFigure["kind"], v: number): string {
  return kind === "rate" ? localFixed(v, 1) : localPct(v, 0);
}

/** Where his league falls against his interval. */
export function leagueSide(f: ShownFigure): "inside" | "above" | "below" | null {
  if (f.league === null) return null;
  if (f.league < f.low) return "below";
  if (f.league > f.high) return "above";
  return "inside";
}
