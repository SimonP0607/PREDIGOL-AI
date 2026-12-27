/**
 * Match Center detail, Live board, Players and Admin - mirrored from
 * football-intelligence-v2 src/fbi/api/contracts/center.py.
 */
import type { ComponentHealth, Dec, Iso, RoundName, Section } from "./types";

export type Side = "home" | "away";

export interface TeamStatLine {
  side: Side;
  shots: number | null;
  shots_on_target: number | null;
  shots_off_target: number | null;
  shots_blocked: number | null;
  shots_inside_box: number | null;
  shots_outside_box: number | null;
  corners: number | null;
  fouls: number | null;
  offsides: number | null;
  yellow_cards: number | null;
  red_cards: number | null;
  saves: number | null;
  possession_pct: Dec | null;
  passes: number | null;
  passes_accurate: number | null;
  expected_goals: Dec | null;
  fetched_at: Iso;
  /** Always null since IA-592: whose the numbers are is not for a reader's page. */
  source?: string | null;
}

export interface MatchEvent {
  seq: number;
  minute: number;
  extra_minute: number | null;
  side: Side | null;
  /** Who the event is about; in a substitution, who goes off (UX-413). */
  player: string | null;
  player_id: number | null;
  /** Who gave the assist; in a substitution, who comes on. */
  assist: string | null;
  /** Absent from an older API. */
  assist_id?: number | null;
  type: string;
  detail: string | null;
  comments: string | null;
}

/** The provider's season aggregate of a player for this match's team, in this competition. */
export interface MatchPlayerSeason {
  appearances: number | null;
  /** Matches started. */
  lineups: number | null;
  minutes: number | null;
  goals: number | null;
  assists: number | null;
  yellow_cards: number | null;
  red_cards: number | null;
  /** The team's finished matches in this competition before kick-off: "started 7 of 8". */
  team_matches?: number | null;
  observed_at: Iso;
}

export interface LineupPlayer {
  provider_player_id: number;
  player_id: number | null;
  name: string | null;
  number: number | null;
  position: string | null;
  grid: string | null;
  starter: boolean;
  /** The provider's photo URL as stored; null: initials, never a guessed URL. */
  photo_url?: string | null;
  /** His season in this competition (provider aggregate); null when not stored. */
  season?: MatchPlayerSeason | null;
}

export interface TeamLineup {
  side: Side;
  formation: string | null;
  coach: string | null;
  players: LineupPlayer[];
  coach_provider_id?: number | null;
  /** The coach's photo as /coachs stored it; null when none is stored (initials, never a guessed URL). */
  coach_photo_url?: string | null;
}

export interface PlayerLine {
  provider_player_id: number;
  player_id: number | null;
  side: Side;
  name: string | null;
  minutes: number | null;
  rating: Dec | null;
  goals: number | null;
  assists: number | null;
  shots: number | null;
  shots_on: number | null;
  passes: number | null;
  key_passes: number | null;
  tackles: number | null;
  yellow_cards: number | null;
  red_cards: number | null;
  saves: number | null;
  substitute: boolean | null;
  photo_url?: string | null;
  /** The position he played in this match (G, D, M, F). */
  position_played?: string | null;
  offsides?: number | null;
  dribbled_past?: number | null;
  penalties_won?: number | null;
  penalties_committed?: number | null;
  penalties_saved?: number | null;
  /** UX-345 (lámina J05): his duels, dribbles, fouls drawn and, for who kept goal, the goals conceded. */
  duels_total?: number | null;
  duels_won?: number | null;
  dribbles_attempts?: number | null;
  dribbles_success?: number | null;
  fouls_drawn?: number | null;
  goals_conceded?: number | null;
}

/** What the fixture's payloads say beyond the score: referee, winner flags, half starts. */
export interface MatchFacts {
  /** The person's name when the identity is at the newest observation, otherwise the string the provider wrote. */
  referee: string | null;
  referee_country: string | null;
  /** The referee's id (`core.referees`); null while the identity has not caught up, or when nobody is named. */
  referee_id?: number | null;
  home_winner: boolean | null;
  away_winner: boolean | null;
  first_half_at: Iso | null;
  second_half_at: Iso | null;
  observed_at: Iso;
  payload_hash: string;
  normalizer_version: string;
}

