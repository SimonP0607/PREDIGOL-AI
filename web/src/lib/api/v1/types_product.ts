/**
 * Types for the product endpoints: /home, /picks, /parlays/{kind}.
 * Mirrors fbi.api.contracts.product. Where a block is empty its `reason` is a CODE
 * (no_qualified_picks, no_value_now, ...) that the UI translates.
 */
import type { Dec, Iso, MatchPhase, Section } from "./types";
import type { LiveMatch } from "./types_center";

export type ProductSource = "qualified" | "shadow_preview";
export type PriceFreshness = "fresh" | "aging" | "stale" | "none";

/**
 * The visible state of a pick (plan UX, B3; fbi/picks/user_status.py, the one table): RECOMMENDED, CAUTION (the applied AI
 * review downgrades it), NOT_RECOMMENDED (no value at its price, or the applied review rejects it) or EVALUATION (a shadow
 * pick). A reader is shown RECOMMENDED picks only (UX-002, «solo verde»); the others reach the owner's preview alone.
 */
export type UserStatus = "RECOMMENDED" | "CAUTION" | "NOT_RECOMMENDED" | "EVALUATION";
/** Why a pick's state is the one it is. */
export type StatusReason =
  "approved" | "value" | "not_reviewed" | "downgraded" | "rejected" | "no_value_now" | "evaluation";

/** state-v2 of PrediGol Intelligence's decision on a selection (fbi/intel/state_v2.py). */
export type DecisionState = "RECOMMENDED" | "CAUTION" | "WATCH" | "ABSTAIN" | "REJECTED";
/** Where the Picks board takes its numbers and states from (FBI_PICKS_SOURCE, plan PICKS F3). */
export type DecisionSource = "legacy" | "intelligence";

/**
 * What PrediGol Intelligence decided about a selection (`decision-v1`, its newest row). Present only while the board reads
 * Intelligence (`decision_source` is "intelligence"). The card's `p_model` is the calibrated probability then; `p_raw` is the
 * model's own before calibrating, to be shown as «sin calibrar».
 */
export interface PickDecision {
  state: DecisionState;
  /** The reason code state-v2 gives (approved, risk, price_stale, edge_not_validated, ...). */
  reason: string;
  known_at: Iso;
  checkpoint: string;
  /** Null while the market has no champion calibrator. */
  p_calibrated: Dec | null;
  p_raw: Dec;
  ev_calibrated: Dec | null;
  edge_calibrated: Dec | null;
  /** The price Intelligence judged at known_at. */
  odds: Dec | null;
  price_at: Iso | null;
}

/** The state a reader is shown, as every pick that has one carries it. */
export interface PickState {
  user_status: UserStatus;
  status_reason: StatusReason;
  /** RECOMMENDED by the value rule alone: «revisión de contexto aún no aplicada» is said beside it. */
  context_pending: boolean;
}

export interface TeamBadge {
  id: number;
  name: string;
  logo_url: string | null;
}

export interface CompetitionBadge {
  id: number;
  name: string;
  country: string | null;
  logo_url: string | null;
  flag_url: string | null;
}

/** UX-431: one sentence of a pick's whole justification, as the chronicle carries its own. */
export interface PickArgument {
  es: string;
  en: string;
  refs?: string[];
  /** Whether it speaks for the pick or says what can go wrong. */
  side: "for" | "against";
}

/** UX-431 (láminas P22): everything behind a pick, written before its match and never changed after kick-off. */
export interface PickArguments {
  /** The moment of the data it was written with. */
  data_at?: Iso | null;
  /** The first is the card's sentence. */
  sentences: PickArgument[];
}

