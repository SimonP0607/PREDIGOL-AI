/**
 * «Si tomas lo mejor de cada casa» (lámina C02): the margin of the best price of each selection taken together, against each
 * bookmaker's own. Plain arithmetic on the prices shown (Σ 1/price − 1); no model and no probability of PrediGol.
 */
import type { CompareGrid } from "../explorer/compare";

export interface BestMargin {
  combined: number;
  from: number;
  to: number;
}

export function bestMargin(grid: CompareGrid): BestMargin | null {
  const cols = grid.selections.length;
  if (cols < 2 || grid.rows.length < 2) return null;
  let sum = 0;
  for (let i = 0; i < cols; i++) {
    const best = Math.max(...grid.rows.map((r) => Number(r.cells[i]?.odds ?? 0)));
    if (!(best > 1)) return null;
    sum += 1 / best;
  }
  const own = grid.rows.map((r) => r.margin).filter((m): m is number => m !== null);
  if (own.length === 0) return null;
  return { combined: sum - 1, from: Math.min(...own), to: Math.max(...own) };
}