/** BE-141: how long he had not played for this team at the kick-off, counted in its matches. It says nothing of his health. */
export interface IdleSpell {
  /** The last match he played for the team before this one; null when none of the ones counted. */
  last_played_at: Iso | null;
  /** The team's matches since then without him, in a row; 0 when he played the last one. */
  missed: number;
  /** The team's matches since then that do not tell whether he played. */
  unknown: number;
}

export interface Absence {
  side: Side | null;
  player: string | null;
  player_id: number | null;
  type: string | null;
  reason: string | null;
  /** The player's photo, when the provider has one. */
  photo_url?: string | null;
  /** The player's position as the provider files it. */
  position?: string | null;
  /** When the provider reported this absence. */
  fetched_at?: Iso | null;
  /** How much he plays: his season in this competition (provider aggregate). */
  season?: MatchPlayerSeason | null;
  /** IA-275: how much the absence weighs, judged on the server (`keeper`, `scorer`, `starter`, in that order; empty when none). Absent before that release. */
  importance?: Array<"keeper" | "scorer" | "starter"> | null;
  /** BE-141: how long he had not played for the team; null when nothing tells it. Absent before that release. */
  idle?: IdleSpell | null;
  /**
   * IA-587: why he is out when `reason` says nothing («Inactive»), as a page read for this match told it: the reason in the same words as `reason`,
   * with the outlet and its link. Null when nobody told it. Absent before that release.
   */
  cause?: AbsenceCause | null;
}

export interface AbsenceCause {
  reason: string;
  source_name: string;
  source_url: string | null;
}

export interface StandingLine {
  side: Side;
  team: string;
  rank: number;
  points: number;
  played: number;
  wins: number;
  draws: number;
  losses: number;
  goals_for: number;
  goals_against: number;
  form: string | null;
  group: string | null;
  snapshot_at: Iso;
  before_kickoff: boolean;
  /** The provider's zone ("Promotion - Champions League"), as it words it. */
  description?: string | null;
  /** When the provider was last asked for this table (an unchanged answer moves only this). */
  checked_at?: Iso | null;
  /** Whether the table reflects every match played before this one. */
  table_state?: "FRESH" | "STALE" | "UNKNOWN" | "UNAVAILABLE";
  table_reason?: string;
  /** The provider's label of the table the row comes from ("Clausura", "Apertura - Group A"). */
  table?: string | null;
  table_key?: string | null;
  table_kind?: TableKind | null;
  table_teams?: number | null;
  /** The stage the table ranks, and its phase (null for an aggregate). */
  stage?: string | null;
  phase?: string | null;
  /** This match's own stage, from its round label. */
  fixture_stage?: string | null;
  /** Why this table: the match's stage, its phase's league stage (knock-out), or the league stage before it. */
  selection?: TableSelection | null;
  team_logo?: string | null;
}

/** full: the stage's table; group: one of several (groups, conferences); ranking: across groups
 * (third-placed teams); aggregate: several stages (an annual table); other: not a stage (periods). */
export type TableKind = "full" | "group" | "ranking" | "aggregate" | "other";
export type TableSelection = "fixture_stage" | "phase_league_stage" | "previous_stage";

export interface FormMatch {
  fixture_id: number;
  kickoff_at: Iso;
  opponent: string;
  venue: "H" | "A";
  goals_for: number;
  goals_against: number;
  result: "W" | "D" | "L";
}

export interface TeamForm {
  side: Side;
  team: string;
  matches: FormMatch[];
}

