/**
 * BE-127, `GET /competitions/{id}/player-leaders` (`player-leaders-v1`, contract 1.1.0): the leaders of a competition season - goals,
 * assists, shots, shots on target, key passes, dribbles and yellow cards in total and per 90, and the provider's mean rating - from
 * PrediGol's match sheets; of one team, one position or one nationality when asked (UX-373). The total goals, assists and yellow cards
 * are the ones of the competition's page, counted over every match (IA-503). Per 90 and the mean need `min_minutes` minutes. Nothing
 * here is a forecast. 404 while FBI_PROFILES is off or without a season with player statistics of four in five of its matches.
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
  /** Null: PrediGol has no page of him (only in the goals, assists and yellow cards). */
  player_id: number | null;
  player_name: string;
  /** The provider's photo; null when it is not stored (absent from an API before 1.1.0). */
  photo_url?: string | null;
  /** The team of his latest appearance in the season. */
  team: TeamRef | null;
  /** The total, the rate per 90 (3 decimals) or the mean rating (2 decimals). */
  value: number;
  /** The total behind a rate per 90; null for the rating (absent from an API before 1.1.0). */
  total?: number | null;
  /** Null: none of his matches has player statistics. */
  matches_with_data: number | null;
  minutes_with_data: number | null;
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
  /** Matches of the season with player statistics. */
  matches: number;
  /** All its finished matches (absent from an API before 1.1.0). */
  played?: number;
  /** The goals of the season nobody is named for (absent from an API before 1.1.0). */
  unnamed?: number;
  lists: ComputedLeaderList[];
  min_minutes: number;
  /** Must be shown: the rule for an empty figure. */
  rule: string;
  /** Must be shown: «Valoración, de 1 a 10.» */
  rating_label: string;
  /** What the figures come from. Not shown: a reader's screen does not say whose the data are (the owner's rule, UX-401). */
  source: string;
}
