/** How the season of a competition ends (UX-635): `GET /competitions/{id}/season-outlook`, `season-outlook-v1`. */
import type { Iso, TeamRef } from "./types";

export type OutlookLineKind =
  | "champion"
  | "next_phase"
  | "playoff_place"
  | "promotion"
  | "continental"
  | "relegation_playoff"
  | "relegation"
  | "eliminated";

/** What a place of the table gives: one column of it. */
export interface OutlookLine {
  kind: OutlookLineKind;
  label: { es: string; en: string };
  first: number | null;
  last: number | null;
  /** The place gives it unless a cup or a condition of the regulation moves it. */
  conditional: boolean;
  by: "table" | "split" | "knockout";
}

export interface OutlookShare {
  /** From 0 to 1; null, nothing is said of it. */
  share: number | null;
  /** Proved by the results. A share of 1 or 0 proves nothing. */
  decided: "in" | "out" | null;
}

export interface OutlookNext {
  match_id: number;
  kickoff_at: Iso;
  home: boolean;
  rival: TeamRef;
  win: Array<number | null> | null;
  draw: Array<number | null> | null;
  loss: Array<number | null> | null;
}

export interface OutlookTeam {
  team: TeamRef;
  place: number | null;
  points: number;
  played: number;
  left: number;
  /** A club's second team, which cannot go up. */
  second_team: boolean;
  lines: OutlookShare[];
  places: number[] | null;
  /** Eight times of ten. */
  ends_with: { low: number; mid: number; high: number } | null;
  next: OutlookNext | null;
}

export interface OutlookRace {
  days: string[];
  clubs: Array<{ team_id: number; shares: Array<number | null> }>;
}

/** Of every club given about as much of the title in seasons the count had not seen, how many of a hundred were champions. */
export interface OutlookRecord {
  low: number;
  high: number;
  happened: number;
  seasons: number;
  leagues: number;
}

export interface OutlookTable {
  key: string;
  name: string;
  group: string | null;
  has_split: boolean;
  played: number;
  left: number;
  lines: OutlookLine[];
  teams: OutlookTeam[];
  race: OutlookRace | null;
  record: OutlookRecord | null;
}

export interface SeasonOutlook {
  version: string;
  competition: { id: number; name: string; country: string | null };
  season: number;
  as_of: Iso;
  seasons_played: number;
  tables: OutlookTable[];
}
