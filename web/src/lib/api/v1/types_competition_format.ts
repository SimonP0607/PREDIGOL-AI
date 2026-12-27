/** How a competition is played: `competition-format-v1` (UX-392; backend/src/fbi/api/contracts/competition_format.py). */

export type FormatKind = "league" | "groups" | "league_phase" | "knockout";
export type FormatStake = "title" | "promotion" | "stay_up" | "continental";
export type FormatVia = "winner" | "qualification" | "promotion" | "relegation";
export type FormatPlaceKind =
  | "champion"
  | "next_phase"
  | "playoff_place"
  | "continental"
  | "relegation"
  | "relegation_playoff"
  | "promotion"
  | "eliminated"
  | "title_playoff";

export interface FormatCompetition {
  /** Null for a competition PrediGol does not follow. */
  id: number | null;
  name: string;
  country: string | null;
}

export interface FormatPlace {
  kind: FormatPlaceKind;
  first: number | null;
  last: number | null;
  /** The last so many places. */
  bottom: number | null;
  per_group: boolean;
  /** It depends on something the table does not say: other results, a licence. */
  conditional: boolean;
  /** The round it goes on to, in the provider's words; of `to` when there is one. Null when the regulation does not name it. */
  enters: string | null;
  to: FormatCompetition | null;
}

export interface FormatStep {
  kind: FormatKind;
  /** Of a knock-out phase. */
  stake: FormatStake | null;
  /** The provider's names of its rounds, without the matchday. */
  rounds: string[];
  /**
   * Of a knock-out phase, for each of `rounds`: what the competition's rules call it where the provider's label is not its name, as the
   * header of its matches says it (IA-504); null where the label says it.
   */
  names: Array<{ es: string; en: string } | null>;
  teams: number | null;
  groups: number | null;
  group_size: number | null;
  matches: number | null;
  twice: boolean;
  carries: boolean;
  halved: boolean;
  places: FormatPlace[];
  /**
   * `goal_difference`; `points:earlier` on the matches of the phase before and `:own` on this phase's alone; `playoff:decisive` only when
   * something is at stake, `:complete` once the phase is over, `:h2h_complete` once the level teams have played each other every match.
   */
  ties: string[];
  ties_of_two: string[];
  /** While the phase is being played, where the regulation has another list. */
  ties_live: string[];
  /** When the matches between the level teams count; null: always. */
  h2h: "all_played" | "equal_played" | null;
  /** They are not looked at when more teams than this are level. */
  h2h_up_to: number | null;
  legs: 1 | 2 | 3 | null;
  /** Who meets whom (IA-528): by the places of a table or a ranking, by a draw for the round, or by what was fixed before it. */
  pairing?: "by_rank" | "draw" | "bracket" | null;
  /** Who is at home, in the second match of a tie of two; `neutral`: a ground neither chooses; `fixed`: the rules name which. */
  home?: "higher_seed" | "lower_division" | "higher_division" | "draw" | "neutral" | "fixed" | null;
  decides: string[];
  /** The kick-off of its first and of its last match in the season's calendar; null while it has none. */
  first: string | null;
  last: string | null;
  /** It is being played. */
  now: boolean;
  /** Of a single match, the final at one ground: where it is played. */
  venue: { name: string; city: string | null } | null;
}

/** Who takes places of another competition; `table_rank`: the best placed with no place yet. */
export interface FormatTaker {
  source: "champion" | "cup_winner" | "table_rank";
  places: number;
  /** Of a champion: which of `tournaments`, from 0. */
  tournament: number | null;
  cup: FormatCompetition | null;
}

export interface FormatSpots {
  kind: "continental" | "promotion";
  to: FormatCompetition | null;
  takers: FormatTaker[];
}

/** `final`: of a league that splits. `year`: of the season's tournaments. `average`: of several seasons. */
export interface FormatTable {
  kind: "final" | "year" | "average";
  seasons: number;
  /** Ranked on points per match. */
  per_match: boolean;
  /** What it adds up of its tournaments: every match, the ones of their tables, or the first phase of each alone. */
  adds: "everything" | "tables" | "first" | null;
  /** The clubs of each group of the split keep its places. */
  halves: boolean;
  ties: string[];
  /** Of an average: its ties are broken on this season's matches, or over the seasons the level clubs have both counted. */
  ties_over: "season" | "seasons" | null;
  /** Of an average: the clubs that count other seasons. */
  clubs: Array<{ name: string; seasons: number[] }>;
  places: FormatPlace[];
  spots: FormatSpots[];
}

export interface FormatTournament {
  name: string;
  steps: FormatStep[];
  /** The final table, when it adds up the phases. */
  table: FormatTable | null;
}

export interface CompetitionFormat {
  version: string;
  competition_id: number;
  /** The season these rules are of; null when no regulation was read. */
  season: number | null;
  current_season: number | null;
  format: string | null;
  legs: "single" | "two_legged" | "mixed" | null;
  aggregate: "annual_table" | "averages" | "annual_and_averages" | null;
  /** In Spanish, only while no regulation was read. */
  text: string | null;
  organiser: string | null;
  /** The official name, when it is not the one the page shows. */
  official: string | null;
  aka: string[];
  confederation: string | null;
  /** Of a league: its level in its country, from 1. */
  division: number | null;
  reserves: "allowed" | "barred" | null;
  points: { win: number; draw: number; loss: number; shootout: number } | null;
  tournaments: FormatTournament[];
  /** The ones that add up several tournaments or seasons. */
  tables: FormatTable[];
  links: Array<{ via: FormatVia; competition: FormatCompetition }>;
  /** `text` in Spanish; `text_en`, the same in English (IA-592; absent before that release). */
  changes: Array<{
    season: number;
    text: string;
    text_en?: string | null;
    official: boolean;
    url: string | null;
  }>;
  source: FormatSource | null;
  /** The other documents read beside the regulation. */
  documents: FormatSource[];
}

export interface FormatSource {
  title: string | null;
  /** IA-592: the title with what the document is in English, when `title` says it in Spanish. Absent before that release. */
  title_en?: string | null;
  publisher: string | null;
  url: string;
  read_on: string | null;
}
