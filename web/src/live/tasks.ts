/**
 * The tasks of «Estado del sistema» (UX-518): which ones ask for a look and where each one belongs. The page listed the seventy-odd jobs of
 * the engine by their next run, so one that had failed was a row like any other. Pure: no network, no clock of its own (`now` comes in).
 */
import type { JobHealth } from "@/lib/api/v1/types";

export const AREAS = ["matches", "odds", "stats", "picks", "writing", "care", "other"] as const;
export type Area = (typeof AREAS)[number];

/** Where each type of task is listed. One that is in none is listed under «Otras», never left out (tasks.test.ts asks for it to be here). */
export const AREA_TASKS: Readonly<Record<Exclude<Area, "other">, readonly string[]>> = {
  matches: [
    "fixtures_sync",
    "results_sync",
    "results_repair",
    "live_match_capture",
    "live_score",
    "lineup_watch",
    "prematch_lineups",
    "post_match_detail",
    "context_refresh",
    "context_refresh_manual",
    "context_due",
    "reference_refresh",
    "catalogue_refresh",
    "seasons_refresh",
    "competition_structure",
    "referee_identity",
    "player_history",
    "teams_sync",
    "team_identity_resolve",
    "reprocess_fixture_venues",
    "image_mirror",
    "historical_backfill",
    "player_careers",
    "league_probe",
    "league_expansion",
  ],
  odds: [
    "odds_capture",
    "live_odds_capture",
    "final_prematch",
    "odds_quotes_extract",
    "odds_book_build",
    "odds_book_refresh",
    "prediction_markets",
    "exchange_prices",
    "odds_import",
    "historical_odds_import",
  ],
  stats: [
    "stats_documents",
    "stats_recalc",
    "period_stats",
    "period_backfill",
    "raw_backfill_season_stats",
    "raw_backfill_fixture_facts",
    "raw_replay",
    "raw_transfer",
    "market_league_stats",
    "availability_refresh",
    "availability_shadow",
    "quality_sweep",
    "truth_audit",
    "truth_v2_raw_integrity",
    "truth_v2_datasets",
    "truth_v2_golden",
    "truth_v2_players",
    "truth_v2_identity",
    "truth_v2_field_coverage",
    "truth_v2_teams",
    "truth_v2_fields",
    "truth_v2_api_contract",
    "truth_v2_standings",
    "truth_v2_phases",
    "truth_v2_player_stats",
    "truth_v2_fixtures",
    "truth_v2_team_stats",
    "truth_v2_leagues",
    "historical_validation",
  ],
  picks: [
    "elo_refresh",
    "feature_build",
    "pick_pipeline",
    "pick_settlement",
    "intel_decide",
    "family_forecasts",
    "family_match",
    "outcome_cal_fit",
    "model_segments",
    "evaluation_board",
    "match_knowledge",
    "context_facts",
    "pick_explanations",
    "pick_ideas",
    "match_seal",
    "match_account",
    "club_sheets",
    "learning_report",
    "parlay_explanations",
    "parlay_lab",
    "player_forecast_shadow",
    "lineup_estimate_shadow",
    "scenarios_shadow",
    "ladder_shadow",
    "decision_v2_shadow",
    "parlay_v6_shadow",
    "selection_eval_shadow",
    "selection_settle_shadow",
    "eval_cycle_shadow",
    "eval_cycle_e3",
    "lifecycle_shadow",
    "backtest",
    "experiment_run",
  ],
  writing: [
    "chronicle_v4",
    "chronicle_update",
    "chronicle_review",
    "chronicle_review_v2",
    "analysis_v1",
    "user_narrative",
    "news_stories",
    "signals_ingest",
    "eve_research",
    "last_news",
    "source_credibility_shadow",
    "council_reduced_shadow",
    "ai_day_start",
    "ai_cycle",
    "ai_package",
    "ai_day_close",
    "ai_day_follow",
    "ai_learn",
    "ai_orchestrate",
    "ai_batch_poll",
    "ai_requests",
    "ai_switches",
    "ai_pick_review",
    "ai_daily_report",
    "intel_nightly",
    "intel_weekly",
    "research_monitor",
    "research_v2",
    "research_v2_weekly",
  ],
  care: [
    "messenger_cycle",
    "notifier",
    "channel_daily",
    "owner_parlays_weekly",
    "owner_stakes_weekly",
    "exa_cut_check",
    "exa_day_report",
    "coverage_check",
    "run_watchdog",
    "stall_check",
    "synthetic_journey",
    "capacity_probe",
    "plan_probe",
    "window_probe",
    "half_probe",
    "odds_flag_probe",
  ],
};

