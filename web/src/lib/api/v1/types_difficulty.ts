/**
 * BE-123 (plan PM, PM-08-05): the difficulty of a team's coming matches, `GET /teams/{id}/schedule-difficulty`
 * (`schedule-difficulty-v1`, contract 1.0.0). The mean Elo of the next 5 rivals within 60 days as the team faces them (minus 65 at
 * home, plus 65 away), with its 95 % margin, the same mean at home and away, and the league's mean to compare. Never a forecast:
 * `note` says so. 404 while FBI_SCHEDULE_DIFFICULTY is off; `not_available` (`sin_partidos`) without a rated rival in 60 days.
 */
import type { Iso, TeamRef } from "./types";

export interface DifficultyRival {
  fixture_id: number;
  kickoff_at: Iso;
  opponent: TeamRef;
  /** Where the team plays. */
  venue: "home" | "away" | "neutral";
  /** The rival's Elo after its last rated match; null when it has no rating (left out of the mean). */
  elo: number | null;
  /** The rival's Elo as the team faces it: minus 65 at home, plus 65 away, as it is at a neutral venue. */
  elo_faced: number | null;
  rated_matches: number;
  /** Rated on fewer than 10 matches: still mostly the starting value; the index then says `incierto`. */
  flag: "pocas_partidas" | null;
}

export interface DifficultySide {
  n: number;
  index: number | null;
}

export interface DifficultyIndex {
  /** Rated rivals the index is the mean of. */
  n: number;
  index: number | null;
  margin95: number | null;
  interval95: number[] | null;
  home: DifficultySide;
  away: DifficultySide;
  /** Coming rivals without a rating, left out of the mean and counted. */
  unrated: number;
  state: "medido" | "incierto" | "sin_partidos";
}

export interface DifficultyLeague {
  competition: { id: number; name: string };
  season: number;
  rated_teams: number;
  /** Mean Elo of the season's teams: the «average rival» of the league. */
  mean: number | null;
  /** Index minus the league's mean, in Elo points (positive: rivals above the average). */
  gap: number | null;
}

export interface ScheduleDifficultyOut {
  version: "schedule-difficulty-v1";
  team_id: number;
  as_of: Iso;
  elo_run: { version: string; run_id: number } | null;
  /** The next 5 matches within 60 days, in the order they are played. */
  rivals: DifficultyRival[];
  difficulty: DifficultyIndex;
  league: DifficultyLeague | null;
  /** The formula, in the reader's words. */
  formula: string;
  /** «Es la fuerza con la que están valorados los rivales, no un pronóstico de resultados.» */
  note: string;
}
