/**
 * BE-126 (Módulo de Jugadores, fase 0): a player's matches of one competition season, sheet by sheet, and their sums,
 * `GET /players/{id}/matches[?competition_id&season]` (`player-matches-v1`, contract 1.2.0). BE-133 adds `?scope=all`
 * (`&limit=`, 10 by default, 1 to 20): his latest matches of every competition, each with its competition and season, and
 * only the splits of the last 5 and 10. Every figure is what the
 * provider measured in that match, read with PrediGol's rule for its empty value (BE-125): on a sheet with player statistics
 * an empty counter is a 0 from the first match of the season in which the provider gives it; anything else stays null - not
 * measured, never a 0. Nothing here is a forecast. 404 while FBI_PROFILES is off, like the player's page, and for a
 * competition season he has no appearance in.
 */
import type { Iso, TeamRef } from "./types";

export interface SheetCompetition {
  id: number;
  name: string;
  country: string | null;
}

export interface SeasonChoice {
  competition: SheetCompetition;
  season: number;
  /** His appearances of that competition season; null, like `minutes`, when too many of its matches do not tell who played (UX-385). */
  matches: number | null;
  minutes: number | null;
}

/** One match's figures; null: not measured in that match (never a 0). */
export interface MatchFigures {
  goals: number | null;
  assists: number | null;
  shots_total: number | null;
  shots_on_target: number | null;
  passes_total: number | null;
  passes_key: number | null;
  passes_accurate: number | null;
  tackles: number | null;
  blocks: number | null;
  interceptions: number | null;
  duels_total: number | null;
  duels_won: number | null;
  dribbles_attempts: number | null;
  dribbles_success: number | null;
  dribbled_past: number | null;
  fouls_drawn: number | null;
  fouls_committed: number | null;
  yellow_cards: number | null;
  red_cards: number | null;
  offsides: number | null;
  saves: number | null;
  goals_conceded: number | null;
  penalties_scored: number | null;
  penalties_missed: number | null;
  penalties_won: number | null;
  penalties_committed: number | null;
  penalties_saved: number | null;
}

export type FigureKey = keyof MatchFigures;

export interface SheetMatch {
  fixture_id: number;
  kickoff_at: Iso;
  team: TeamRef;
  opponent: TeamRef;
  /** The side of the fixture his team played. */
  venue: "home" | "away";
  /** His team's goals at full time; null before a result is stored. */
  goals_for: number | null;
  goals_against: number | null;
  result: "W" | "D" | "L" | null;
  /** Null when his match has no line-up nor substitutions (UX-385). */
  started: boolean | null;
  /** Null when he played and nobody wrote how long. */
  minutes: number | null;
  captain: boolean | null;
  /** The provider's rating of his match, 1 to 10 (`rating_label`); null when it gave none. */
  rating: number | null;
  /** True when the provider gave player statistics for his team in that match; false: only the minutes. */
  detailed: boolean;
  figures: MatchFigures;
  /** BE-133, `scope=all`: the match's competition and season; absent or null in the list of one competition season. */
  competition?: SheetCompetition | null;
  season?: number | null;
}

export interface SplitFigure {
  /** A field of `MatchFigures`. */
  key: string;
  /** The sum over the matches that measure it; null when none does. */
  total: number | null;
  matches_with_data: number;
  minutes_with_data: number;
  /** Null, like `per90`, when too many matches of his team do not tell who played (UX-385). */
  per_match: number | null;
  per90: number | null;
  /** Below `min_minutes` minutes with data: the rate is shown in grey. */
  short_sample: boolean;
}

export type RatioKey =
  | "shots_on_target_pct"
  | "conversion_pct"
  | "pass_accuracy_pct"
  | "duels_won_pct"
  | "dribbles_success_pct"
  | "save_pct";

export interface SplitRatio {
  key: RatioKey;
  /** A percentage, 1 decimal; null when the denominator is 0 or never measured. */
  value: number | null;
  numerator: number;
  denominator: number;
  matches_with_data: number;
}

export type SplitKey = "season" | "last5" | "last10" | "home" | "away" | "starter" | "bench";

export interface SheetSplit {
  key: SplitKey;
  /** Null, like `minutes`, when too many matches of his team do not tell who played (UX-385). */
  matches: number | null;
  minutes: number | null;
  figures: SplitFigure[];
  ratios: SplitRatio[];
}

export interface PlayerMatchesOut {
  version: "player-matches-v1";
  player_id: number;
  player_name: string;
  /** `season` (one competition season) or, with BE-133, `all`; absent before BE-133 (then `season`). */
  scope?: "season" | "all";
  /** The competition season shown; null when he has no appearance with a sheet. */
  competition: SheetCompetition | null;
  season: number | null;
  /** Every competition season with his appearances, the latest first: the selector. */
  choices: SeasonChoice[];
  /** His appearances of that competition season, the latest first. */
  matches: SheetMatch[];
  splits: SheetSplit[];
  /** Below these minutes with data a rate is a short sample (450). */
  min_minutes: number;
  rule: string;
  rating_label: string;
  source: string;
}