export interface H2HMatch {
  fixture_id: number;
  kickoff_at: Iso;
  competition: string;
  /** The country of the competition: with it «Super Cup» is «Supercopa de España» (`nations.ts`, UX-415). Absent from an older API. */
  competition_country?: string | null;
  home: string;
  away: string;
  /** The final score, extra time in, shoot-out out. */
  goals_home: number;
  goals_away: number;
  /** The 90 minutes: what the head-to-head record counts and what every market settles on. */
  regulation_goals_home: number;
  regulation_goals_away: number;
  after_extra_time: boolean;
  /** The shoot-out, when there was one. */
  penalties_home: number | null;
  penalties_away: number | null;
  /** What kind of meeting it was, against the match being described. */
  scope: "same_competition" | "same_kind" | "other_official" | "friendly";
  /** Where this match's HOME side played that day. */
  home_side_was: "home" | "away" | "neutral";
  /** What the meeting weighs for this match, 0 to 1 (a description, not a fitted signal). */
  weight: number;
}

export interface LiveState {
  observed_at: Iso;
  source: "fixture_feed" | "odds_feed";
  status: string;
  elapsed: number | null;
  extra: number | null;
  goals_home: number | null;
  goals_away: number | null;
}

export interface LiveQuote {
  market_key: string | null;
  provider_bet_id: number;
  selection: string;
  line: Dec;
  odds: Dec | null;
  suspended: boolean;
  main_line: boolean | null;
  captured_at: Iso;
  minute: number | null;
}

export interface LiveMove {
  market_key: string | null;
  selection: string;
  line: Dec;
  captured_at: Iso;
  minute: number | null;
  score: string | null;
  previous_odds: Dec | null;
  odds: Dec | null;
  delta: Dec | null;
  kind: "moved" | "withdrawn" | "offered" | "suspended" | "available" | "other";
}

/** The stage of the competition a match belongs to: the words of its round label, read by one classifier. */
export interface MatchStage {
  /** The round without its match day: "Round of 16", "Regular Season", "Group Stage". */
  name: string;
  kind: "league" | "knockout" | "qualifying" | "friendly" | "unresolved";
  role:
    | "league"
    | "group"
    | "knockout"
    | "playoff"
    | "final"
    | "third_place"
    | "placement"
    | "qualifying"
    | "friendly"
    | "unresolved";
  /** "round_of_16", "quarter_final", "final"...; null when the round has no standard name. */
  round_key: string | null;
  is_replay: boolean;
  /** Its place among the competition season's stages, in order of play. */
  ordinal: number;
}

/** A score from THIS match's home and away: the left side of the header is the left side of the score. */
export interface TieScore {
  home: number;
  away: number;
}

/** One match of the tie, as it was played (home and away of THAT match). */
export interface TieLeg {
  fixture_id: number;
  leg: number | null;
  kickoff_at: Iso;
  home: string;
  away: string;
  status: string;
  status_group: string;
  /** Final goals, extra time included; null when no result is stored. */
  goals_home: number | null;
  goals_away: number | null;
  extra_time: boolean;
  shootout_home: number | null;
  shootout_away: number | null;
  /** This is the match the page is about. */
  is_this: boolean;
}

export type TieDecidedBy =
  | "normal_time"
  | "extra_time"
  | "penalties"
  | "aggregate"
  | "away_goals"
  | "tiebreak"
  | "walkover"
  | "series";

/** Who went through: said only once THIS match is over and the tie is decided. */
export interface TieOutcome {
  /** "home" or "away" of THIS match. */
  winner: Side;
  decided_by: TieDecidedBy;
  shootout: TieScore | null;
  /** The provider's winner flag disagrees with the goals (an administrative decision). */
  contradicted: boolean;
}

/** The tie this match is a leg of, told as of now. Scores are from THIS match's home and away. */
export interface MatchTie {
  format: "single" | "two_legged" | "replay" | "series";
  state: "scheduled" | "in_progress" | "decided" | "unresolved";
  /** This match's place in the tie (1 = first), when known. */
  leg: number | null;
  /** Matches the format plans (2 for a two-legged tie). */
  legs: number;
  /** Matches of the tie with a final result. */
  played: number;
  /** The legs played before this one, summed; null when there are none or no aggregate applies. */
  aggregate_before: TieScore | null;
  /** Every leg with a final result, this one included once it is over; null when none applies. */
  aggregate: TieScore | null;
  outcome: TieOutcome | null;
  legs_list: TieLeg[];
}

