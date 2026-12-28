/**
 * What a player did in each season of his career, club by club and competition by competition (BE-152): `GET /players/{id}/career`. Mirrors
 * backend/src/fbi/api/contracts/player_career.py. A null is not recorded, never a 0.
 */
import type { Dec, Iso } from "./types";

export interface CareerSeason {
  /** The year it begins in. */
  season: number;
  /** It ends in another year: 2025 is «2025-26» (UX-566). Null: nobody told its dates. */
  crosses_year?: boolean | null;
  competition: string | null;
  /** Null for a competition without a page here; the same with `team_id`. */
  competition_id: number | null;
  competition_country: string | null;
  friendly: boolean;
  /** With his national side. */
  national: boolean;
  team: string | null;
  team_id: number | null;
  team_logo: string | null;
  appearances: number | null;
  starts: number | null;
  minutes: number | null;
  goals: number | null;
  assists: number | null;
  yellow_cards: number | null;
  red_cards: number | null;
  penalties_scored: number | null;
  /** Of who keeps goal. */
  goals_conceded: number | null;
  saves: number | null;
  rating: Dec | null;
}

export interface PlayerCareer {
  player_id: number;
  /** The newest season first; in it the club before the national side, and a competition before the friendlies. */
  seasons: CareerSeason[];
  /** Seasons in which he had a club and there is no figure of. */
  missing: number[];
  updated_at: Iso | null;
}
