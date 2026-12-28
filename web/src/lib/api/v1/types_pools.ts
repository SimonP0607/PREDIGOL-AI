/** «La polla» (UX-563; backend/src/fbi/api/contracts/pools.py). */
import type { Iso, RoundName } from "./types";
import type { CompetitionBadge, TeamBadge } from "./types_product";

export interface PoolScore {
  home: number;
  away: number;
}

export interface PoolHead {
  id: number;
  name: string;
  /** PrediGol's own, open to every reader: the page writes its name. */
  official: boolean;
  /** The reader made it. */
  mine: boolean;
  competition: CompetitionBadge;
  /** Of a season with two champions, the one it follows. */
  tournament: string | null;
  /** The only round it follows; null when it goes to the end. */
  round: string | null;
  round_name?: RoundName | null;
  state: "open" | "ended" | "closed";
  /** PrediGol plays in it. */
  predigol: boolean;
  /** The readers in it. */
  people: number;
  /** The rows of its table: the readers and PrediGol. */
  players: number;
}

export interface PoolCard extends PoolHead {
  /** The reader's, once a match of it ended. */
  place: number | null;
  /** Its matches of the next seven days without a score of the reader's. */
  missing: number;
}

export interface PoolMissing {
  count: number;
  /** When the first of them starts: until then it takes a score. */
  first_at: Iso;
  pool_id: number;
  round: string | null;
}

export interface Pools {
  /** The name the others of a group see of the reader. */
  seen_as: string;
  /** It says part of their address: they choose another first. */
  must_name: boolean;
  missing: PoolMissing | null;
  pools: PoolCard[];
  /** PrediGol's own while it is going, for a reader who is not in it. */
  official: (PoolHead & { code: string }) | null;
}

/** ahead: it takes scores. closed: its time came and it has not started. void: not decided on the pitch. */
export type PoolMatchState = "ahead" | "closed" | "live" | "finished" | "postponed" | "void";

export interface PoolMatch {
  fixture_id: number;
  kickoff_at: Iso;
  state: PoolMatchState;
  home: TeamBadge;
  away: TeamBadge;
  /** The reader's. */
  said: PoolScore | null;
  /** At ninety minutes once it finished; the goals so far while it is played. */
  score: PoolScore | null;
  points: number | null;
}

export interface PoolRound {
  round: string;
  round_name?: RoundName | null;
  starts_at: Iso;
  ends_at: Iso;
  matches: number;
  /** Still to start, without a score of the reader's. */
  missing: number;
  finished: number;
}

export interface PoolSheet {
  pool: PoolHead;
  /** What its link carries: /polla/i/{code}. */
  code: string;
  rounds: PoolRound[];
  round: string | null;
  matches: PoolMatch[];
}

export interface PoolRow {
  place: number;
  name: string;
  me: boolean;
  predigol: boolean;
  points: number;
  exact: number;
  move: "up" | "down" | "same" | null;
}

export interface PoolTable {
  pool: PoolHead;
  code: string;
  /** With a match that ended, so far. */
  rounds: number;
  players: number;
  rows: PoolRow[];
  /** The reader's own row when it is not among them. */
  me: PoolRow | null;
  last: {
    round: string;
    round_name?: RoundName | null;
    points: number;
    exact: number;
    place: number;
  } | null;
}

export interface PoolSaid {
  name: string;
  me: boolean;
  predigol: boolean;
  said: PoolScore | null;
  points: number | null;
}

export interface PoolGame {
  pool: PoolHead;
  match: PoolMatch;
  rows: PoolSaid[];
  /** How many said each result, of the whole group. */
  split: { home: number; draw: number; away: number };
}

export interface PoolPerson {
  member: number;
  name: string;
  me: boolean;
  owner: boolean;
  /** Put out by whoever made the group: only they are told. */
  out: boolean;
}

export interface PoolPeople {
  pool: PoolHead;
  code: string;
  /** How many fit; null in PrediGol's own. */
  most: number | null;
  /** Empty in PrediGol's own. */
  people: PoolPerson[];
}

export interface PoolOption {
  competition: CompetitionBadge;
  tournament: string | null;
  round: string | null;
  round_name?: RoundName | null;
  starts_at: Iso;
  /** One of the reader's competitions - or of the ones suggested, while they follow none. */
  followed: boolean;
}

export interface PoolOptions {
  seen_as: string;
  must_name: boolean;
  options: PoolOption[];
}

export interface PoolInvite {
  name: string;
  official: boolean;
  competition: CompetitionBadge;
  tournament: string | null;
  round: string | null;
  round_name?: RoundName | null;
  state: PoolHead["state"];
  people: number;
  predigol: boolean;
  full: boolean;
  teams: TeamBadge[];
}

export interface PoolIn {
  name: string;
  competition_id: number;
  /** True: the next round to be played alone. */
  only_round: boolean;
  predigol: boolean;
}