const AREA_OF: ReadonlyMap<string, Area> = new Map(
  (Object.keys(AREA_TASKS) as Array<keyof typeof AREA_TASKS>).flatMap((area) =>
    AREA_TASKS[area].map((type) => [type, area] as const),
  ),
);

export function areaOf(type: string): Area {
  return AREA_OF.get(type) ?? "other";
}

const IN_PLAY: Readonly<Record<string, string>> = {
  live_odds: "live_odds_capture",
  live_match: "live_match_capture",
};

/**
 * A scheduled id -> the type its runs are written under, as the backend's `job_type_of`: the pair in play is `<id>_capture`, and the daily
 * reviews, the retries, the catch-ups and the nightly fills (`x_sweep`, `x_retry_0840`, `x_catch_up`, `x_0050`) are runs of `x`.
 */
export function typeOf(id: string): string {
  if (AREA_OF.has(id)) return id;
  return IN_PLAY[id] ?? id.replace(/(?:_sweep|_catch_up|_resume|_retry_\d{4}|_\d{4})$/, "");
}

/** When each type runs next: the soonest of its scheduled ids. */
export function nextRuns(
  scheduled: Readonly<Record<string, string | null>>,
): ReadonlyMap<string, string> {
  const next = new Map<string, string>();
  for (const [id, at] of Object.entries(scheduled)) {
    if (!at) continue;
    const type = typeOf(id);
    const seen = next.get(type);
    if (!seen || Date.parse(at) < Date.parse(seen)) next.set(type, at);
  }
  return next;
}

/** Past its hour by more than this, a task is late (the map of the flow uses the same, flowStages.ts). */
export const LATE_MINUTES = 15;
/** A task nobody has scheduled counts while its last run is this recent: an import of last month that failed is history. */
export const RECENT_HOURS = 72;

export type TaskState = "failed" | "overdue" | "cut" | "ok";

export interface TaskRow {
  type: string;
  area: Area;
  state: TaskState;
  lastAt: string | null;
  lastGoodAt: string | null;
  nextAt: string | null;
  failed24h: number;
  error: string | null;
}

/** How a task is: by its last run first, then by the hour it was due. One that stopped at its cap or did a part goes on the next time. */
export function taskState(
  job: Pick<JobHealth, "last_status"> | undefined,
  nextAt: string | null,
  now: number,
): TaskState {
  if (job?.last_status === "failed" || job?.last_status === "stale") return "failed";
  if (nextAt && (now - Date.parse(nextAt)) / 60_000 > LATE_MINUTES) return "overdue";
  return job?.last_status === "interrupted" ? "cut" : "ok";
}

const RANK: Readonly<Record<TaskState, number>> = { failed: 0, overdue: 1, cut: 2, ok: 3 };

/** The tasks that count today - scheduled, or run in the last days -, the ones that ask for a look first and then the latest to run. */
export function taskRows(
  jobs: readonly JobHealth[],
  scheduled: Readonly<Record<string, string | null>>,
  now: number,
): TaskRow[] {
  const next = nextRuns(scheduled);
  const byType = new Map(jobs.map((j) => [j.job_type, j]));
  const types = new Set([...next.keys(), ...byType.keys()]);
  return [...types]
    .flatMap((type): TaskRow[] => {
      const job = byType.get(type);
      const nextAt = next.get(type) ?? null;
      const last = job?.last_started_at ?? null;
      if (!nextAt && (!last || now - Date.parse(last) > RECENT_HOURS * 3_600_000)) return [];
      const state = taskState(job, nextAt, now);
      return [
        {
          type,
          area: areaOf(type),
          state,
          lastAt: last,
          lastGoodAt: job?.last_success_at ?? null,
          nextAt,
          failed24h: job?.failed_24h ?? 0,
          error: state === "ok" ? null : (job?.last_error ?? null),
        },
      ];
    })
    .sort(
      (a, b) =>
        RANK[a.state] - RANK[b.state] ||
        (b.lastAt ?? "").localeCompare(a.lastAt ?? "") ||
        a.type.localeCompare(b.type),
    );
}
