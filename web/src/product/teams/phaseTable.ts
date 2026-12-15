/** The phase table of a club's profile, apart from the profile's model so the first visit's JS does not carry it. */
import type { MatchSummary } from "@/lib/api/v1/types";
import type { CompetitionTable, StandingsTable, TableRow } from "@/lib/api/v1/types_center";
import { excerpt } from "./model";

/** The table the profile shows: the phase the team is playing now, never the season's first table by default. */
export interface PhaseTable {
  table: StandingsTable | null;
  rows: TableRow[];
  /** The provider put two or more groups in one table and the team's own group was read from its rivals of that phase. */
  grouped: boolean;
  /** The provider mixes groups in this table and the team's group could not be told apart: no rows rather than a wrong table. */
  unresolved: boolean;
}

const sameStage = (round: string | null, stage: string | null) =>
  !!round && !!stage && (round === stage || round.startsWith(`${stage} - `));

/**
 * The phase table of a team (fifth audit, Bucaramanga): the table of the current stage that has the team, else the stage of its
 * latest match, else its last full table; the deprecated flat `rows` only when the answer has no `tables`. A group stage whose
 * groups come mixed in one table (ranks 1 to 4 twice) is cut to the team and the rivals it met in that stage, which is the
 * group; when that cannot be read the result says so instead of showing eight teams as one group.
 */
export function phaseTable(
  ct: CompetitionTable,
  teamId: number,
  matches: readonly MatchSummary[],
): PhaseTable {
  const has = (t: StandingsTable) => t.rows.some((r) => r.team_id === teamId);
  const tables = (ct.tables ?? []).filter(has);
  if (tables.length === 0)
    return { table: null, rows: excerpt(ct.rows, teamId), grouped: false, unresolved: false };
  const latest = [...matches]
    .filter((m) => m.round)
    .sort((a, b) => b.kickoff_at.localeCompare(a.kickoff_at));
  const byMatch = latest
    .map((m) => tables.find((t) => sameStage(m.round, t.stage)))
    .find((t) => t !== undefined);
  const table =
    tables.find((t) => t.is_current) ??
    byMatch ??
    tables.filter((t) => t.kind !== "aggregate").at(-1) ??
    tables.at(-1)!;
  if (mixedGroups(table.rows)) {
    const rows = groupRows(table.rows, table.stage, teamId, matches);
    return rows
      ? { table, rows, grouped: true, unresolved: false }
      : { table, rows: [], grouped: false, unresolved: true };
  }
  const rows = table.rows.length <= 8 ? [...table.rows] : excerpt(table.rows, teamId);
  return { table, rows: rows.sort((a, b) => a.rank - b.rank), grouped: false, unresolved: false };
}

/** A table whose provider put two or more groups together: the same rank more than once. */
export function mixedGroups(rows: readonly TableRow[]): boolean {
  return new Set(rows.map((r) => r.rank)).size < rows.length;
}

/** The team's own group of a mixed table: the team and every rival it met in that stage; null when that cannot be told. */
export function groupRows(
  rows: readonly TableRow[],
  stage: string | null,
  teamId: number,
  matches: readonly MatchSummary[],
): TableRow[] | null {
  const ids = new Set<number>([teamId]);
  for (const m of matches)
    if (sameStage(m.round, stage) && (m.home.id === teamId || m.away.id === teamId))
      ids.add(m.home.id === teamId ? m.away.id : m.home.id);
  const out = rows.filter((r) => ids.has(r.team_id)).sort((a, b) => a.rank - b.rank);
  return out.length >= 2 ? out : null;
}

/**
 * IA-348 (11-dic-2026): the groups of a table whose provider put them together - the two cuadrangulares of the Liga BetPlay come as
 * ONE table, both named «Clausura - Quadrangular», ranks 1 to 4 twice - for the competition's own page, which has no team to cut the
 * table around. A group is the teams that met in that stage, joined match by match (played or scheduled). Null unless that tells
 * the groups apart cleanly: two or more groups, every row in one, each ranked 1 to N once. The table then stays as the provider
 * sent it. The groups keep the provider's order (the group of its first row first) and are given no name it did not give.
 */
