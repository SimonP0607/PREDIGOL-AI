/**
 * What each man of the official line-ups may do in the match, as PrediGol said it before the kick-off (IA-600; UX-540): which chances there are to choose
 * from, who has the most of each side, and what is told of one man. Pure, but for the question to the API, asked from this tab's chunk (UX-178). No price
 * travels with a chance, and nothing here recommends one.
 */
import { getJson } from "@/lib/api/v1/client";
import type { Envelope } from "@/lib/api/v1/types";
import type { LineupPlayer } from "@/lib/api/v1/types_center";
import type { MatchStarters, StarterChances, StarterStat } from "@/lib/api/v1/types_starters";

const MINUTE = 60_000;

/** GET /matches/{id}/starters. The line-ups come about an hour before; what is said of them, a few minutes later. */
export const startersQuery = (id: string) => ({
  queryKey: ["v1", "match-starters", id],
  queryFn: () => getJson<Envelope<MatchStarters>>(`/matches/${id}/starters`),
  staleTime: MINUTE,
  retry: false,
});

/** Before the kick-off it is asked again: every minute until it is said, then in case a line-up is corrected. */
export function askAgainIn(status: string | undefined): number {
  return status === "ok" ? 5 * MINUTE : MINUTE;
}

/** The order the reader chooses in. */
const STATS: readonly StarterStat[] = ["goals", "assists", "shots_on", "fouls", "cards"];

/** At most this many of a side are lit. */
const LIT = 3;

/** By the number his entry of the line-up carries. */
export type Chances = ReadonlyMap<number, StarterChances>;

export function chancesOf(answer: Envelope<MatchStarters> | undefined): Chances {
  const said = answer?.status === "ok" ? answer.data : null;
  return new Map(
    [...(said?.home ?? []), ...(said?.away ?? [])].map((c) => [c.provider_player_id, c]),
  );
}

/** «One or more», in whole points: what the pitch and the list show of him; null when it was not said. */
export function pctOf(c: StarterChances | undefined, stat: StarterStat): number | null {
  return c?.lines.find((l) => l.stat === stat && l.at_least === 1)?.pct ?? null;
}

/** What there is to choose from: a competition that does not count the fouls says nothing of them. */
export function statsSaid(chances: Chances): StarterStat[] {
  const men = [...chances.values()];
  return STATS.filter((stat) => men.some((c) => pctOf(c, stat) !== null));
}

/**
 * The ones of a side with the most, at most three: they are lit on the pitch and in its list. Two that read the same are both in or both out, and who has
 * under half a point is never one of them.
 */
export function litOf(
  players: readonly LineupPlayer[],
  chances: Chances,
  stat: StarterStat,
): ReadonlySet<number> {
  const men = players
    .map((p) => ({
      id: p.provider_player_id,
      pct: pctOf(chances.get(p.provider_player_id), stat) ?? 0,
    }))
    .filter((m) => m.pct > 0)
    .sort((a, b) => b.pct - a.pct);
  const next = men[LIT];
  return new Set(
    men
      .slice(0, LIT)
      .filter((m) => m.pct !== next?.pct)
      .map((m) => m.id),
  );
}

export interface ChanceRow {
  stat: StarterStat;
  pct: number;
  /** «Dos o más», «tres o más»… */
  more: { atLeast: number; pct: number }[];
}

/** All that was said of one man, a row for each thing he may do. */
export function rowsOf(c: StarterChances): ChanceRow[] {
  return STATS.flatMap((stat) => {
    const pct = pctOf(c, stat);
    if (pct === null) return [];
    const more = c.lines
      .filter((l) => l.stat === stat && l.at_least > 1)
      .sort((a, b) => a.at_least - b.at_least)
      .map((l) => ({ atLeast: l.at_least, pct: l.pct }));
    return [{ stat, pct, more }];
  });
}
