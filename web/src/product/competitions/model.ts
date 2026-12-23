/**
 * What a competition's page shows (plan PM, PM-09-04; UX-178): each tab by ITS OWN data, never by the summary of C-16 (section 4 of the
 * plan: «ninguna pantalla decide con el resumen»). The calendar and the results are always there; the tables and the leaders, when there
 * is one. The base data (events and line-ups) at level D only says what a competition with none does not offer: until IA-513 it hid them,
 * and on 22-dec-2026 the page wrote «no ofrece la tabla» of 14 competitions that had one (ten leagues and four cups), up to date.
 */
import type {
  CompetitionAvailability,
  CoverageFamily,
  CoverageLevel,
  SeasonAvailability,
} from "@/lib/api/v1/types_availability";
import type { CompetitionFormat } from "@/lib/api/v1/types_competition_format";

export const COMPETITION_TABS = ["table", "calendar", "leaders", "format", "coverage"] as const;
export type CompetitionTab = (typeof COMPETITION_TABS)[number];

export interface CompetitionModules {
  tabs: CompetitionTab[];
  /** What the competition does not offer at its level, said in one line where it would be. */
  notOffered: Array<"table" | "leaders">;
  /** The summary of its newest graded season (only the header and the directory write it). */
  level: CoverageLevel | null;
  label: string | null;
}

export function familyLevel(
  c: CompetitionAvailability | null | undefined,
  family: CoverageFamily,
): CoverageLevel | null {
  return c?.families.find((f) => f.family === family)?.level ?? null;
}

/** The newest graded season of the competition in C-16 (its own route sends them newest first or not: sorted here). */
export function newestSeason(
  c: CompetitionAvailability | null | undefined,
): SeasonAvailability | null {
  const seasons = [...(c?.seasons ?? [])].sort((a, b) => b.season - a.season);
  return seasons[0] ?? null;
}

export function competitionModules(
  c: CompetitionAvailability | null | undefined,
  has: {
    table: boolean;
    leaders: boolean;
    /** The leaders are still on their way: nothing is said of them yet. */
    leadersPending?: boolean;
    /** How it is played (UX-392): there is something to say, or it is still on its way - almost every competition has it. */
    format?: boolean;
  },
): CompetitionModules {
  const base = familyLevel(c, "base");
  const limited = base === "D";
  const tabs: CompetitionTab[] = [];
  const notOffered: CompetitionModules["notOffered"] = [];
  if (has.table) tabs.push("table");
  else if (limited) notOffered.push("table");
  tabs.push("calendar");
  if (has.leaders) tabs.push("leaders");
  else if (limited && !has.leadersPending) notOffered.push("leaders");
  if (has.format) tabs.push("format");
  if (c) tabs.push("coverage");
  return { tabs, notOffered, level: c ? c.summary : null, label: c ? c.summary_label : null };
}

/** How a competition is played has something to say: not of the friendlies, nor of one with neither sheet nor regulation. */
export function hasFormat(f: CompetitionFormat | null | undefined): boolean {
  return !!f && f.format !== "friendlies" && (f.tournaments.length > 0 || f.format !== null);
}

/** The tab asked in the address when the page offers it; else the first one (the table, or the calendar). */
export function chosenTab(
  asked: string | undefined,
  tabs: readonly CompetitionTab[],
): CompetitionTab {
  const found = tabs.find((x) => x === asked);
  return found ?? tabs[0] ?? "calendar";
}

/** The seven families in the order the coverage tab lists them. */
export const FAMILY_ORDER: readonly CoverageFamily[] = [
  "base",
  "team_stats",
  "player_stats",
  "xg",
  "referee",
  "main_odds",
  "stat_odds",
];
