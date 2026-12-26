/**
 * The expected table on a competition's page (plan PM, PM-09-06; BE-124; lámina I07 «Tablas», approved by the owner on
 * 18-dic-2026; UX-333): what may be drawn, and how its numbers read. Only an answer `ok` for a league whose xG the matrix grades B or
 * better (`visible`) and with rows draws anything; it is never a forecast nor a signal of value, and the page says so.
 */
import type { Envelope } from "@/lib/api/v1/types";
import type { ExpectedRow, ExpectedTableOut } from "@/lib/api/v1/types_expected";
import { localFixed } from "@/lib/i18n/format";

function finite(v: unknown): v is number {
  return typeof v === "number" && Number.isFinite(v);
}

function sound(r: ExpectedRow): boolean {
  return (
    [r.matches, r.xpts, r.margin95, r.points, r.xg_for, r.xg_against].every(finite) && r.matches > 0
  );
}

/** The table to draw, or null: `ok`, `visible` and every row with its numbers. */
export function expectedToShow(
  answer: Envelope<ExpectedTableOut> | undefined,
): ExpectedTableOut | null {
  if (!answer || answer.status !== "ok" || !answer.data) return null;
  const d = answer.data;
  if (d.visibility !== "visible" || d.rows.length === 0 || !d.rows.every(sound)) return null;
  return d;
}

/** Whether the points it got fall outside what chance alone explains (the 95 % margin of its expected points). */
export function outsideMargin(r: ExpectedRow): boolean {
  return Math.abs(r.points - r.xpts) > r.margin95;
}

/**
 * The teams whose points stand out of what their chances give, on each side, the furthest first (UX-511). A team inside its margin is not
 * named: chance alone explains the difference.
 */
export function standOut(rows: readonly ExpectedRow[]): {
  above: ExpectedRow[];
  below: ExpectedRow[];
} {
  const out = rows.filter(outsideMargin);
  const gap = (r: ExpectedRow) => r.points - r.xpts;
  return {
    above: out.filter((r) => gap(r) > 0).sort((a, b) => gap(b) - gap(a)),
    below: out.filter((r) => gap(r) < 0).sort((a, b) => gap(a) - gap(b)),
  };
}

/** One decimal in the reader's language («37,8»). */
export function oneDecimal(v: number): string {
  return localFixed(v, 1);
}

/** One decimal with its sign («+6,2», «−10,8», «0,0»). */
export function signedDecimal(v: number): string {
  const s = localFixed(Math.abs(v), 1);
  if (Math.round(v * 10) === 0) return localFixed(0, 1);
  return v > 0 ? `+${s}` : `\u2212${s}`;
}
