/**
 * Which international spot a place in the table is (second audit, Análisis): «Champions League», «Europa League»,
 * «Conference League», «Libertadores» or «Sudamericana» instead of «plazas internacionales». It is read from the zone the
 * provider already writes on each row of the table («Promotion - Champions League»); nothing is inferred from the position, and
 * a table whose rows say nothing of the kind has no spots (the text then falls back to the general one).
 */
import type { StandingLine, StandingsTable, TableRow } from "@/lib/api/v1/types_center";
import { matchTables } from "@/product/shared/standings";

const SPOTS: readonly { test: RegExp; name: string }[] = [
  { test: /conference/i, name: "Conference League" },
  { test: /\bchampions\b/i, name: "Champions League" },
  { test: /europa/i, name: "Europa League" },
  { test: /libertadores/i, name: "Copa Libertadores" },
  { test: /sudamericana|sulamericana/i, name: "Copa Sudamericana" },
];

/** The international competition a provider's zone names, or null when it is not one (a title, relegation, a playoff...). */
export function spotName(description: string | null | undefined): string | null {
  if (!description) return null;
  return SPOTS.find((s) => s.test.test(description))?.name ?? null;
}

export interface SpotMap {
  /** The spot the place itself is, or null. */
  at(rank: number): string | null;
  /** The spot a team at that place plays for: its own, or the nearest one above it. */
  toward(rank: number): string | null;
}

export const NO_SPOTS: SpotMap = { at: () => null, toward: () => null };

export function spotMapOf(rows: readonly Pick<TableRow, "rank" | "description">[]): SpotMap {
  const byRank = new Map<number, string>();
  for (const r of rows) {
    const name = spotName(r.description);
    if (name) byRank.set(r.rank, name);
  }
  if (byRank.size === 0) return NO_SPOTS;
  const ranks = [...byRank.keys()].sort((a, b) => a - b);
  return {
    at: (rank) => byRank.get(rank) ?? null,
    toward: (rank) => {
      const own = byRank.get(rank);
      if (own) return own;
      const above = ranks.filter((r) => r < rank);
      const nearest = above[above.length - 1];
      return nearest === undefined ? null : (byRank.get(nearest) ?? null);
    },
  };
}

/**
 * The place of each side in the match's own table, for the key figures (UX-600): the reading gives a side's place with what it plays for,
 * and a side with nothing near it came without one. Only a table of before the match, as the reading is.
 */
export interface TablePlaces {
  home: number | null;
  away: number | null;
}

export function placesOfMatch(lines: readonly StandingLine[]): TablePlaces {
  const of = (side: StandingLine["side"]) =>
    lines.find((l) => l.side === side && l.before_kickoff)?.rank ?? null;
  return { home: of("home"), away: of("away") };
}

/** The spots of the table the match's two rows come from (the first of them when the match has several). */
export function spotMapOfMatch(
  lines: readonly StandingLine[],
  tables: StandingsTable[] | undefined,
): SpotMap {
  const [table] = matchTables([...lines], tables);
  return table ? spotMapOf(table.rows) : NO_SPOTS;
}
