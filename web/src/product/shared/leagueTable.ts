/**
 * A table nobody has played in (UX-628). When a league draws its next season, the provider gives its table with every club at nought and
 * numbers them all the same: on 31-dec-2026 the page of Atlético Nacional said «Liga BetPlay · 7.º», three weeks before the season began.
 * Until the first match is played there is no place to tell: a league shows how its last season ended, and a club and a match say nothing.
 */
import { useQuery } from "@tanstack/react-query";
import { live } from "@/lib/api/v1/queries";
import type { CompetitionTable, MatchCenter } from "@/lib/api/v1/types_center";

interface Row {
  played: number;
}

/** Every club of it is at nought: its order is not a classification. */
export function untouched(rows: readonly Row[]): boolean {
  return rows.length > 0 && rows.every((r) => r.played === 0);
}

const rowsOf = (t: { tables?: { rows: Row[] }[]; rows: Row[] }): Row[] =>
  t.tables?.length ? t.tables.flatMap((x) => x.rows) : t.rows;

/** The season that has begun, when the newest has not: the one before it. */
export function seasonBefore(table: CompetitionTable | null | undefined): number | undefined {
  if (!table || !untouched(rowsOf(table))) return undefined;
  const before = (table.seasons ?? []).filter((s) => s < table.season);
  return before.length ? Math.max(...before) : undefined;
}

/** A league's table to read: its newest one or, while nobody has played in that season, the last one's. A season asked for is given as it is. */
export function useLeagueTable(id: string, season?: number) {
  const asked = useQuery(live.standings(id, season));
  const before = season === undefined ? seasonBefore(asked.data?.data) : undefined;
  const last = useQuery({ ...live.standings(id, before), enabled: before !== undefined });
  const kept = before !== undefined && (last.isPending || !!last.data?.data);
  return { table: kept ? last : asked, begun: !kept };
}

/** Why a match has no table: its season has not begun. */
export const NOT_BEGUN = "season_not_begun";

/** A match's centre without the table of a season that has not begun: none of its blocks tells a place nobody has. */
export function withoutUntouched(center: MatchCenter): MatchCenter {
  const rows = center.standings_tables?.length
    ? center.standings_tables.flatMap((x) => x.rows)
    : center.standings.status === "ok"
      ? center.standings.data
      : [];
  if (!untouched(rows)) return center;
  return {
    ...center,
    standings: { ...center.standings, status: "empty", data: [], code: NOT_BEGUN },
    standings_tables: [],
  };
}
