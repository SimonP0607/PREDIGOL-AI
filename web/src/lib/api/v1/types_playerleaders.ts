/**
 * BE-127, `GET /competitions/{id}/player-leaders` (`player-leaders-v1`, contract 1.1.0): the leaders of a competition season - goals,
 * assists, shots, shots on target, key passes, dribbles and yellow cards in total and per 90, and the provider's mean rating - from
 * PrediGol's match sheets; of one team, one position or one nationality when asked (UX-373). Per 90 and the mean need `min_minutes`
 * minutes. Nothing here is a forecast. 404 while FBI_PROFILES is off or the competition has no season with player statistics.
 */
import type { TeamRef } from "./types";

export type LeaderMetric =
  | "goals"
  | "assists"
  | "shots_total"
  | "shots_on_target"
  | "passes_key"
  | "dribbles_success"
  | "yellow_cards"
  | "rating";
export type LeaderMode = "total" | "per90" | "mean";
export type LeaderPosition = "Goalkeeper" | "Defender" | "Midfielder" | "Attacker";

export interface ComputedLeaderEntry {
  /** Equal values share it (1, 2, 2, 4). */
  rank: number;
  player_id: number;
  player_name: string;
  /** The provider's photo; null when it is not stored (absent from an API before 1.1.0). */
  photo_url?: string | null;
  /** The team of his latest appearance in the season. */
  team: TeamRef | null;
  /** The total, the rate per 90 (3 decimals) or the mean rating (2 decimals). */
  value: number;
  /** The total behind a rate per 90; null for the rating (absent from an API before 1.1.0). */
  total?: number | null;
  matches_with_data: number;
  minutes_with_data: number;
}

export interface ComputedLeaderList {
  metric: LeaderMetric;
  mode: LeaderMode;
  /** 0 for a total; the answer's `min_minutes` for a rate or a mean. */
  min_minutes: number;
  entries: ComputedLeaderEntry[];
}

export interface PlayerLeadersOut {
  version: "player-leaders-v1";
  competition: { id: number; name: string; country: string | null };
  season: number;
  /** Matches of the season with player statistics read. */
  matches: number;
  lists: ComputedLeaderList[];
  min_minutes: number;
  /** Must be shown: the rule for the provider's empty figure. */
  rule: string;
  /** Must be shown: «Valoración del proveedor, de 1 a 10.» */
  rating_label: string;
  /** Must be shown: the data's source. */
  source: string;
}
