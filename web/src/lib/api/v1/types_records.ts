/**
 * Types for the product's records: the day's picks and parlays as persisted (GET /daily),
 * a user's own picks and parlays (/me/picks, /me/parlays) and their history (/me/history).
 * Mirrors fbi.api.contracts.records.
 */
import type { Dec, Iso, MatchPhase } from "./types";
import type { ExchangeKey } from "./types_exchanges";
import type {
  CompetitionBadge,
  PickWhy,
  StatusReason,
  TeamBadge,
  UserStatus,
} from "./types_product";
import type { ReadingFact } from "./types_reading";

export type ResultStatus = "PENDING" | "WIN" | "LOSS" | "PUSH" | "VOID" | "HALF_WIN" | "HALF_LOSS";
export type ParlayStatus =
  "BUILDING" | "READY" | "ACTIVE" | "WON" | "LOST" | "VOID" | "PARTIAL_VOID";
export type SetSource = "qualified" | "evaluation";
export type Stage = "T-24h" | "T-12h" | "T-6h" | "T-3h";
/** A parlay as its legs stand: a lost leg makes it lost at once, but it stays on the board until the rest play. */
export type ParlayProgress = "OPEN" | "PARTIAL_WON" | "PARTIAL_LOST" | "WON" | "LOST" | "VOID";

/**
 * Why a record was settled again: `result_corrected` the data provider corrected the match's result
 * after full time; `status_changed` the match's status moved; `audit` a review found the stored
 * result was not the one the match's result gives and no correction of the match was recorded.
 */
export type CorrectionCause = "result_corrected" | "status_changed" | "audit";

/**
 * A settled record whose result changed afterwards (plan F0, defect 5): the record shows the
 * current result, this is one it had. A leg's correction carries its leg number; the record's own
 * does not. The cause is a code the screen translates - the backend's own reason (internal
 * revisions, who ran a manual pass) is the owner's and never comes here.
 */
export interface ResultCorrection {
  /** When it was settled again. */
  at: Iso;
  leg_no?: number | null;
  from_status: ResultStatus | ParlayStatus;
  to_status: ResultStatus | ParlayStatus;
  from_profit?: Dec | null;
  to_profit?: Dec | null;
  cause: CorrectionCause;
}

/** The AI decision layer's review of a selection, frozen when it entered the set or the parlay. */
export interface ItemAi {
  /** Null when no review existed when the selection was frozen. */
  decision: "APPROVE" | "DOWNGRADE" | "REJECT" | "ABSTAIN" | null;
  mode: "off" | "shadow" | "enforce";
  enforced: boolean;
  review_id?: number | null;
  confidence?: Dec | null;
  reason?: string | null;
  /** A language model took part; otherwise the rules reviewer alone. */
  by_llm?: boolean;
  positives?: string[];
  risks?: string[];
}

/** The AI's newest combined review before kick-off (the decision only in the owner's preview). */
export interface AiLatest {
  reviewed_at: Iso;
  decision: "APPROVE" | "DOWNGRADE" | "REJECT" | "ABSTAIN" | null;
  confidence?: Dec | null;
  reason?: string | null;
  by_llm?: boolean;
}

export interface MatchRef {
  fixture_id: number;
  kickoff_at: Iso;
  status_group: string;
  competition: CompetitionBadge;
  home: TeamBadge;
  away: TeamBadge;
  /** Regulation score, once the match has one. */
  score_home: number | null;
  score_away: number | null;
  /** The provider's code (NS, 1H, HT, FT, PST...). */
  status_short?: string | null;
  /** What the card shows (fbi.core.match_state). */
  phase?: MatchPhase;
  /** While in play: the minute and the score now (extra time included), and when that was seen. */
  live_minute?: number | null;
  live_extra?: number | null;
  live_home?: number | null;
  live_away?: number | null;
  live_at?: Iso | null;
}

/**
 * The price of a selection now, beside the one it was taken at (plan CUOTAS, phase 6): the best price of the newest consensus
 * capture with its own hour and freshness. A move of the price, never a verdict; no bookmaker (a reference, not an offer).
 */
export interface PriceNow {
  odds: Dec;
  as_of: Iso;
  freshness: "fresh" | "aging" | "stale";
  /** odds now / the price taken − 1: −0.0652 fell 6.52 %. Null without a price taken. */
  change: Dec | null;
}