export interface MatchCenter {
  fixture_id: number;
  status_group: string;
  statistics: Section<TeamStatLine[]>;
  events: Section<MatchEvent[]>;
  lineups: Section<TeamLineup[]>;
  players: Section<PlayerLine[]>;
  absences: Section<Absence[]>;
  standings: Section<StandingLine[]>;
  /** The whole table(s) the two rows come from. */
  standings_tables?: StandingsTable[];
  form: Section<TeamForm[]>;
  h2h: Section<H2HMatch[]>;
  live_states: Section<LiveState[]>;
  live_odds: Section<LiveQuote[]>;
  live_movement: Section<LiveMove[]>;
  facts?: MatchFacts | null;
  /** The stage of the competition; absent when the competition season has not been built. */
  stage?: MatchStage | null;
  /** The tie this match is a leg of; absent for a league match. */
  tie?: MatchTie | null;
}

export interface LiveTeam {
  id: number;
  name: string;
  logo_url?: string | null;
}

/** How much of a live match can actually be shown (0-100), from what is stored. */
export interface LiveCompleteness {
  score: number;
  level: "rich" | "partial" | "basic";
  signals: Record<
    "score" | "minute" | "events" | "stats" | "lineups" | "players" | "live_odds" | "markets",
    boolean
  >;
}

export interface LiveMatch {
  fixture_id: number;
  kickoff_at: Iso;
  competition: string;
  country: string | null;
  /** ISO code of the country (GB-ENG for a home nation): named in the reader's language (countryLabel). */
  country_code?: string | null;
  competition_id?: number | null;
  competition_logo?: string | null;
  competition_flag?: string | null;
  home: LiveTeam;
  away: LiveTeam;
  status: string;
  elapsed: number | null;
  extra: number | null;
  goals_home: number | null;
  goals_away: number | null;
  state_at: Iso;
  state_source: "fixture_feed" | "odds_feed";
  state_age_seconds: number;
  odds_feed_at: Iso | null;
  markets_offered: number | null;
  values_suspended: number | null;
  events: MatchEvent[];
  statistics: TeamStatLine[];
  main_odds: LiveQuote[];
  data_status: "ok" | "stale" | "no_odds";
  has_lineups?: boolean;
  has_player_stats?: boolean;
  completeness?: LiveCompleteness | null;
}

export interface LiveBoard {
  matches: LiveMatch[];
  followed_by_fixture_feed: number;
  priced_by_odds_feed: number;
  last_fixture_feed_at: Iso | null;
  last_odds_feed_at: Iso | null;
}

export interface PlayerSummary {
  id: number;
  provider_player_id: number;
  name: string;
  nationality: string | null;
  position: string | null;
  birth_date: string | null;
  /** The provider's photo URL as stored (profiles); null: initials. */
  photo_url?: string | null;
  team_logo?: string | null;
  national_team_logo?: string | null;
  /** The player's CLUB now (newest squad, else last club appearance) - never a national side. */
  team_id: number | null;
  team: string | null;
  /** "squad" | "appearances" - where the club came from. */
  club_source?: string | null;
  national_team_id?: number | null;
  national_team?: string | null;
  /** Whoever he last played for (club or national side). */
  last_team_id?: number | null;
  last_team?: string | null;
  /** His number in the club's squad; only in a team's list (UX-350). */
  shirt_number?: number | null;
  /**
   * Matches PLAYED (minutes > 0); an unused substitute is not an appearance. In a club's list: for that club, this season; null when too
   * many of its matches do not tell who played (UX-385).
   */
  apps: number | null;
  minutes: number | null;
  goals: number | null;
  assists: number | null;
  avg_rating: Dec | null;
  last_played: Iso | null;
}

