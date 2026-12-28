/**
 * The player's sheets of one competition season (BE-126, `player-matches-v1`) read for láminas J03 (Partidos) and J04
 * (Estadísticas): the selector, the venue filter, the sums of a list, the families of figures and the splits. Pure: the
 * figures are the API's, never recomputed here, except the sums of a filtered list and the starts of a window.
 */
import type {
  FigureKey,
  PlayerMatchesOut,
  RatioKey,
  SeasonChoice,
  SheetMatch,
  SheetSplit,
  SplitFigure,
  SplitKey,
  SplitRatio,
} from "@/lib/api/v1/types_playermatches";
import type { PositionKey } from "./playerTabs";

export type Venue = "all" | "home" | "away";
export type Mode = "total" | "match" | "p90";
export type SheetWindow = "last5" | "last10" | "season";

export const VENUES: readonly Venue[] = ["all", "home", "away"];
export const MODES: readonly Mode[] = ["total", "match", "p90"];
export const WINDOWS: readonly SheetWindow[] = ["last5", "last10", "season"];
/** J03: the list opens with these many matches and a button for the rest. */
export const FIRST_PAGE = 10;
/** BE-133 (`scope=all`): his latest matches of every competition, the most the API gives; the form reads the first 10. */
export const ALL_LIMIT = 20;

export interface ChoiceRef {
  competitionId: number;
  season: number;
}

/** The answer is his latest matches of every competition (BE-133): an API before it answers one competition season. */
export function isAll(out: PlayerMatchesOut): boolean {
  return out.scope === "all";
}

export function choiceKey(c: { competition: { id: number }; season: number }): string {
  return `${c.competition.id}:${c.season}`;
}

export function refOf(c: SeasonChoice): ChoiceRef {
  return { competitionId: c.competition.id, season: c.season };
}

/** The choice the answer shows, or null when it shows none (no appearance with a sheet). */
export function shownChoice(out: PlayerMatchesOut): ChoiceRef | null {
  return out.competition && out.season !== null
    ? { competitionId: out.competition.id, season: out.season }
    : null;
}

export function venueMatches(rows: readonly SheetMatch[], venue: Venue): SheetMatch[] {
  return venue === "all" ? [...rows] : rows.filter((m) => m.venue === venue);
}

export interface SheetSum {
  matches: number;
  minutes: number;
  goals: number | null;
  assists: number | null;
  shots: number | null;
  onTarget: number | null;
  /** A goalkeeper's: the goals he let in only over the matches that say them. */
  saves: number | null;
  conceded: number | null;
  cleanSheets: number;
}

/** He kept goal the whole match and nobody scored against his team. */
export function cleanSheet(m: SheetMatch): boolean {
  return (m.minutes ?? 0) >= 90 && m.goals_against === 0 && m.figures.goals_conceded === 0;
}

/** At least half of them say it. One match of sixteen is not a list's shots, nor a column of its own. */
export function mostSay<T>(rows: readonly T[], say: (row: T) => unknown): boolean {
  const n = rows.filter((r) => say(r) !== null && say(r) !== undefined).length;
  return n > 0 && 2 * n >= rows.length;
}

/** A sum over the matches that measure the figure; null when most of them do not (not measured, never a 0). */
function sumOf(rows: readonly SheetMatch[], key: FigureKey): number | null {
  if (!mostSay(rows, (m) => m.figures[key])) return null;
  let total: number | null = null;
  for (const m of rows) {
    const v = m.figures[key];
    if (v !== null && v !== undefined) total = (total ?? 0) + v;
  }
  return total;
}

/** The line over a list of matches (J03): matches, minutes and his figures; a goalkeeper's are his own (UX-358). */
export function sheetSum(rows: readonly SheetMatch[]): SheetSum {
  return {
    matches: rows.length,
    minutes: rows.reduce((a, m) => a + (m.minutes ?? 0), 0),
    goals: sumOf(rows, "goals"),
    assists: sumOf(rows, "assists"),
    shots: sumOf(rows, "shots_total"),
    onTarget: sumOf(rows, "shots_on_target"),
    saves: sumOf(rows, "saves"),
    conceded: sumOf(rows, "goals_conceded"),
    cleanSheets: rows.filter(cleanSheet).length,
  };
}

export function splitOf(out: PlayerMatchesOut, key: SplitKey): SheetSplit | null {
  return out.splits.find((s) => s.key === key) ?? null;
}

/** The share of his matches that must say a figure for it to be his season's: the one a team's figures ask of its league (C-13). */
const ENOUGH = 0.8;
/** A percentage stands on this many matches, as a mean does on its minimum of minutes. */
const FEW = 5;

