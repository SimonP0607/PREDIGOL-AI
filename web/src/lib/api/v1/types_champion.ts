/** Who won the last final of a competition: `champion-v1` (UX-629; backend/src/fbi/api/contracts/champion.py). */
import type { TieDecidedBy } from "./types_center";
import type { RecapMatch, RecapNext } from "./types_round_recap";
import type { TeamRef } from "./types";

export interface FinalScore {
  champion: number;
  runner_up: number;
}

export interface Champion {
  version: string;
  competition: { id: number; name: string; country: string | null };
  season: number;
  /** «Clausura - Final»: the title of a tournament of the season; «Final»: of the season. */
  round: string;
  champion: TeamRef;
  runner_up: TeamRef;
  decided_by: TieDecidedBy;
  /** Of the whole final, extra time in and the shoot-out out. Null: nothing is added up (a replay, a series). */
  goals: FinalScore | null;
  shootout: FinalScore | null;
  matches: RecapMatch[];
  next: RecapNext | null;
}