/** IA-270 (C-01, C-18) and IA-541: the pick's short why, from its explanation kept before the match: one sentence, the fact of most weight in its favour; never the distance to the market. */
export interface PickWhy {
  verdict: "explicable" | "en_conflicto" | "sin_respaldo" | null;
  es?: string | null;
  en?: string | null;
  facts?: string[];
  /** Whether the plan holds a contrary fact (IA-541: told in `full`, not on the card). */
  against?: boolean;
  /** IA-296: no usable statistics behind it (the pick stays; its why says so). */
  no_statistics?: boolean;
  /** UX-431: it has a whole justification, and its match tells it. */
  has_full?: boolean;
  /** UX-431: the whole justification, only in the answer of one match; absent until Intelligence writes it. */
  full?: PickArguments | null;
}

/** IA-276 (C-21): one piece of news of the pick's match and what it says to the selection (PrediGol's own sentence, never a source's text). */
export interface PickNews {
  evidence_id: number;
  relation: "confirma" | "riesgo" | "contexto";
  level: "confirmada" | "probable" | "rumor" | "contradictoria";
  side: "home" | "away" | null;
  kind: string;
  claim: string;
  source: string | null;
}

export interface PickCard {
  pick_id: number;
  fixture_id: number;
  kickoff_at: Iso;
  competition: CompetitionBadge;
  home: TeamBadge;
  away: TeamBadge;
  market_key: string;
  selection: string;
  line: Dec;
  status: "shadow" | "qualified" | "published";
  model: string;
  /** Best price available now (latest de-vigged consensus). */
  best_odds: Dec | null;
  bookmaker: string | null;
  price_at: Iso | null;
  /** Model probability, conditional on the bet being settled. */
  p_model: Dec;
  /** De-vigged market consensus probability. */
  p_market: Dec | null;
  fair_odds: Dec | null;
  edge: Dec | null;
  /** Expected value per unit at best_odds. */
  ev: Dec | null;
  freshness: PriceFreshness;
  value_now: boolean;
  /** The gate it fails, as a code, when value_now is false. */
  value_reason: string | null;
  /** IA-270 (FBI_PICK_DISPLAY_PROB): «anomalia_datos» when the model is 20 points or more from the market: a symptom of bad data, never value. */
  plausibility?: "ok" | "anomalia_datos" | null;
  /** IA-270 (FBI_PICK_WHY): the short why, one source for Picks, Inicio and parlays; null or absent while the switch is off. */
  why?: PickWhy | null;
  /** IA-276 (FBI_PICK_WHY): the match's news and what each says to this selection, risks first; an empty list is «sin noticias». */
  news?: PickNews[] | null;
  user_status: UserStatus;
  status_reason: StatusReason;
  context_pending: boolean;
  /** Intelligence's decision on this selection; null when the board does not read it, or it has not decided it. */
  decision?: PickDecision | null;
}

/**
 * A pre-match pick whose match has kicked off: the record as it was taken before kick-off,
 * never re-priced. One per selection - the last pick made before kick-off.
 */
export interface StartedPick {
  pick_id: number;
  fixture_id: number;
  kickoff_at: Iso;
  competition: CompetitionBadge;
  home: TeamBadge;
  away: TeamBadge;
  market_key: string;
  selection: string;
  line: Dec;
  /** What it was before kick-off. */
  status: "shadow" | "qualified" | "published";
  model: string;
  /** When the pick was made, and when its price was captured. */
  created_at: Iso;
  taken_at: Iso;
  odds_taken: Dec;
  bookmaker: string | null;
  p_model: Dec;
  p_market: Dec;
  fair_odds: Dec;
  edge: Dec;
  ev: Dec;
  /** Picks made on this selection before kick-off; this is the last. */
  evaluations: number;
  phase: MatchPhase;
  status_short: string | null;
  live_minute: number | null;
  live_extra: number | null;
  live_home: number | null;
  live_away: number | null;
  /** The 90-minute score, once the match has one. */
  score_home: number | null;
  score_away: number | null;
  /** win, loss, push, void, half_win, half_loss, pending - or null before the match ends. */
  result_status: string | null;
  profit_units: Dec | null;
  settled_at: Iso | null;
  review_reason: string | null;
  /**
   * The same bookmaker's last pre-match price, and odds_taken / near_close_odds - 1: value
   * against a near-close price, not validated as the closing line.
   */
  near_close_odds: Dec | null;
  line_value: Dec | null;
  /** The state a reader is shown for it, read as it was taken (plan PICKS, L1: «solo verde» also after kick-off). */
  user_status?: UserStatus;
  status_reason?: StatusReason;
  context_pending?: boolean;
  /** UX-431 (FBI_PICK_WHY): its why as it was kept before kick-off. */
  why?: PickWhy | null;
  /** Intelligence's last decision before kick-off, while the board reads it; `p_model`, `edge` and `ev` use its calibrated p. */
  decision?: PickDecision | null;
}