/** `measured` of the `matches` he played say it. Where nobody knows how many he played (UX-385), a figure is what it is. */
function enough(measured: number, matches: number | null): boolean {
  return !matches || measured >= ENOUGH * matches;
}

/**
 * A figure of a split, when enough of his matches say it (UX-558). A league that gives a player's sheet now and then said it of one match
 * of sixteen, and his season read «0 tiros» beside 10 goals. With too few there is no total, and a mean only from the minimum of minutes.
 */
export function figureOf(split: SheetSplit, key: FigureKey): SplitFigure | null {
  const f = split.figures.find((x) => x.key === key) ?? null;
  if (!f || enough(f.matches_with_data, split.matches)) return f;
  return f.short_sample ? null : { ...f, total: null };
}

export function ratioOf(split: SheetSplit, key: RatioKey): SplitRatio | null {
  const r = split.ratios.find((x) => x.key === key) ?? null;
  if (!r || enough(r.matches_with_data, split.matches)) return r;
  return r.matches_with_data < FEW ? null : r;
}

/** How many matches he played is known. Where too many do not tell who did (UX-385), only what he did in all of them is. */
export function whole(out: PlayerMatchesOut): boolean {
  return out.splits.every((s) => s.matches !== null);
}

/** The figure of a mode: the total, the mean per match or per 90; null when not measured. */
export function modeValue(f: SplitFigure, mode: Mode): number | null {
  return mode === "total" ? f.total : mode === "match" ? f.per_match : f.per90;
}

/** His starts in a window: the newest matches come first, so the last 5 are the first 5. */
export function startsIn(out: PlayerMatchesOut, window: SheetWindow): number {
  const rows =
    window === "season" ? out.matches : out.matches.slice(0, window === "last5" ? 5 : 10);
  return rows.filter((m) => m.started).length;
}

/** A cell of a family: a count (in every mode, or always in total) or a percentage with its terms. */
export type Cell =
  | { kind: "count"; key: FigureKey; totalOnly?: boolean; of?: RatioKey | FigureKey[] }
  | { kind: "ratio"; key: RatioKey; asRate?: boolean };

export type FamilyKey =
  "attack" | "goalkeeping" | "creation" | "duels" | "defence" | "discipline" | "penalties";

export interface Family {
  key: FamilyKey;
  cells: Cell[];
}

const ATTACK: Family = {
  key: "attack",
  cells: [
    { kind: "count", key: "goals" },
    { kind: "count", key: "shots_total" },
    { kind: "count", key: "shots_on_target" },
    { kind: "ratio", key: "shots_on_target_pct" },
    { kind: "ratio", key: "conversion_pct", asRate: true },
  ],
};

const GOALKEEPING: Family = {
  key: "goalkeeping",
  cells: [
    { kind: "count", key: "saves" },
    { kind: "ratio", key: "save_pct" },
    { kind: "count", key: "goals_conceded" },
    { kind: "count", key: "penalties_saved", totalOnly: true },
  ],
};

const CREATION: Family = {
  key: "creation",
  cells: [
    { kind: "count", key: "assists" },
    { kind: "count", key: "passes_key" },
    { kind: "count", key: "passes_total" },
    { kind: "ratio", key: "pass_accuracy_pct" },
  ],
};

const DUELS: Family = {
  key: "duels",
  cells: [
    { kind: "count", key: "dribbles_success", of: "dribbles_success_pct" },
    { kind: "count", key: "duels_won", of: "duels_won_pct" },
    { kind: "count", key: "fouls_drawn" },
  ],
};

const DEFENCE: Family = {
  key: "defence",
  cells: [
    { kind: "count", key: "tackles" },
    { kind: "count", key: "interceptions" },
    { kind: "count", key: "blocks" },
  ],
};

const DISCIPLINE: Family = {
  key: "discipline",
  cells: [
    { kind: "count", key: "fouls_committed" },
    { kind: "count", key: "offsides" },
    { kind: "count", key: "yellow_cards", totalOnly: true },
    { kind: "count", key: "red_cards", totalOnly: true },
  ],
};

const PENALTIES: Family = {
  key: "penalties",
  cells: [
    {
      kind: "count",
      key: "penalties_scored",
      totalOnly: true,
      of: ["penalties_scored", "penalties_missed"],
    },
    { kind: "count", key: "penalties_missed", totalOnly: true },
    { kind: "count", key: "penalties_won", totalOnly: true },
  ],
};

/** J04: a goalkeeper sees saves, the share saved, goals conceded and penalties saved where a player sees his attack. */
export function familiesFor(position: PositionKey | null): Family[] {
  return position === "Goalkeeper"
    ? [GOALKEEPING, CREATION, DISCIPLINE]
    : [ATTACK, CREATION, DUELS, DEFENCE, DISCIPLINE, PENALTIES];
}

