/** What the last match day of a league came to: `round-recap-v1` (UX-625; backend/src/fbi/api/contracts/round_recap.py). */
import type { Iso, MatchSummary, Score, TeamRef } from "./types";

/** A match of it: its result and what was said of it before. */
export interface RecapMatch extends Pick<
  MatchSummary,
  "id" | "kickoff_at" | "home" | "away" | "forecast"
> {
  score: Score;
}

export interface RecapMove {
  team: TeamRef;
  before: number;
  after: number;
}

export interface RecapLead {
  leader: TeamRef;
  points: number;
  second: TeamRef;
  /** Points between the first and the second; 0: level. */
  gap: number;
  /** Who was first before the match day, and by how many points. */
  before: TeamRef;
  gap_before: number;
  /** Every match of the stage is decided. */
  stage_over: boolean;
  /** The stage is over and, by the regulation, its first place is the title. */
  champion: boolean;
}

export interface RecapPlayer {
  player_id: number;
  name: string;
  photo_url: string | null;
  position: "Goalkeeper" | "Defender" | "Midfielder" | "Attacker";
  team: TeamRef;
  rating: number;
  minutes: number;
  goals: number | null;
  assists: number | null;
  fixture_id: number;
}

export interface RecapEleven {
  formation: string;
  /** The goalkeeper first, then each line. */
  players: RecapPlayer[];
}

export interface RecapNext {
  round: string;
  matchday: number | null;
  first_at: Iso;
  matches: number;
}

export interface RoundRecap {
  version: string;
  competition: { id: number; name: string; country: string | null };
  season: number;
  round: string;
  matchday: number;
  first_at: Iso;
  last_at: Iso;
  /** Its decided matches, in the order they were played. */
  matches: RecapMatch[];
  /** Matches of it still to be played: put off or called off. */
  moved: number;
  /** Null: the table before it cannot be told. */
  moves: RecapMove[] | null;
  lead: RecapLead | null;
  eleven: RecapEleven | null;
  next: RecapNext | null;
}