export interface PlayerSeason {
  competition: string;
  /** The country of the competition: with it «Super Cup» is «Supercopa de España» (`nations.ts`, UX-415). Absent from an older API. */
  competition_country?: string | null;
  season: number;
  team: string | null;
  /** Null, like his starts and his minutes, when too many matches of his team do not tell who played (UX-385). */
  apps: number | null;
  starts: number | null;
  minutes: number | null;
  goals: number | null;
  assists: number | null;
  yellow_cards: number | null;
  red_cards: number | null;
  avg_rating: Dec | null;
  /** With his country, not his club. */
  national?: boolean;
  /** Whether it belongs to the season he is in, by his club's competition (UX-502). Absent from an older API. */
  current?: boolean | null;
}

export interface PlayerMatch {
  fixture_id: number;
  kickoff_at: Iso;
  competition: string;
  /** The country of the competition: with it «Super Cup» is «Supercopa de España» (`nations.ts`, UX-415). Absent from an older API. */
  competition_country?: string | null;
  team: string | null;
  opponent: string | null;
  minutes: number | null;
  rating: Dec | null;
  goals: number | null;
  assists: number | null;
  substitute: boolean | null;
}

export interface PlayerAbsence {
  fixture_id: number | null;
  kickoff_at: Iso | null;
  type: string | null;
  reason: string | null;
}

/** Where reference rows come from: the provider endpoint, the payload and when PrediGol last asked. */
export interface Provenance {
  source: string;
  observed_at: Iso | null;
  payload_hash: string | null;
  normalizer_version: string | null;
  checked_at: Iso | null;
}

export interface PlayerTransfer {
  transfer_date: string | null;
  /** The provider's text: a fee, "Loan", "Free", "N/A". */
  type: string | null;
  team_in_id: number | null;
  team_in_provider_id: number | null;
  team_in: string | null;
  team_out_id: number | null;
  team_out_provider_id: number | null;
  team_out: string | null;
}

export interface PlayerSidelined {
  type: string | null;
  start: string | null;
  end: string | null;
}

export interface PlayerTrophy {
  league: string | null;
  country: string | null;
  season: string | null;
  place: string | null;
}

/** The PROVIDER's season aggregate for one team in one competition (/players?league&season), as sent; its
 * rating is the provider's own metric. PrediGol's aggregate from the per-match statistics is `PlayerSeason`. */
export interface PlayerProviderSeason {
  season: number;
  provider_league_id: number;
  competition_id: number | null;
  competition: string | null;
  provider_team_id: number;
  team_id: number | null;
  team: string | null;
  national: boolean | null;
  appearances: number | null;
  lineups: number | null;
  minutes: number | null;
  goals: number | null;
  assists: number | null;
  yellow_cards: number | null;
  red_cards: number | null;
  rating: Dec | null;
  observed_at: Iso;
}

/** One team of a player's career as /players/teams lists it, seasons newest first. */
export interface PlayerCareerTeam {
  provider_team_id: number | null;
  team_id: number | null;
  team: string | null;
  team_logo: string | null;
  national: boolean | null;
  seasons: number[];
}

/** A streak at a club (plan F3, `core.player_spells`): from squad sheets, statistics and transfers. */
export interface PlayerClubSpell {
  provider_team_id: number;
  /** PrediGol's team when we hold the club. */
  team_id: number | null;
  team: string | null;
  /** First day of the streak; null: he was already there when the facts begin. */
  valid_from: string | null;
  /** Day he left (exclusive); null: he is still there as far as the facts say. */
  valid_to: string | null;
  source: "transfer" | "lineup" | "squad";
  matches: number;
  last_evidence: string;
  /** How the transfer is described by the provider ("Free", "Loan"...). */
  via: string | null;
}

/** A match of a senior national team whose squad sheet carries the player (plan F3, `core.player_national_caps`). */
export interface PlayerNationalCap {
  fixture_id: number;
  kickoff_at: string;
  team_id: number;
  team: string;
  opponent_id: number | null;
  opponent: string | null;
  competition: string | null;
  is_starter: boolean;
  /** true: he played; false: he stayed on the bench; null: the statistics of the match have not arrived. */
  appeared: boolean | null;
  minutes: number | null;
  goals_for: number | null;
  goals_against: number | null;
}

