/** «¿Quién gana?» (UX-527; backend/src/fbi/api/contracts/votes.py). */

export type VoteChoice = "home" | "draw" | "away";

/** Of 1, how much goes to each result at ninety minutes. */
export type VoteSplit = Record<VoteChoice, number>;

export interface VoteViews {
  readers: {
    total: number;
    /** Null with fewer votes than `needed`. */
    split: VoteSplit | null;
    needed: number;
  };
  predigol: VoteSplit | null;
  /** Only before the match, and never to a reader who sees no prices. */
  houses: VoteSplit | null;
}

/** The reader against PrediGol, in the finished matches both said something of. */
export interface VoteDuel {
  votes: number;
  compared: number;
  reader: number;
  predigol: number;
  needed: number;
}

export interface MatchVote {
  fixture_id: number;
  /** It has not started: it takes votes. */
  open: boolean;
  mine: VoteChoice | null;
  /** Null while the reader could still vote and has not. */
  views: VoteViews | null;
  /** At ninety minutes, once it finished. */
  result: VoteChoice | null;
  /** PrediGol's likeliest result when it started, once it finished. */
  predigol: VoteChoice | null;
  duel: VoteDuel;
}
