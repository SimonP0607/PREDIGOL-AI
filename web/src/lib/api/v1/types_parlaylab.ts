/**
 * The parlay laboratory (Intelligence, IA-258 and IA-260): `/api/v1/admin/intelligence/parlay-lab/*`, contract `parlay-lab-read-v1`.
 * SUPER_ADMIN only (a reader gets 403). Everything here is internal and in shadow: nothing is published, no money is involved, the
 * return is hypothetical per nominal unit. The web draws what comes and computes nothing: no sorting by performance, no joint
 * probability of its own (a combination whose `p_joint_method` is `not_computed` has none), no promotion of a pattern.
 * Fields that may be absent on a young database are optional or nullable; `no_data` says why a block is empty.
 */

export type LabInterval = [number, number];

/** Why a block is empty (`available: false` or `no_data`). */
export interface LabNoData {
  reason?: string | null;
  note?: string | null;
}

export interface LabBase {
  available: boolean;
  no_data?: LabNoData | string | null;
  reason?: string | null;
  version?: string;
}

/** IA-272: how much evidence there is, counted by independent groups and days, not by combinations. */
export type LabSampleStatus = "muestra_insuficiente" | "exploratoria" | "suficiente";

export interface LabEffectiveSample {
  settled_combinations: number;
  settled_clusters: number;
  days_with_settled: number;
  status: LabSampleStatus;
  minimums: { settled: number; clusters_observation: number; clusters: number; days: number };
  capped?: boolean;
}

export interface LabSummary extends LabBase {
  note?: string | null;
  sample_minimum?: number;
  /** The sample as the server judges it (IA-272); absent before that release: the count of combinations is then the fallback. */
  effective_sample?: LabEffectiveSample;
  state?: { eval_version?: string; mode: string; switch: string; version: string };
  totals?: {
    combos: number;
    eligible: number;
    exploratory: number;
    first_at: string | null;
    last_at: string | null;
    overdue_to_settle: number;
    pending: number;
    settled: number;
    waves: number;
    without_joint_probability: number;
  };
}

export interface LabWave {
  id: number;
  day: string;
  slot: number;
  generated_at: string;
  attempts: number;
  fixtures: number;
  pool_size: number;
  pool_used: number;
  n_combos: number;
  n_eligible: number;
  seconds: number;
  stopped_by: string;
  code_version?: string;
  budgets: { max_combos: number; max_pool: number; max_seconds: number };
  by_stratum: Record<string, number | { combos?: number; eligible?: number }>;
}

export interface LabGeneration extends LabBase {
  day: string | null;
  waves: LabWave[];
}

/** The dimensions a group of the evaluation is cut by. */
export interface LabGroupKey {
  all?: boolean;
  n_legs?: number;
  structure?: string;
  scope?: string;
  band?: string;
  eligible?: boolean;
}

export interface LabGroup {
  key: LabGroupKey;
  generated: number;
  settled: number;
  pending: number;
  won: number;
  lost: number;
  void: number;
  hit_rate: number | null;
  hit_rate_ci95: LabInterval | null;
  mean_combined_odds: number | null;
  n_with_p_joint: number;
  p_joint_mean: number | null;
  optimism_pp: number | null;
  brier: number | null;
  roi_per_unit: number | null;
  roi_ci95: LabInterval | null;
  sample: string;
}

export interface LabResults extends LabBase {
  cap_reached?: boolean;
  rows_read?: number;
  evaluation?: {
    version: string;
    caution: string;
    comparisons: number;
    min_settled: number;
    overall: LabGroup;
    groups: LabGroup[];
  };
}

export interface LabComboRow {
  id: number;
  wave_id: number;
  combo_key: string;
  band: string;
  n_legs: number;
  scope: string;
  structure: string;
  stratum: string;
  eligible: boolean;
  exploratory_reasons: string[];
  combined_odds: number;
  ev: number | null;
  p_joint: number | null;
  p_joint_method: string;
  known_at: string;
  first_kickoff: string;
  last_kickoff: string;
  result: string | null;
  profit_units: number | null;
}

export interface LabCombos extends LabBase {
  items: LabComboRow[];
  next_cursor: number | null;
}

