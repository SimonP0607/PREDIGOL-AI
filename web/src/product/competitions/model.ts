/**
 * What a competition's page shows (plan PM, PM-09-04; UX-178): each tab by ITS OWN data. The calendar and the results are always there;
 * the tables, the leaders and how it is played, when there is one. Since UX-511 no tab says how much data the competition brings: that
 * is for the console (`/admin/availability`), and the page no longer asks for it.
 */
import type {
  CompetitionAvailability,
  CoverageFamily,
  CoverageLevel,
} from "@/lib/api/v1/types_availability";
import type { CompetitionFormat } from "@/lib/api/v1/types_competition_format";

/** «Resumen» first where there is one (UX-625): what its last match day came to. «Cómo termina» beside the table it ends in (UX-635). */
export const COMPETITION_TABS = [
  "recap",
  "table",
  "outlook",
  "calendar",
  "leaders",
  "format",
] as const;
export type CompetitionTab = (typeof COMPETITION_TABS)[number];

export type CompetitionKind = "league" | "cup" | "supercup" | "friendly";

/** league, cup, supercup or friendly (core.competitions.type); anything else reads as a league. */
export function competitionKind(type: string): CompetitionKind {
  return type === "cup" || type === "supercup" || type === "friendly" ? type : "league";
}

export function familyLevel(
  c: CompetitionAvailability | null | undefined,
  family: CoverageFamily,
): CoverageLevel | null {
  return c?.families.find((f) => f.family === family)?.level ?? null;
}

export function competitionTabs(has: {
  recap: boolean;
  table: boolean;
  /** How its season ends can be told: the competition itself says so. */
  outlook: boolean;
  leaders: boolean;
  /** How it is played (UX-392): there is something to say, or it is still on its way - almost every competition has it. */
  format: boolean;
}): CompetitionTab[] {
  return COMPETITION_TABS.filter((tab) => tab === "calendar" || has[tab]);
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
