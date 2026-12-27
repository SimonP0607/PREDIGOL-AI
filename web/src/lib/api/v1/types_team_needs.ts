/**
 * «Qué le sirve» (UX-532): where a club can end the round by what it does in its match, and what it needs of the others. Mirrors
 * backend/src/fbi/api/contracts/team_needs.py. Points and places: no price, no forecast and no probability.
 */
import type { Iso, RoundName } from "./types";
import type { TableRow } from "./types_center";
import type { CompetitionBadge, TeamBadge } from "./types_product";

export type NeedsResult = "win" | "draw" | "loss";
export type NeedsOutcome = "home" | "draw" | "away";

export interface NeedsMatch {
  fixture_id: number;
  kickoff_at: Iso;
  status_group: string;
  home: TeamBadge;
  away: TeamBadge;
}

/** What the club needs of another match to end as high as it can: any of these results. */
export interface NeedsWish {
  fixture_id: number;
  results: NeedsOutcome[];
}

export interface NeedsReach {
  points: number;
  best: number;
  worst: number;
  /** Empty when no other match changes its place. */
  wishes: NeedsWish[];
  /** At `best`, the clubs it would be level with on points: the tie-break decides. */
  level: number[];
}

export interface TeamNeeds extends Record<NeedsResult, NeedsReach> {
  team: TeamBadge;
  competition: CompetitionBadge;
  round: string | null;
  round_name: RoundName | null;
  match: NeedsMatch;
  /** Its place today. */
  rank: number;
  /** Its table, with the points of every match that is over. */
  rows: TableRow[];
  zones_reviewed: boolean;
  /** The matches a wish names, in the order they are played. */
  others: NeedsMatch[];
}

export interface MatchNeedsOut {
  fixture_id: number;
  home: TeamNeeds | null;
  away: TeamNeeds | null;
}
