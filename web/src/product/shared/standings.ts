/**
 * A competition season's tables kept apart: sections by stage (Apertura, Clausura, a group stage,
 * an annual aggregate), and a row's all / home / away figures. The API maps each table to the
 * stage it ranks (fbi.competitions.phases); nothing here guesses a phase from a label.
 */
import type {
  CompetitionTable,
  StandingLine,
  StandingsTable,
  TableKind,
  TableRow,
  TableSplit,
} from "@/lib/api/v1/types_center";

export type Split = "all" | "home" | "away";

export interface Figures {
  played: number;
  wins: number;
  draws: number;
  losses: number;
  goalsFor: number;
  goalsAgainst: number;
  goalDiff: number;
  points: number;
}

export interface RankedRow {
  rank: number;
  row: TableRow;
  figures: Figures;
}

function fromSplit(s: TableSplit | null | undefined): Figures | null {
  if (!s || s.played === null) return null;
  const wins = s.wins ?? 0;
  const draws = s.draws ?? 0;
  const gf = s.goals_for ?? 0;
  const ga = s.goals_against ?? 0;
  return {
    played: s.played,
    wins,
    draws,
    losses: s.losses ?? 0,
    goalsFor: gf,
    goalsAgainst: ga,
    goalDiff: gf - ga,
    points: 3 * wins + draws,
  };
}

/** A row's figures for all games, or its home or away games only (null when the provider gave none). */
export function figures(r: TableRow, split: Split): Figures | null {
  if (split === "home") return fromSplit(r.home);
  if (split === "away") return fromSplit(r.away);
  return {
    played: r.played,
    wins: r.wins,
    draws: r.draws,
    losses: r.losses,
    goalsFor: r.goals_for,
    goalsAgainst: r.goals_against,
    goalDiff: r.goals_diff ?? r.goals_for - r.goals_against,
    points: r.points,
  };
}

/**
 * The rows in order: the provider's rank for all games; for home or away games, ranked by points,
 * goal difference, goals scored (the provider ranks only the whole table), ties keeping its order.
 */
export function rankedRows(rows: TableRow[], split: Split): RankedRow[] {
  const withFigures = rows
    .map((row) => ({ row, figures: figures(row, split) }))
    .filter((x): x is { row: TableRow; figures: Figures } => x.figures !== null);
  if (split === "all") {
    return [...withFigures]
      .sort((a, b) => a.row.rank - b.row.rank)
      .map((x) => ({ rank: x.row.rank, ...x }));
  }
  const sorted = [...withFigures].sort(
    (a, b) =>
      b.figures.points - a.figures.points ||
      b.figures.goalDiff - a.figures.goalDiff ||
      b.figures.goalsFor - a.figures.goalsFor ||
      a.row.rank - b.row.rank,
  );
  return sorted.map((x, i) => ({ rank: i + 1, ...x }));
}

export interface Docked {
  row: TableRow;
  /** How many. */
  points: number;
}

/**
 * The clubs of a table with points taken away (UX-574): their wins and draws give more than it says. 13 of our leagues had one on 28 Dec
 * 2026, up to eleven points, and the page did not say why a club stood where it stood. A phase that starts with half of the points, or
 * with those of another, counts otherwise: there hardly a row adds up, and nobody is named.
 */
export function dockedIn(rows: readonly TableRow[]): Docked[] {
  const gaps = rows
    .filter((r) => r.played > 0)
    .map((row) => ({ row, points: 3 * row.wins + row.draws - row.points }));
  const off = gaps.filter((g) => g.points !== 0);
  if (off.some((g) => g.points < 0) || off.length > 0.75 * gaps.length) return [];
  return off.sort((a, b) => a.row.rank - b.row.rank);
}

export function hasSplits(rows: TableRow[]): boolean {
  return rows.some((r) => (r.home?.played ?? null) !== null || (r.away?.played ?? null) !== null);
}

function complete(s: TableSplit | null | undefined): boolean {
  if (!s) return false;
  return [s.played, s.wins, s.draws, s.losses, s.goals_for, s.goals_against].every(
    (n) => typeof n === "number" && Number.isFinite(n) && n >= 0,
  );
}

/**
 * Whether every row brings its home and away games complete (UX-331): only then may a reader's page offer «Local» and
 * «Visitante», so a side never shows half a table (`rankedRows` leaves out a row without that side).
 */
export function hasCompleteSplits(rows: TableRow[]): boolean {
  return rows.length > 1 && rows.every((r) => complete(r.home) && complete(r.away));
}

export interface TableSection {
  /** The stage, or "aggregate:<stages>" / "other" for tables that rank no single stage. */
  id: string;
  stage: string | null;
  phase: string | null;
  kind: "stage" | "aggregate" | "other";
  current: boolean;
  tables: StandingsTable[];
}

/** Tables grouped by the stage they rank, in the API's order (stage order, then aggregates, then others). */
export function tableSections(t: CompetitionTable): TableSection[] {
  const tables = t.tables ?? [];
  const out: TableSection[] = [];
  const byId = new Map<string, TableSection>();
  for (const table of tables) {
    const kind: TableSection["kind"] =
      table.stage !== null ? "stage" : table.kind === "aggregate" ? "aggregate" : "other";
    const id =
      kind === "stage"
        ? `stage:${table.stage}`
        : kind === "aggregate"
          ? `aggregate:${table.stages.join("+")}:${table.key}`
          : "other";
    let section = byId.get(id);
    if (!section) {
      section = {
        id,
        stage: table.stage,
        phase: table.phase,
        kind,
        current: false,
        tables: [],
      };
      byId.set(id, section);
      out.push(section);
    }
    section.tables.push(table);
    section.current = section.current || table.is_current;
  }
  return out;
}

/** The groups of a league that splits, all played at the same time: the one for the title or, in a second division, for promotion. */
const TOP_HALVES = [/\bChampionship (?:Group|Round)$/, /\bPromotion (?:Group|Round)$/];
const LOWER_HALF = /\b(?:Relegation|Placement|Conference League) (?:Group|Round)$/;

/**
 * The section shown first: the stage being played, else the last stage with a table. Of a league that splits, never one of its lower
 * halves: the provider marks as current whichever half played last, and with the season over the last one in the list is who went down
 * (UX-393: the K League 1 and Ecuador's Liga Pro opened on their relegation group).
 */
export function defaultSection(sections: TableSection[]): string | null {
  const stages = sections.filter((s) => s.kind === "stage");
  const chosen = sections.find((s) => s.current) ?? stages[stages.length - 1] ?? sections[0];
  if (!chosen) return null;
  if (!LOWER_HALF.test(chosen.stage ?? "")) return chosen.id;
  const tops = TOP_HALVES.map((half) => stages.find((s) => half.test(s.stage ?? "")));
  return (tops.find((s) => s !== undefined) ?? chosen).id;
}

/** i18n key of a table kind's short label. */
export function kindKey(kind: TableKind): string {
  return `match.standings.kind.${kind}`;
}

/** The tables a Match Center's two rows come from, in their order: one, or each team's group. */
export function matchTables(
  lines: StandingLine[],
  tables: StandingsTable[] | undefined,
): StandingsTable[] {
  const keys = new Set(lines.map((l) => l.table_key).filter((k): k is string => !!k));
  return (tables ?? []).filter((t) => keys.has(t.key));
}
