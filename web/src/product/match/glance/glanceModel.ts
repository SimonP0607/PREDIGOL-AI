/**
 * What «El partido en una mirada» is drawn from (UX-623): the figures the reading already carries (`figuresModel`), the table of this same
 * page and its absences. Pure, and no figure of its own: a comparison one of the two sides lacks is not drawn, and one whose difference is
 * not one says nobody is better.
 */
import type {
  Absence,
  StandingLine,
  StandingsTable,
  TableRow,
  TeamForm,
} from "@/lib/api/v1/types_center";
import type { FormLetter, SideFigures } from "@/product/reading/figuresModel";
import { matchTables } from "@/product/shared/standings";
import { markOf } from "@/product/shared/zoneMarkModel";
import { mixedGroups, type ZoneMark } from "@/product/teams/phaseTable";
import { absenceKind, lastN } from "../model";

export interface SharedTable {
  table: StandingsTable;
  /** Its rows, the first place first. */
  rows: TableRow[];
  /** Where each side is in them, from 0. */
  home: number;
  away: number;
}

/** The one table both sides are in; none when each is in its own group, or when its groups come as one. */
export function sharedTable(
  lines: readonly StandingLine[],
  tables: StandingsTable[] | undefined,
  ids: { home: number; away: number },
): SharedTable | null {
  for (const table of matchTables([...lines], tables)) {
    if (mixedGroups(table.rows)) continue;
    const rows = [...table.rows].sort((a, b) => a.rank - b.rank);
    const home = rows.findIndex((r) => r.team_id === ids.home);
    const away = rows.findIndex((r) => r.team_id === ids.away);
    if (home >= 0 && away >= 0) return { table, rows, home, away };
  }
  return null;
}

export interface Ladder {
  /** What each place of the table gives, the first one first. */
  steps: ReadonlyArray<ZoneMark | null>;
  home: number;
  away: number;
  /** What its two ends give, in words, when they give something. */
  top: string | null;
  bottom: string | null;
}

/** Fewer places than these are not a table to be up or down in. */
const PLACES = 4;

export function ladderOf(shared: SharedTable | null): Ladder | null {
  if (!shared || shared.rows.length < PLACES) return null;
  const reviewed = shared.table.zones_reviewed === true;
  const marks = shared.rows.map((r) => markOf(r, reviewed));
  // by the season's rules the place has its name («Champions League»); by the provider's words, only what it means
  const say = (i: number) => (reviewed ? marks[i]?.detail : null) ?? marks[i]?.meaning ?? null;
  const last = marks.length - 1;
  return {
    steps: marks.map((m) => m?.mark ?? null),
    home: shared.home,
    away: shared.away,
    top: marks[0]?.mark === "up" ? say(0) : null,
    bottom: marks[last] && marks[last]?.mark !== "up" ? say(last) : null,
  };
}

/** The places around the two, for a table that is read at a glance: each with the ones beside it, and the first ones when one is up there. */
export function nearRows(shared: SharedTable): TableRow[] {
  const near = (i: number, at: number) => Math.abs(i - at) <= 1 || (at <= 3 && i <= at);
  return shared.rows.filter((_, i) => near(i, shared.home) || near(i, shared.away));
}

/** How many of the last matches are told, and from how many on they are a run. */
const RUN = 6;
const SHORT = 3;

/** A side's last results, the newest at the end: the matches the header shows; without them, the run its reading was written with, or its table's. */
export function runOf(
  form: TeamForm | undefined,
  line: StandingLine | undefined,
  figures: SideFigures | null,
): FormLetter[] | null {
  const played = lastN(form, undefined, RUN).map((x) => x.result);
  const told = figures?.form?.letters ?? [];
  const table = lastN(undefined, line, RUN).map((x) => x.result);
  return [played, told, table].find((run) => run.length >= SHORT) ?? null;
}

/** The points of a run: what it took of what there was. */
export function pointsOf(letters: readonly FormLetter[]): { won: number; of: number } {
  const won = letters.reduce((n, l) => n + (l === "W" ? 3 : l === "D" ? 1 : 0), 0);
  return { won, of: letters.length * 3 };
}

export interface Chances {
  /** `xg`: what its chances were worth; `goals`: where nobody measures them, its goals in the table. */
  kind: "xg" | "goals";
  home: { makes: number; allows: number };
  away: { makes: number; allows: number };
}

/** Fewer games than these are not a habit. */
const GAMES = 3;

export function chancesOf(
  home: SideFigures | null,
  away: SideFigures | null,
  lines: readonly StandingLine[],
): Chances | null {
  if (home?.xg && away?.xg) {
    return {
      kind: "xg",
      home: { makes: home.xg.for, allows: home.xg.against },
      away: { makes: away.xg.for, allows: away.xg.against },
    };
  }
  const of = (side: StandingLine["side"]) => {
    const l = lines.find((x) => x.side === side);
    return l && l.played >= GAMES
      ? { makes: l.goals_for / l.played, allows: l.goals_against / l.played }
      : null;
  };
  const [h, a] = [of("home"), of("away")];
  return h && a ? { kind: "goals", home: h, away: a } : null;
}

/** Two figures that read the same are nobody's advantage. */
const SAME = 0.05;

/** Who does better: the one with more of it, or - of what a side allows - the one with less. */
export function betterOf(
  home: number,
  away: number,
  less: boolean = false,
): "home" | "away" | null {
  if (Math.abs(home - away) < SAME) return null;
  return home > away === !less ? "home" : "away";
}

export interface Missing {
  out: number;
  doubts: number;
}

/** How many each side is without, and how many it does not know of yet. */
export function missingOf(rows: readonly Absence[], side: "home" | "away"): Missing {
  const mine = rows.filter((a) => a.side === side).map(absenceKind);
  const doubts = mine.filter((k) => k === "questionable").length;
  return { out: mine.length - doubts, doubts };
}

/** How long a text takes to read, in seconds: some two hundred words a minute. */
const WORDS_A_MINUTE = 200;

export function secondsOf(words: number): number {
  return (words / WORDS_A_MINUTE) * 60;
}