export interface PlayerDetail {
  player: PlayerSummary;
  firstname: string | null;
  lastname: string | null;
  height_cm: number | null;
  weight_kg: number | null;
  seasons: Section<PlayerSeason[]>;
  matches: Section<PlayerMatch[]>;
  absences: Section<PlayerAbsence[]>;
  transfers?: Section<PlayerTransfer[]> | null;
  sidelined?: Section<PlayerSidelined[]> | null;
  trophies?: Section<PlayerTrophy[]> | null;
  provider_seasons?: Section<PlayerProviderSeason[]> | null;
  career?: Section<PlayerCareerTeam[]> | null;
  club_history?: Section<PlayerClubSpell[]> | null;
  national_caps?: Section<PlayerNationalCap[]> | null;
  provenance?: Record<string, Provenance>;
}

export type LeaderListName = "topscorers" | "topassists" | "topyellowcards" | "topredcards";

export interface Leader {
  rank: number;
  provider_player_id: number;
  player_id: number | null;
  name: string | null;
  photo_url: string | null;
  team_id: number | null;
  provider_team_id: number | null;
  team: string | null;
  team_logo: string | null;
  appearances: number | null;
  minutes: number | null;
  goals: number | null;
  assists: number | null;
  penalties_scored: number | null;
  yellow_cards: number | null;
  yellowred_cards: number | null;
  red_cards: number | null;
  /** The provider's rating (its own metric), as sent; null for its 0 (not rated). */
  rating: Dec | null;
  /** Matches of this season the provider played him in but rated 0 (not rated): its season rating counts each as 0. */
  unrated_matches: number;
}

export interface LeaderList {
  kind: LeaderListName;
  rows: Leader[];
  provenance: Provenance;
  /** The matches of the season the list is counted from (IA-503); null: the provider's own list. */
  matches?: number | null;
  /** In the scorers counted from the matches: the goals nobody is named for. */
  unnamed?: number | null;
  /** The season the list is of when it is not the answer's (IA-508): the one just opened has no match played yet. */
  season?: number | null;
}

export interface SeasonRound {
  ordinal: number;
  round: string;
  /** The round by its competition's rules when `round` is not its name. Absent from an older API. */
  round_name?: RoundName | null;
  stage: string;
  phase: string;
  dates: string[];
  is_current: boolean;
}

export interface CompetitionReference {
  competition_id: number;
  season: number;
  leaders: Section<LeaderList[]>;
  rounds: Section<SeasonRound[]>;
  rounds_provenance: Provenance | null;
  current_rounds: string[];
}

export interface ProviderPrediction {
  observed_at: Iso;
  winner_team_id: number | null;
  winner_name: string | null;
  winner_comment: string | null;
  win_or_draw: boolean | null;
  under_over: string | null;
  goals_home: string | null;
  goals_away: string | null;
  advice: string | null;
  percent_home: Dec | null;
  percent_draw: Dec | null;
  percent_away: Dec | null;
  comparison: Record<string, { home?: string; away?: string }> | null;
  payload_hash: string;
  normalizer_version: string;
}

/** Admin only: the provider's own forecast - auxiliary, never PrediGol's model, never a pick. */
export interface ProviderPredictionView {
  fixture_id: number;
  label: string;
  history: ProviderPrediction[];
  checks: number;
}

export interface AdminCount {
  label: string;
  value: number | null;
  at: Iso | null;
  note: string | null;
  /** Stable machine name; the label is English text, the UI translates by this. */
  key?: string | null;
}

export interface BackfillProgress {
  kind: string;
  total: number;
  done: number;
  pending: number;
  running: number;
  failed: number;
  other: number;
  last_completed_at: Iso | null;
}

export interface AdminError {
  run_id: number;
  job_type: string;
  status: string;
  started_at: Iso;
  error: string | null;
}

export interface BackupFile {
  name: string;
  location: string;
  bytes: number;
  modified_at: Iso;
}