export interface PicksBoard {
  source: ProductSource;
  top: PickCard[];
  picks: PickCard[];
  competitions: CompetitionBadge[];
  markets: string[];
  window_hours: number;
  reason: string | null;
  /**
   * Published picks of the window a reader is not shown now (plan UX, B3; UX-002): every one that is not RECOMMENDED -
   * without value at the best price now, or downgraded or rejected by the applied AI review -, in a list and on one match
   * alike. 0 in the owner's preview.
   */
  withheld?: number;
  /** IA-270 (C-18): picks of the window whose explanation says no football fact backs them; null while FBI_PICK_WHY is off. */
  without_why?: number | null;
  /** Pre-match picks whose match kicked off today (or every one of fixture_id), as taken. */
  started?: StartedPick[];
  /** Where the cards' numbers and states come from; "legacy" when absent. */
  decision_source?: DecisionSource;
}

export interface ParlayLeg {
  pick_id: number;
  fixture_id: number;
  kickoff_at: Iso;
  competition: CompetitionBadge;
  home: TeamBadge;
  away: TeamBadge;
  market_key: string;
  selection: string;
  line: Dec;
  odds: Dec;
  bookmaker: string | null;
  price_at: Iso;
  p_model: Dec;
  p_market: Dec;
  p_win: Dec;
  edge: Dec;
  ev: Dec;
}

export type ParlayKind = "daily" | "multiday";
export type ParlayRisk = "moderate" | "high" | "very_high";

export interface Parlay {
  kind: ParlayKind;
  status: "ok" | "no_valid_parlay";
  source: ProductSource;
  legs: ParlayLeg[];
  required_legs: number;
  max_legs: number;
  /** Selections that passed the value gate in the window. */
  eligible_legs: number;
  window_from: Iso;
  window_to: Iso;
  combined_odds: Dec | null;
  /** Product of the legs' win probabilities; null when independence does not hold. */
  probability_all_win: Dec | null;
  /** Per unit: product of (1 + leg EV) minus one. */
  expected_value: Dec | null;
  risk: ParlayRisk | null;
  independence: "distinct_fixtures_and_teams" | "not_independent" | null;
  /** The oldest price among the legs. */
  prices_as_of: Iso | null;
  /** Selections left out, by the rule they failed (codes). */
  rejections: Record<string, number>;
  generated_at: Iso;
}

/** A match that ended in the last 24 hours (plan de Inicio, 3.1). */
export interface HomeResult {
  fixture_id: number;
  kickoff_at: Iso;
  competition: CompetitionBadge;
  home: TeamBadge;
  away: TeamBadge;
  /** Over after 90 minutes, after extra time or after the shoot-out. */
  status: "FT" | "AET" | "PEN";
  goals_home: number;
  goals_away: number;
  /** The shoot-out's score, when there was one. */
  pens_home?: number | null;
  pens_away?: number | null;
  /**
   * What stood out of the match - many goals, an upset, a comeback, red cards -, one line written by PrediGol Intelligence (IA-280):
   * the row draws it when it comes and says nothing while it is absent.
   */
  highlight?: string | null;
  highlight_en?: string | null;
}