export interface DailyItem {
  rank: number;
  pick_id: number;
  match: MatchRef;
  market_key: string;
  selection: string;
  line: Dec;
  stage: Stage;
  selected_at: Iso;
  /** The price frozen when the pick entered the set. */
  odds: Dec;
  bookmaker: string | null;
  price_at: Iso;
  p_model: Dec;
  p_low: Dec;
  p_market: Dec;
  ev: Dec;
  model: string | null;
  status: ResultStatus;
  profit_units: Dec | null;
  settled_at: Iso | null;
  ai?: ItemAi | null;
  ai_latest?: AiLatest | null;
  /**
   * IA-295: the pick's short why, the same sentence as its card in Picks (`PickCard.why`), with FBI_PICK_WHY: null while
   * off; the owner's preview only in shadow; readers with on. Absent from an older API.
   */
  why?: PickWhy | null;
  /** Settled again after the provider corrected the match; oldest first. Empty: never. */
  corrections?: ResultCorrection[];
  /**
   * What a reader is shown (plan UX, B3), as the pick stood when it entered the set: its price then passed the value rule,
   * and the AI review frozen with it counts only if it was applied then. EVALUATION for the evaluation set.
   */
  user_status: UserStatus;
  status_reason: StatusReason;
  context_pending: boolean;
  /** The price now against `odds`, only while the match is still to be played; null otherwise (older answers omit it). */
  price_now?: PriceNow | null;
}

export interface DailySet {
  id: number;
  day: string;
  timezone: string;
  source: SetSource;
  rule_version: string;
  status: "BUILDING" | "COMPLETE" | "SETTLED";
  items: DailyItem[];
}

export interface ParlayRecordLeg {
  leg_no: number;
  /** The pick it also is; null: a selection its reading holds that was no pick, for its price alone (IA-726). */
  pick_id: number | null;
  match: MatchRef;
  market_key: string;
  selection: string;
  line: Dec;
  odds: Dec;
  bookmaker: string | null;
  p_model: Dec;
  /** Null in a parlay of the readings (IA-726): its figure is the page's, and it has no pessimistic end. */
  p_low: Dec | null;
  p_market: Dec;
  ev: Dec;
  status: ResultStatus;
  ai?: ItemAi | null;
  ai_latest?: AiLatest | null;
  /**
   * IA-726, while its match is still to be played: whether the reading holds today what this selection says (`waits`: it hangs on a player in
   * doubt; `gone`: it no longer does). The parlay stays as it was given.
   */
  reading_now?: "holds" | "waits" | "gone";
  /**
   * One line of why this leg: a fact of the match's reading that stands behind the side the leg backs, as the reading words
   * it. Null when the match has none (nothing is made up). Absent from an API older than 2.4b.
   */
  why?: ReadingFact | null;
  /** IA-295: the leg's short why, the same sentence as its pick's card and as its leg in «Por qué estas dos». */
  why_short?: PickWhy | null;
}

export type RecordKind = "daily" | "multiday";

/** IA-726: what a parlay of the readings was made for: to pay about 2, 5, 20 or 200, or two things of one match. */
export type ParlaySize = "dos" | "cinco" | "dos_cosas" | "veinte" | "doscientos";

/** What only a parlay born from the readings of its matches says of itself (IA-726). */
export interface ParlayReading {
  size: ParlaySize;
  /** The house it is made in: a parlay is made in one. */
  bookmaker: string;
  /** All its selections come in about once in this many times, by the figures of the page. */
  one_in: number;
  /** The same by the houses together, without their margin. */
  p_market: Dec;
  /** The selection most likely to fail, by its `leg_no`; null in two things of one match. */
  hardest_leg: number | null;
  /** Of those lost, the share lost by one selection alone; null in two things of one match. */
  falls_by_one: Dec | null;
  /** Two things of one match: what multiplying their chances would say. They share its goals, and it is not how likely they are. */
  multiplied: Dec | null;
  /** The unit it would carry: in the owner's view alone. */
  units?: Dec;
  /** What the same parlay paid in the other houses that priced all of it, the one that paid most first. */
  elsewhere: { bookmaker: string; odds: Dec }[];
}

export interface ParlayRecord {
  id: number;
  kind: RecordKind;
  day: string;
  source: SetSource;
  rule_version: string;
  status: ParlayStatus;
  min_legs: number;
  max_legs: number;
  window_from: Iso;
  window_to: Iso;
  combined_odds: Dec | null;
  /** Probability every leg wins, at each leg's pessimistic probability. */
  p_all_low: Dec | null;
  /** Of a 1% stake, at the pessimistic probabilities. */
  expected_log_growth: Dec | null;
  ready_at: Iso | null;
  settled_at: Iso | null;
  profit_units: Dec | null;
  legs: ParlayRecordLeg[];
  progress?: ParlayProgress;
  legs_pending?: number;
  /** The parlay's own and its legs' (with `leg_no`); oldest first. Empty: never corrected. */
  corrections?: ResultCorrection[];
  /** Only in a parlay born from the readings of its matches (IA-726). */
  reading?: ParlayReading;
}