export interface AdminQuota {
  date: string;
  spent: number;
  budget: number;
  remaining: number;
  plan_limit_per_day: number;
  ledger_api_calls: number;
  provider_status: ComponentHealth;
}

export interface AdminOverview {
  backend_version: string;
  code_version: string;
  schema_revision: string | null;
  database_bytes: number | null;
  worker: ComponentHealth;
  quota: AdminQuota;
  jobs_next: Record<string, string | null>;
  migration: Section<BackfillProgress[]>;
  captures: AdminCount[];
  errors: Section<AdminError[]>;
  quality: AdminCount[];
  backups: Section<BackupFile[]>;
}

/** A row's home or away games; the provider gives no points for them (3 a win, 1 a draw). */
export interface TableSplit {
  played: number | null;
  wins: number | null;
  draws: number | null;
  losses: number | null;
  goals_for: number | null;
  goals_against: number | null;
}

export interface TableRow {
  rank: number;
  team_id: number;
  team: string;
  played: number;
  wins: number;
  draws: number;
  losses: number;
  goals_for: number;
  goals_against: number;
  points: number;
  form: string | null;
  group: string | null;
  team_logo?: string | null;
  goals_diff?: number | null;
  /** The provider's zone ("Promotion - Libertadores"). */
  description?: string | null;
  zone_status?: string | null;
  home?: TableSplit | null;
  away?: TableSplit | null;
  /** IA-391: the row's zone as the reading tells it of that side, only in a table whose `zones_reviewed` is true. */
  zone?: RowZone | null;
  /** IA-391: the row's concrete place (stakes-v6), only with FBI_CONTEXT_PLACES on. */
  place?: string | null;
}

/** IA-391: the kinds of zone a reviewed table's row can carry (the reading's own). */
export type RowZone = "title" | "europe" | "promotion" | "playoff" | "relegation";

/** One stage of the season, from the fixtures' round labels ("Clausura - 12" -> Clausura). */
export interface SeasonStage {
  name: string;
  phase: string;
  kind: "league" | "knockout" | "qualifying" | "friendly";
  first_kickoff: Iso | null;
  last_kickoff: Iso | null;
  fixtures: number;
  finished: number;
  /** Kick-off of its last finished match. */
  last_finished?: Iso | null;
  tables: number;
  is_current: boolean;
}

/**
 * BE-121 (plan PM, PM-05-08): where a one-stage table stands in its stage. `current_round` is the provider's current round of the
 * stage; `stage_finished`, every match of the stage decided (then `current` equals `total`).
 */
export interface StageMatchday {
  current: number;
  total: number;
  basis: "current_round" | "stage_finished";
}

/** One table of the provider's answer, kept apart from the season's other tables. */
export interface StandingsTable {
  key: string;
  label: string;
  stage: string | null;
  stages: string[];
  phase: string | null;
  kind: TableKind;
  method: "label" | "games" | "single" | "unmapped";
  agreement: string;
  note: string;
  is_current: boolean;
  rows: TableRow[];
  /** IA-391: its rows' zone and place were read with the season's rules; then the provider's description is not a zone to
   * paint, and a row with zone null is in no zone. Absent from an API older than IA-391: false. */
  zones_reviewed?: boolean;
  /** BE-121: its matchday, only on a one-stage table (`full` or `group`) whose stage's whole calendar is known; null on a
   * one-match table, in a knockout or with the calendar not yet whole. Absent from an API older than BE-121. */
  matchday?: StageMatchday | null;
}

export interface CompetitionTable {
  competition_id: number;
  season: number;
  snapshot_at: Iso;
  seasons?: number[];
  stages?: SeasonStage[];
  /** Each table apart, in stage order (Apertura, Clausura, groups, a ranking, an aggregate). */
  tables?: StandingsTable[];
  mapping_version?: string;
  /** IA-514: the provider gives no table of this season; these are PrediGol's, from its matches and the rulebook. */
  computed?: boolean;
  /** Deprecated: every table's rows flattened. */
  rows: TableRow[];
}