/**
 * Why a match is on «Partidos relevantes» or «Qué se juega» (plan de Inicio, 3.1b): a code and the values its sentence fills in,
 * chosen on the server. ``final``; ``tie`` (a second leg in play: the aggregate now); ``first_leg`` (a second leg still to be
 * played: how the first ended); ``stakes`` (a side fights for ``pressure``; in play with ``state``); ``comeback``.
 */
export interface HomeReason {
  code: "final" | "tie" | "first_leg" | "stakes" | "comeback";
  params: Record<string, string | number | boolean | null>;
}

/** A match in play with a reason to look at it now (one or two reasons, the strongest first). */
export interface HomeRelevant {
  match: LiveMatch;
  reasons: HomeReason[];
  /**
   * A paragraph of reading about the match, written by PrediGol Intelligence (IA-280): Inicio draws it under the reasons when it
   * comes and says nothing while it is absent.
   */
  analysis?: string | null;
  analysis_en?: string | null;
}

/** A match of the next 36 hours with something at stake: one reason. */
export interface HomeAtStake {
  fixture_id: number;
  kickoff_at: Iso;
  competition: CompetitionBadge;
  home: TeamBadge;
  away: TeamBadge;
  reason: HomeReason;
}

export interface Home {
  source: ProductSource;
  data_freshness: { live_at: Iso | null };
  /** In play with a reason, by competition priority, four at most. Absent from an API older than 3.1b. */
  relevant?: Section<HomeRelevant[]>;
  /** Not started, next 36 hours, something at stake, four at most. Absent from an API older than 3.1b. */
  at_stake?: Section<HomeAtStake[]>;
  /** What else is in play: the matches of ``relevant`` are not repeated here. */
  live: Section<LiveMatch[]>;
  /** What ended in the last 24 hours, newest first, six at most. Absent from an API older than 3.1. */
  results?: Section<HomeResult[]>;
}

export interface PicksQuery {
  competition_id?: number | undefined;
  market?: string | undefined;
  min_odds?: number | undefined;
  max_odds?: number | undefined;
  hours?: number | undefined;
  /** One match only, whenever it kicks off or kicked off. */
  fixture_id?: number | undefined;
}

// ── settlement latency (Admin -> Picks) ─────────────────────────────────────

export interface SettlementRow {
  fixture_id: number;
  home: string;
  away: string;
  competition: string;
  kickoff_at: Iso;
  status_short: string;
  /** The last state seen in play: the provider had not finished the match yet. */
  last_in_play_at: Iso | null;
  /** The first state seen ended (or the result row, for a match not followed live). */
  observed_finished_at: Iso | null;
  result_stored_at: Iso | null;
  settled_at: Iso;
  /** settled_at - observed_finished_at. */
  delay_seconds: number | null;
  path: "live_follow" | "results_repair" | "pipeline";
  picks_settled: number;
  items_settled: number;
}

export interface WaitingSettlement {
  fixture_id: number;
  home: string;
  away: string;
  kickoff_at: Iso;
  status_short: string;
  open_picks: number;
  open_items: number;
  ended_at: Iso | null;
  review_reason: string | null;
}

export interface SettlementLatency {
  days: number;
  matches: number;
  mean_seconds: number | null;
  median_seconds: number | null;
  p90_seconds: number | null;
  max_seconds: number | null;
  by_path: Record<string, number>;
  rows: SettlementRow[];
  waiting: WaitingSettlement[];
}

/** IA-278 (`parlay-why-v1`): «Por qué estas dos» for the reader; 404 while FBI_PICK_WHY is off, the owner's alone in shadow. */
export interface ParlayWhyLeg {
  pick_id: number;
  fixture_id: number;
  market_key: string;
  selection: string;
  line: string | null;
  verdict: "explicable" | "en_conflicto" | "sin_respaldo" | null;
  es: string | null;
  en: string | null;
}

export interface ParlayWhy {
  version: string;
  kind: "daily" | "multiday";
  status: "ok" | "no_valid_parlay";
  legs: ParlayWhyLeg[];
  legs_with_why: number;
  one_in: number | null;
  combination_es: string | null;
  combination_en: string | null;
}