export interface DailyBoard {
  day: string;
  timezone: string;
  source: SetSource;
  /** The owner's preview of the evaluation records: nothing here is a recommendation. */
  evaluation_mode: boolean;
  set: DailySet | null;
  daily_parlay: ParlayRecord | null;
  multiday_parlay: ParlayRecord | null;
  /** IA-726: every parlay of the readings given for the day, by size; the two above are two of them. Absent: they are not shown here. */
  parlays?: ParlayRecord[];
  /** no_qualified_picks | no_shadow_picks, when the set has no item. */
  reason: string | null;
  /** The day before still has a pick to finish or settle: only then does Inicio ask for that day (plan Inicio, P4). */
  previous_day_open?: boolean;
}

export type MarketKey = "1X2" | "OU" | "BTTS" | "AH" | "DC";

/**
 * What a reader may follow as a market (plan UX, AP-B05): the five classic markets and the two families, any corners line
 * and any cards line. A pick is only ever of the five (`MarketKey`).
 */
export type FollowedMarketKey = MarketKey | "CORNERS" | "CARDS";

/**
 * A market of the catalogue of prices by its stable key (`code.period.subject`, «corners_over_under.FT.match»): a leg of
 * Mi parlay can name one while FBI_PARLAY_MARKETS_V2 is on and the server marks the selection parlayable (plan EA, EA-501).
 */
export type CatalogueMarketKey = `${string}.${"FT" | "1H" | "2H"}.${"match" | "home" | "away"}`;
export type LegMarketKey = MarketKey | CatalogueMarketKey;

export interface SavePickIn {
  fixture_id: number;
  market_key: MarketKey;
  selection: string;
  line?: string | number;
  /** Set when the selection is one of PrediGol's picks. */
  pick_id?: number | null;
  /** The price the user got at their own bookmaker. */
  user_odds?: string | number | null;
}

export interface PickSnapshot {
  saved_at: string;
  price: {
    odds: string;
    bookmaker: string | null;
    as_of: string;
    p_fair: string;
    n_bookmakers: number;
  } | null;
  pick: {
    id: number;
    status: string;
    model: string;
    p_model: string;
    p_low: string | null;
    ev: string;
  } | null;
}

export interface UserPick {
  id: number;
  match: MatchRef;
  market_key: string;
  selection: string;
  line: Dec;
  origin: "predigol_pick" | "market";
  pick_id: number | null;
  odds: Dec | null;
  bookmaker: string | null;
  price_at: Iso | null;
  user_odds: Dec | null;
  saved_at: Iso;
  status: ResultStatus;
  profit_units: Dec | null;
  settled_at: Iso | null;
  snapshot: PickSnapshot;
  /** Settled again after the provider corrected the match; oldest first. Empty: never. */
  corrections?: ResultCorrection[];
  /**
   * Once the match started: the de-vigged (Shin) consensus probability of the selection at the last capture before
   * kick-off - the closing reference (plan UX, B5; clv-v1). Null before kick-off or without one; older answers omit it.
   */
  p_close?: Dec | null;
  /** clv-v1: the price the reader counts (theirs when they gave it) at p_close, odds × p_close − 1, a share. */
  line_value?: Dec | null;
  /** The price now against the one the reader counts, only while the match is still to be played; null otherwise. */
  price_now?: PriceNow | null;
}

export interface LegIn {
  fixture_id: number;
  market_key: LegMarketKey;
  selection: string;
  line?: string | number;
  odds?: string | number | null;
  /** When `odds` were captured (the time of the price the user was shown); never later than now. */
  odds_captured_at?: string | null;
}

export interface ParlayIn {
  name?: string | null;
  legs: LegIn[];
}

export interface ValidationIssue {
  code: string;
  leg?: number;
  with?: number;
  min?: number;
  max?: number;
  got?: number;
  /** same_competition_day: the legs involved, the measured dependence and whether it is significant. */
  legs?: number[];
  rho?: number | null;
  significant?: boolean;
  /** very_unlikely: the market's probability that every leg wins. */
  probability?: string;
  /** repeated_selection: in how many others of the reader's open parlays it already is (IA-729). */
  parlays?: number;
}