export interface LabLeg {
  leg_no: number;
  fixture_id: number;
  pick_id: number | null;
  home: string;
  away: string;
  kickoff_at: string;
  market_key: string;
  selection: string;
  line: number | null;
  odds: number;
  bookmaker: string | null;
  n_bookmakers: number | null;
  model: string | null;
  p_model: number | null;
  p_low: number | null;
  p_high: number | null;
  p_market: number | null;
  known_at: string;
  price_at: string | null;
  result?: string | null;
}

export interface LabComboDetail extends LabBase {
  combo?: LabComboRow & {
    dependence: { kind: string; pair: number[] }[];
    p_joint_low: number | null;
    rule_version: string;
  };
  legs?: LabLeg[];
  reading?: string;
  registered_before_kickoff?: boolean;
  settlement?: {
    known_at: string;
    leg_results: { leg: number; result: string }[];
    n_lost: number;
    n_void: number;
    n_won: number;
    profit_units: number | null;
    result: string;
    settle_version: string;
  } | null;
}

export interface LabBin {
  from: number;
  to: number;
  n: number;
  p_joint_mean: number | null;
  hit_rate: number | null;
  hit_rate_ci95: LabInterval | null;
  sample: string;
}

export interface LabCalibration extends LabBase {
  n?: number;
  bins?: LabBin[];
  brier?: number | null;
  optimism_pp?: number | null;
  without_joint_probability?: number;
  criterion?: { max_optimism_pp: number; meets: boolean | null; reason?: string | null };
  risk?: { note: string; roi_per_unit: number | null; roi_ci95: LabInterval | null };
}

export interface LabHealth extends LabBase {
  state?: { mode: string; switch: string };
  backlog?: { unsettled_overdue: number };
  budgets?: { max_combos: number; max_pool: number; max_seconds: number };
  storage?: {
    combos_bytes: number;
    legs_bytes: number;
    settlements_bytes: number;
    waves_bytes: number;
    total_bytes: number;
  };
  waves?: {
    avg_seconds: number;
    last_wave_at: string | null;
    max_seconds: number;
    stopped_by_time: number;
    waves_7d: number;
  };
}

/** The «muestra efectiva»: the unit of evidence is the cluster of combinations that share selections, not the combination. */
export interface LabSample {
  combinations: number;
  settled_combinations: number;
  distinct_selections: number;
  distinct_matches: number;
  clusters: number;
  settled_clusters: number;
  days_with_settled: number;
  note?: string;
}

export interface LabThresholds {
  alpha: number;
  adjustment?: string;
  bootstrap?: number;
  clusters_observation: number;
  clusters_test?: number;
  days: number;
}

export interface LabHypothesisResult {
  key: string;
  title: string;
  statement: string;
  metric: string;
  direction: string;
  rung: string;
  registered_at: string;
  version?: string;
  n_group: number;
  n_baseline: number;
  clusters_group: number;
  clusters_baseline: number;
  days: number;
  mean_group: number | null;
  mean_baseline: number | null;
  difference: number | null;
  ci95: LabInterval | null;
  p_value: number | null;
  q_value: number | null;
  direction_observed: string | null;
  matches_expected_direction: boolean | null;
  reason?: string | null;
}

export interface LabPatterns extends LabBase {
  by_rung?: Record<string, number>;
  caution?: string;
  hypotheses?: LabHypothesisResult[];
  latest_report?: { built_at: string; day: string; version: string } | null;
  sample?: LabSample;
  thresholds?: LabThresholds;
}

export interface LabExperiment {
  key: string;
  title: string;
  statement: string;
  metric: string;
  direction: string;
  rung: string;
  registered_at: string;
  definition_sha: string;
  n_group: number;
  n_baseline: number;
}

export interface LabExperiments extends LabBase {
  caution?: string;
  items?: LabExperiment[];
}

export interface LabLearning extends LabBase {
  by_rung?: Record<string, number>;
  caution?: string;
  ladder?: string[];
  latest_report?: { built_at: string; day: string; version: string } | null;
  sample?: LabSample;
  thresholds?: LabThresholds;
  history?: {
    day: string;
    built_at: string;
    by_rung: Record<string, number>;
    sample: LabSample;
    totals: {
      combinations: number;
      eligible: number;
      settled: number;
      pending: number;
      won: number;
      lost: number;
      void: number;
    };
  }[];
  pipeline?: { stage?: string; title?: string; state?: string }[];
}

export interface LabFilters {
  eligible?: boolean | undefined;
  n_legs?: number | undefined;
  scope?: string | undefined;
  structure?: string | undefined;
  band?: string | undefined;
}