export interface CellView {
  cell: Cell;
  /** The big number in the chosen mode: a count, a mean or a percentage. */
  value: number;
  /** Shown in grey: a rate on fewer minutes than the minimum. */
  short: boolean;
  /** The total under a rate (null in the total mode or for a percentage). */
  total: number | null;
  /** «14 de 31»: the successes of the attempts, or a percentage's terms. */
  of: { numerator: number; denominator: number } | null;
}

function ofTerms(split: SheetSplit, of: RatioKey | FigureKey[] | undefined) {
  if (!of) return null;
  if (typeof of === "string") {
    const r = ratioOf(split, of);
    return r && r.denominator > 0 ? { numerator: r.numerator, denominator: r.denominator } : null;
  }
  const [num, ...rest] = of.map((k) => figureOf(split, k)?.total ?? null);
  if (num === null || num === undefined || rest.some((v) => v === null)) return null;
  const denominator = num + rest.reduce<number>((a, v) => a + (v ?? 0), 0);
  return denominator > 0 ? { numerator: num, denominator } : null;
}

/**
 * The cells of a family that the split measures, in the mode; a cell the split never measures is left out (never a 0),
 * and so is a family without any.
 */
export function familyCells(split: SheetSplit, family: Family, mode: Mode): CellView[] {
  const out: CellView[] = [];
  for (const cell of family.cells) {
    if (cell.kind === "ratio") {
      const r = ratioOf(split, cell.key);
      if (!r || r.value === null) continue;
      out.push({
        cell,
        value: r.value,
        short: false,
        total: null,
        of: { numerator: r.numerator, denominator: r.denominator },
      });
      continue;
    }
    const f = figureOf(split, cell.key);
    if (!f) continue;
    const m = cell.totalOnly ? "total" : mode;
    const value = modeValue(f, m);
    if (value === null) continue;
    out.push({
      cell,
      value,
      short: m !== "total" && f.short_sample,
      total: m === "total" ? null : f.total,
      of: ofTerms(split, cell.of),
    });
  }
  return out;
}

/** J04 «Divisiones»: home, away, starter, bench and the last 5 and 10, in that order, the ones with a match. */
export const DIVISIONS: readonly SplitKey[] = [
  "home",
  "away",
  "starter",
  "bench",
  "last5",
  "last10",
];

/** The figures of the splits table: a player's shots, on target and goals; a goalkeeper's saves and goals conceded. */
export function divisionColumns(position: PositionKey | null): FigureKey[] {
  return position === "Goalkeeper"
    ? ["saves", "goals_conceded"]
    : ["shots_total", "shots_on_target", "goals"];
}

export function divisionRows(out: PlayerMatchesOut): SheetSplit[] {
  return DIVISIONS.map((k) => splitOf(out, k)).filter(
    (s): s is SheetSplit => (s?.matches ?? 0) > 0,
  );
}

/** A match's other figures for the sheet that opens (J03), in reading order; the measured ones only. */
export const DETAIL_ORDER: readonly FigureKey[] = [
  "goals",
  "assists",
  "shots_total",
  "shots_on_target",
  "passes_key",
  "passes_total",
  "dribbles_success",
  "duels_won",
  "fouls_drawn",
  "fouls_committed",
  "offsides",
  "tackles",
  "interceptions",
  "blocks",
  "dribbled_past",
  "saves",
  "goals_conceded",
  "penalties_scored",
  "penalties_missed",
  "penalties_won",
  "penalties_committed",
  "penalties_saved",
  "yellow_cards",
  "red_cards",
];

export type DetailLine =
  | { key: FigureKey; value: number }
  | { key: "passes_total"; value: number; accuracy: number | null }
  | { key: "dribbles_success" | "duels_won"; value: number; of: number | null };

/** A goalkeeper's own figures: since BE-125 a player's empty ones read 0, which says nothing in his sheet. */
const KEEPER_ONLY: ReadonlySet<FigureKey> = new Set(["saves", "goals_conceded", "penalties_saved"]);
/** The other way round (UX-358): a 0 of these says nothing in a goalkeeper's sheet. */
const FIELD_ONLY: ReadonlySet<FigureKey> = new Set([
  "goals",
  "assists",
  "shots_total",
  "shots_on_target",
  "passes_key",
  "dribbles_success",
  "offsides",
  "dribbled_past",
  "penalties_scored",
  "penalties_missed",
  "penalties_won",
]);
/** His own figures open a goalkeeper's sheet. */
const KEEPER_ORDER: readonly FigureKey[] = [
  ...DETAIL_ORDER.filter((k) => KEEPER_ONLY.has(k)),
  ...DETAIL_ORDER.filter((k) => !KEEPER_ONLY.has(k)),
];