export interface ParlayValidation {
  ok: boolean;
  errors: ValidationIssue[];
  warnings: ValidationIssue[];
  legs: Array<{
    leg: number;
    fixture_id: number;
    market_key: string;
    selection: string;
    line: string;
    odds?: string | null;
    odds_source?: "shown" | "current" | null;
    odds_captured_at?: string | null;
    kickoff_at?: string;
    price?: { odds: string; bookmaker: string | null; as_of: string } | null;
    p_fair?: string | null;
    p_model?: string | null;
    /** The probability used for the estimate: the model's, else the market's. */
    p_used?: string | null;
    fair_odds?: string | null;
  }>;
  combined_odds: Dec | null;
  /** Every leg wins, by the de-vigged market. */
  fair_probability?: Dec | null;
  /** The same by PrediGol's model where it priced every leg: evaluation, not a recommendation. */
  model_probability?: Dec | null;
  /** Combined odds x fair probability - 1. */
  expected_value?: Dec | null;
  risk?: "moderate" | "high" | "very_high" | null;
  n_legs?: number;
  correlation?: { clusters?: number[][]; independent?: boolean };
  /** Every leg wins by PrediGol's model (the market's where the model did not price a leg), adjusted for the
   * measured dependence of legs of the same competition and day - never a blind product of dependent legs. */
  estimated_probability?: Dec | null;
  /** low / medium / high and why (shared_team, measured_dependence, same_competition_day). */
  dependency?: { level?: "low" | "medium" | "high"; reasons?: string[] };
  /** What every house pays for each leg, in the order sent; null where it has none (UX-568). Absent from an older API. */
  houses?: ParlayHouse[];
  /** The same at the markets where people trade with each other: there each selection is bought by itself. */
  exchanges?: ParlayExchange[];
  /** IA-726: the legs of one match, two or more, as one bet; the totals above count them so. Absent from an older API. */
  together?: ParlayTogether[];
}

export interface ParlayHouse {
  /** PrediGol's id of the house (`BookmakerBadge.id`). */
  bookmaker_id: number;
  name: string;
  odds: Array<Dec | null>;
  /** IA-726: about what it pays for the whole, only when it has every leg and two or more are of one match: then its odds are not multiplied. */
  total?: Dec;
}

/** Several selections of one match, as the one bet they are (IA-726). */
export interface ParlayTogether {
  /** Their places in the parlay (1: the first). */
  legs: number[];
  /** What a house pays for all of them; null when one has no price. */
  odds: Dec | null;
  /** The house that sells them as one bet at those odds; null: an estimate, «cerca de», and the good one is the one the house shows. */
  sold_by: string | null;
  /** What multiplying their odds gives. */
  multiplied_odds: Dec | null;
  /** How likely it is that all of them come in, counted on the goals of the match. */
  p: Dec | null;
  /** What multiplying their chances would say. */
  multiplied_p: Dec;
  /** False: how two of them go together was never measured, and they are counted as if they did not touch. */
  measured: boolean;
}

export interface ParlayExchange {
  key: ExchangeKey;
  name: string;
  odds: Array<Dec | null>;
}

export interface UserParlayLeg {
  leg_no: number;
  match: MatchRef;
  market_key: string;
  selection: string;
  line: Dec;
  odds: Dec | null;
  status: ResultStatus;
  /** shown: the odds the user was shown; current: the newest price at saving; null: saved before this was kept. */
  odds_source?: "shown" | "current" | null;
  /** When those odds were captured; null: not kept (never an invented time). */
  odds_captured_at?: Iso | null;
}

export interface UserParlay {
  id: number;
  name: string | null;
  created_at: Iso;
  combined_odds: Dec | null;
  status: ParlayStatus;
  profit_units: Dec | null;
  settled_at: Iso | null;
  warnings: ValidationIssue[];
  legs: UserParlayLeg[];
  /** The parlay's own and its legs' (with `leg_no`); oldest first. Empty: never corrected. */
  corrections?: ResultCorrection[];
  /** IA-726: the legs of one match as the one bet they were when it was saved. Absent from an older API. */
  together?: ParlayTogether[];
}

export type HistoryPeriod = "today" | "7d" | "30d" | "all";
export type HistoryGroupKey = "predigol_picks" | "my_picks" | "predigol_parlays" | "my_parlays";

/**
 * A group counted with the sample rule of Mis picks (plan UX, B5, section 30): below min_sample settled records only the
 * counts - hit rate, units and ROI are null - and below `conclusive` the sample does not allow a conclusion yet.
 */
export interface HistoryGroup {
  total: number;
  pending: number;
  won: number;
  lost: number;
  push: number;
  void: number;
  hit_rate: number | null;
  /** Settled records with a stake: the n of the sample. */
  staked_units: Dec;
  profit_units: Dec | null;
  roi: number | null;
  /** ± one standard error of the ROI, a share; null below min_sample. Older answers omit it. */
  margin?: number | null;
  conclusive?: boolean;
}

export interface History {
  period: HistoryPeriod;
  timezone: string;
  since: Iso;
  until: Iso;
  evaluation_mode: boolean;
  groups: Record<HistoryGroupKey, HistoryGroup>;
  /** Settled records from which hit rate, units, ROI and margin are shown (25). */
  min_sample?: number;
  /** Settled records from which the sample allows a conclusion (100). */
  conclusive?: number;
}