export function splitGroups(
  rows: readonly TableRow[],
  stage: string | null,
  matches: readonly MatchSummary[],
): TableRow[][] | null {
  if (!mixedGroups(rows)) return null;
  const ids = new Set(rows.map((r) => r.team_id));
  const parent = new Map<number, number>([...ids].map((id) => [id, id]));
  const root = (id: number): number => {
    let r = id;
    while (parent.get(r) !== r) r = parent.get(r)!;
    parent.set(id, r);
    return r;
  };
  for (const m of matches)
    if (sameStage(m.round, stage) && ids.has(m.home.id) && ids.has(m.away.id))
      parent.set(root(m.home.id), root(m.away.id));
  const groups = new Map<number, TableRow[]>();
  for (const r of rows) {
    const g = root(r.team_id);
    groups.set(g, [...(groups.get(g) ?? []), r]);
  }
  const out = [...groups.values()].map((g) => [...g].sort((a, b) => a.rank - b.rank));
  if (out.length < 2) return null;
  const clean = out.every((g) => g.every((r, i) => r.rank === i + 1));
  return clean ? out : null;
}

const STAGE_WORDS: Array<[RegExp, string]> = [
  [/Quadrangular/i, "Cuadrangular"],
  [/Regular Season/i, "Fase regular"],
  [/Play[- ]?Offs?/i, "Playoffs"],
  [/Group Stage/i, "Fase de grupos"],
  [/Group/i, "Grupo"],
  [/Quarter-finals/i, "Cuartos de final"],
  [/Semi-finals/i, "Semifinales"],
  [/Final/i, "Final"],
  [/Championship Round/i, "Grupo por el título"],
  [/Relegation Round/i, "Grupo por la permanencia"],
];

/** A stage label of the provider in the reader's words when it is Spanish («Clausura - Quadrangular» -> «Clausura · Cuadrangular»). */
export function stageLabel(stage: string, spanish: boolean): string {
  const parts = stage.split(" - ").map((p) => p.trim());
  if (!spanish) return parts.join(" · ");
  return parts
    .map((p) => {
      for (const [re, word] of STAGE_WORDS) if (re.test(p)) return p.replace(re, word);
      return p;
    })
    .join(" · ");
}

/** What a row's mark says (UX-325): it qualifies or goes up, it plays a promotion or relegation play-off, or it goes down. */
export type ZoneMark = "up" | "playoff" | "down";

/**
 * The mark of a table row from the provider's own description of it (API-Football: «Promotion - Champions League (League phase)»,
 * «Relegation - National League», «Ligue 2 (Relegation)», «Serie B (Play Out)»). Before UX-325 every described row carried the
 * same green mark, under «Clasifica o asciende según el reglamento»: false for the rows that go down, and the marks are the
 * provider's, not the regulation's (Intelligence, 14-dic). A promotion is up whatever its brackets say («Promotion - Bundesliga
 * (Relegation)» is the second division's play-off up); a relegation round, group or play-off is a play-off, not a drop; an
 * unknown description that is neither is an upward mark (a title play-off, a continental stage), as it was. Null: no description.
 */
export function zoneMark(description: string | null | undefined): ZoneMark | null {
  const d = (description ?? "").trim();
  if (!d) return null;
  if (/^promotion\b/i.test(d)) return "up";
  const roundOrPlayoff = /play[\s-]?offs?\b|play[\s-]?outs?\b|\bround\b|\bgroup\b|\bpool\b/i;
  if (/^relegation\b/i.test(d)) return roundOrPlayoff.test(d) ? "playoff" : "down";
  if (/\(relegation|play[\s-]?outs?\b/i.test(d)) return "playoff";
  return "up";
}
