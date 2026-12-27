/**
 * «Rachas» (UX-522), the part without a screen: which teams the reader sees and in what order. The API gives the ones of the window, the
 * longest run first; here they are kept by kind and by the reader's teams, and the leagues most people follow - and the ones of the
 * reader's teams - go first, whole; the rest waits behind its number, as in Partidos (UX-508).
 */
import type {
  StreakBoard,
  StreakCompetition,
  StreakFamily,
  StreakTeam,
} from "@/lib/api/v1/types_streaks";
import { isMain } from "@/product/matches/order";

export const FAMILIES: readonly StreakFamily[] = [
  "results",
  "goals",
  "clean_sheet",
  "first_half",
  "corners",
];
export type FamilyChoice = "all" | StreakFamily;

/** How many are seen before asking for more. */
export const SHOWN = 20;

export interface Entry {
  row: StreakTeam;
  /** The league the team is known for; its next competition when it has none (a national side). */
  league: StreakCompetition | null;
}

export interface Split {
  first: Entry[];
  rest: Entry[];
}

/** The kinds that have some run in this window, in their order: a chip that would find nothing is not there. */
export function familiesOf(board: StreakBoard): StreakFamily[] {
  const seen = new Set(board.teams.map((r) => r.main.family));
  return FAMILIES.filter((f) => seen.has(f));
}

export function split(
  board: StreakBoard,
  choice: { family: FamilyChoice; mine: boolean; followed: ReadonlySet<number> },
): Split {
  const leagues = new Map(board.leagues.map((l) => [l.id, l]));
  const out: Split = { first: [], rest: [] };
  for (const row of board.teams) {
    if (choice.family !== "all" && row.main.family !== choice.family) continue;
    const own = choice.followed.has(row.team.id);
    if (choice.mine && !own) continue;
    const next = leagues.get(row.next.competition_id) ?? null;
    const league = (row.league_id === null ? null : leagues.get(row.league_id)) ?? next;
    const known = [league, next].some((c) => c !== null && isMain(c));
    (own || known ? out.first : out.rest).push({ row, league });
  }
  // nobody plays in the leagues most people follow: the others are the page, not something to ask for
  return out.first.length > 0 ? out : { first: out.rest, rest: [] };
}

/** «8 de sus últimos 10»: what the marks say, for who does not see them. */
export function lastOf(marks: string): { n: number; of: number } {
  const known = [...marks].filter((c) => c !== "-");
  return { n: known.filter((c) => c === "1").length, of: known.length };
}

/** «55 de cada 100». */
export function inHundred(rate: number): number {
  return Math.round(rate * 100);
}
