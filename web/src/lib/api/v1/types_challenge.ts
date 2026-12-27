/** «El reto del día» (UX-526; backend/src/fbi/api/contracts/challenge.py). What is closed is never here: only that it is, and what opens it. */

export type ChallengeState = "open" | "solved" | "lost";

export interface ChallengeClub {
  /** PrediGol's team; null when it is not one of them. */
  id: number | null;
  name: string;
  logo_url: string | null;
}

/** A club he was at, in order: the first one at the top, today's at the end. */
export interface ChallengeStop {
  /** The year he arrived; null when he was already there as far back as it is known. */
  since: number | null;
  /** Null while it is closed. */
  club: ChallengeClub | null;
  /** What opens it: a miss, or the last one (his club today). Null once open. */
  opens: "miss" | "last" | null;
}

export interface ChallengeRecord {
  /** Days in a row, up to today or, while today's is still to play, to yesterday. */
  streak: number;
  played: number;
  solved: number;
  /** Of the ones solved; null with none. */
  mean_tries: number | null;
}

export interface Challenge {
  number: number;
  /** Colombia's day. */
  day: string;
  next_at: string;
  tries: number;
  tries_used: number;
  state: ChallengeState;
  position: string;
  age: number;
  /** Null until the first miss. */
  country: string | null;
  stops: ChallengeStop[];
  /** The players the reader said that were not him, in order. */
  missed: { id: number; name: string }[];
  /** Only once the game ended. */
  answer: { id: number; name: string; country: string | null; photo_url: string | null } | null;
  record: ChallengeRecord;
}

/** A player to say. */
export interface ChallengeName {
  id: number;
  name: string;
  country: string | null;
  /** The year of birth. */
  born: number | null;
}
