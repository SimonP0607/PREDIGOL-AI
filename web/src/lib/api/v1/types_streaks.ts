/**
 * Rachas (UX-522): what the teams that play soon have been repeating. Mirrors backend/src/fbi/api/contracts/streaks.py. Counts of what
 * already happened: no price and no forecast.
 */
import type { Iso } from "./types";
import type { CompetitionBadge, TeamBadge } from "./types_product";

export type StreakWindow = "today" | "tomorrow" | "week";
export type StreakFamily = "results" | "goals" | "clean_sheet" | "first_half" | "corners";
export type StreakKey =
  | "wins"
  | "unbeaten"
  | "winless"
  | "losses"
  | "over_25"
  | "under_25"
  | "btts"
  | "scoring"
  | "scoreless"
  | "clean_sheets"
  | "conceding"
  | "scores_first_half"
  | "goal_first_half"
  | "corners_over_95"
  | "corners_under_95";

export interface StreakCompetition extends CompetitionBadge {
  provider_league_id: number;
  /** 1 the most followed … 4 the rest, as in the list of competitions. */
  priority_group: number;
}

export interface StreakLine {
  key: StreakKey;
  family: StreakFamily;
  /** How many matches in a row, up to its last one. */
  count: number;
  /** It goes back as far as what is read: it may be longer. */
  open_ended: boolean;
  /** Its last ten official matches, the oldest first: `1` it happened, `0` it did not, `-` not known. */
  last: string;
  /** How often it happens in its league over the last year (0 to 1); null with few matches or no league. */
  league_rate: number | null;
}

export interface StreakAlso {
  key: StreakKey;
  count: number;
  open_ended: boolean;
}

export interface StreakTeam {
  team: TeamBadge;
  /** Its league, one of the board's `leagues`; null for a national side. */
  league_id: number | null;
  next: {
    fixture_id: number;
    kickoff_at: Iso;
    home: boolean;
    rival: TeamBadge;
    competition_id: number;
  };
  /** The one least seen in its league. */
  main: StreakLine;
  more: StreakAlso[];
}

/** A run its last match put an end to: at ninety minutes, the team first. */
export interface StreakEnded {
  team: TeamBadge;
  key: StreakKey;
  count: number;
  open_ended: boolean;
  fixture_id: number;
  kickoff_at: Iso;
  rival: TeamBadge;
  scored: number;
  conceded: number;
}

export interface StreakBoard {
  window: StreakWindow;
  today: number;
  tomorrow: number;
  /** In the next seven days, today included. */
  week: number;
  /** The longest run first. */
  teams: StreakTeam[];
  leagues: StreakCompetition[];
  ended: StreakEnded[];
}

export interface StreakMatch {
  fixture_id: number;
  kickoff_at: Iso;
  home: boolean;
  rival: TeamBadge;
  scored: number;
  conceded: number;
  scored_first: number | null;
  conceded_first: number | null;
  /** Of the two teams. */
  corners: number | null;
  happened: boolean | null;
}

export interface StreakDetail {
  team: TeamBadge;
  key: StreakKey;
  count: number;
  open_ended: boolean;
  /** The run's, eleven at most, and the last one before it. */
  matches: StreakMatch[];
}

export interface MatchStreaks {
  fixture_id: number;
  home: { team: TeamBadge; lines: StreakLine[] };
  away: { team: TeamBadge; lines: StreakLine[] };
}

export interface StreakHighlight {
  team: StreakTeam | null;
  /** It is of a team the reader follows. */
  mine: boolean;
  today: number;
}
