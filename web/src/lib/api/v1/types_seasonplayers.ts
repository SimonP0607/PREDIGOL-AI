/**
 * UX-373 (lámina J01): every player of a competition season in one table, `GET /competitions/{id}/season-players`
 * (`season-players-v1`), and the best rated of its latest round, `GET /competitions/{id}/player-highlights`
 * (`player-highlights-v1`). The figures are the season's sums of the leaders (`types_playerleaders`): null is a figure nobody measured,
 * never a 0; goals, assists and yellow cards are counted over every match, and the rest over the matches with player statistics. The
 * rating is the provider's, as it is. Nothing here is a forecast. 404 while FBI_PROFILES is off, without player statistics of four in
 * five of the season's matches and for the friendlies.
 */
import type { TeamRef } from "./types";
import type { LeaderPosition } from "./types_playerleaders";

export type SeasonSort =
  | "matches"
  | "minutes"
  | "goals"
  | "assists"
  | "shots_total"
  | "shots_on_target"
  | "shots_on_target_pct"
  | "passes_key"
  | "dribbles_success"
  | "yellow_cards"
  | "rating";

export interface SeasonPlayerRow {
  player_id: number;
  name: string;
  photo_url: string | null;
  /** The team of his latest appearance in the season. */
  team: TeamRef | null;
  position: LeaderPosition | null;
  /** The provider's English name of the country. */
  nationality: string | null;
  matches: number;
  minutes: number;
  goals: number | null;
  assists: number | null;
  shots_total: number | null;
  shots_on_target: number | null;
  /** Of his shots, the share on target, in percent (one decimal). */
  shots_on_target_pct: number | null;
  passes_key: number | null;
  dribbles_success: number | null;
  yellow_cards: number | null;
  /** The mean of the provider's ratings (two decimals). */
  rating: number | null;
  /** Under `min_minutes` minutes: a share or a mean of his goes in grey. */
  short_sample: boolean;
}

export interface SeasonPlayersOut {
  version: "season-players-v1";
  competition: { id: number; name: string; country: string | null };
  season: number;
  /** Matches of the season with player statistics. */
  matches: number;
  /** All its finished matches. */
  played: number;
  sort: SeasonSort;
  /** The page asked; `meta.total` counts the players the filters keep. */
  rows: SeasonPlayerRow[];
  /** The season's teams, by name: the choices of the team filter. */
  teams: TeamRef[];
  /** The nationalities of the season's players: the choices of that filter. */
  nationalities: { name: string; players: number }[];
  min_minutes: number;
  rule: string;
  rating_label: string;
  source: string;
}

export interface PlayerHighlight {
  /** By rating; equal ratings share it. */
  rank: number;
  player_id: number;
  name: string;
  photo_url: string | null;
  position: LeaderPosition | null;
  team: TeamRef;
  rating: number;
  minutes: number;
  fixture_id: number;
  kickoff_at: string;
  home: TeamRef;
  away: TeamRef;
  goals_home: number | null;
  goals_away: number | null;
  /** Of this match, as the provider wrote it; null: nothing written. */
  goals: number | null;
  assists: number | null;
  shots_total: number | null;
  shots_on_target: number | null;
  passes_key: number | null;
  saves: number | null;
  /** A goalkeeper with 60 minutes or more in a match in which his rival did not score. */
  clean_sheet: boolean;
}

export interface PlayerHighlightsOut {
  version: "player-highlights-v1";
  competition: { id: number; name: string; country: string | null };
  season: number;
  /** In the provider's words; null when it names none. */
  round: string | null;
  /** Its matches already played with ratings. */
  matches: number;
  entries: PlayerHighlight[];
  rating_label: string;
  source: string;
}