/** The measured figures of a match, with «21 · 76 %» for passes and «2 de 3» for dribbles and duels. */
export function detailLines(m: SheetMatch, position?: PositionKey | null): DetailLine[] {
  const f = m.figures;
  const keeper = position === "Goalkeeper";
  const lines: DetailLine[] = [];
  for (const key of keeper ? KEEPER_ORDER : DETAIL_ORDER) {
    const v = f[key];
    if (v === null || v === undefined) continue;
    // «Paradas 0 · Goles encajados 0» under a forward's match, «Tiros 0» under a goalkeeper's: left out
    if (v === 0 && (keeper ? FIELD_ONLY : KEEPER_ONLY).has(key)) continue;
    if (key === "passes_total") {
      const acc =
        f.passes_accurate !== null && v > 0 && f.passes_accurate <= v
          ? Math.round((f.passes_accurate / v) * 100)
          : null;
      lines.push({ key, value: v, accuracy: acc });
    } else if (key === "dribbles_success") {
      lines.push({ key, value: v, of: f.dribbles_attempts });
    } else if (key === "duels_won") {
      lines.push({ key, value: v, of: f.duels_total });
    } else {
      lines.push({ key, value: v });
    }
  }
  return lines;
}

/** The score as the fixture reads, his team's side first or second: «Sp. Sabana 0 – 2 Cordillera». */
export function scoreLine(m: SheetMatch): { home: string; away: string; score: string | null } {
  const home = m.venue === "home" ? m.team.name : m.opponent.name;
  const away = m.venue === "home" ? m.opponent.name : m.team.name;
  const gh = m.venue === "home" ? m.goals_for : m.goals_against;
  const ga = m.venue === "home" ? m.goals_against : m.goals_for;
  return { home, away, score: gh !== null && ga !== null ? `${gh} – ${ga}` : null };
}

/** A match of J02's form with his shots: minutes, starter or bench, goals, shots and on target (null: not measured). */
export interface ShotPoint {
  fixtureId: number;
  opponent: string;
  opponentLogo: string | null;
  competition: string | null;
  minutes: number | null;
  bench: boolean;
  goals: number;
  shots: number | null;
  onTarget: number | null;
}

/** J02 «Forma» from `scope=all`: his last `n` matches of every competition, the oldest first (on the left). */
export function shotPoints(out: PlayerMatchesOut, n: number): ShotPoint[] {
  return out.matches
    .slice(0, n)
    .reverse()
    .map((m) => ({
      fixtureId: m.fixture_id,
      opponent: m.opponent.name,
      opponentLogo: m.opponent.logo_url ?? null,
      competition: m.competition?.name ?? null,
      minutes: m.minutes,
      bench: m.started === false,
      goals: m.figures.goals ?? 0,
      shots: m.detailed ? m.figures.shots_total : null,
      onTarget: m.detailed ? m.figures.shots_on_target : null,
    }));
}

/** A match of a goalkeeper's form (UX-358): what he saved and what went in; null: the provider and the score do not say it. */
export interface KeeperPoint {
  fixtureId: number;
  opponent: string;
  opponentLogo: string | null;
  competition: string | null;
  minutes: number | null;
  bench: boolean;
  saves: number | null;
  conceded: number | null;
}

/** J02 «Forma» of a goalkeeper from `scope=all`: his last `n` matches of every competition, the oldest first. */
export function keeperPoints(out: PlayerMatchesOut, n: number): KeeperPoint[] {
  return out.matches
    .slice(0, n)
    .reverse()
    .map((m) => ({
      fixtureId: m.fixture_id,
      opponent: m.opponent.name,
      opponentLogo: m.opponent.logo_url ?? null,
      competition: m.competition?.name ?? null,
      minutes: m.minutes,
      bench: m.started === false,
      saves: m.detailed ? m.figures.saves : null,
      conceded: m.figures.goals_conceded,
    }));
}

export interface ShotSummary {
  played: number;
  minutes: number;
  starts: number;
  goals: number;
  /** Over the matches that measure them; null when none does. */
  shots: number | null;
  onTarget: number | null;
}

export function shotSummary(points: readonly ShotPoint[]): ShotSummary {
  let shots: number | null = null;
  let onTarget: number | null = null;
  for (const p of points) {
    if (p.shots !== null) shots = (shots ?? 0) + p.shots;
    if (p.onTarget !== null) onTarget = (onTarget ?? 0) + p.onTarget;
  }
  return {
    played: points.length,
    minutes: points.reduce((a, p) => a + (p.minutes ?? 0), 0),
    starts: points.filter((p) => !p.bench).length,
    goals: points.reduce((a, p) => a + p.goals, 0),
    shots,
    onTarget,
  };
}
