/** How a squad sorts by column (UX-339, UX-350). */
import type { PlayerSummary } from "@/lib/api/v1/types_center";

export type SquadSort = "apps" | "minutes" | "goals" | "assists" | "rating";

function ratingNumber(p: PlayerSummary): number | null {
  if (p.avg_rating === null || p.avg_rating === undefined) return null;
  const n = Number(p.avg_rating);
  return Number.isFinite(n) && n > 0 ? n : null;
}

/** A sortable column's figure; null when the API does not tell (sorted last, never read as 0). */
export function squadFigure(p: PlayerSummary, col: SquadSort): number | null {
  if (col === "apps") return p.apps;
  if (col === "minutes") return p.minutes;
  if (col === "goals") return p.goals;
  if (col === "assists") return p.assists;
  return ratingNumber(p);
}

/** Somebody of the squad has done something: without it, the table is a list of names. */
export function measured(players: readonly PlayerSummary[]): boolean {
  return players.some((p) => (p.apps ?? 0) > 0 || (p.goals ?? 0) > 0 || (p.assists ?? 0) > 0);
}

/** A team's players sorted by a column, highest first; a figure the API does not tell goes last; ties by name. */
export function sortSquad(players: readonly PlayerSummary[], col: SquadSort): PlayerSummary[] {
  return [...players].sort((a, b) => {
    const x = squadFigure(a, col);
    const y = squadFigure(b, col);
    if (x === null && y === null) return a.name.localeCompare(b.name);
    if (x === null) return 1;
    if (y === null) return -1;
    return y - x || a.name.localeCompare(b.name);
  });
}
