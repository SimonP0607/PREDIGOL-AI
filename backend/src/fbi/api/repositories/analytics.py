"""Models, backtests, picks and their results."""

from __future__ import annotations

from fbi.api.repositories import Conn, Row, fetch_all, fetch_one


def model_versions(conn: Conn) -> list[Row]:
    """The newest version of every registered model."""
    return fetch_all(conn, """
        SELECT DISTINCT ON (m.id) m.id AS model_id, m.name, m.family, m.description, v.id AS version_id, v.version,
               v.status, v.hyperparameters, v.train_from, v.train_to, v.n_train, v.code_version, v.created_at
        FROM models.model_versions v JOIN models.model_registry m ON m.id = v.model_id
        ORDER BY m.id, v.created_at DESC, v.id DESC
    """)


def latest_backtests(conn: Conn) -> dict[int, Row]:
    rows = fetch_all(conn, """
        SELECT DISTINCT ON (model_version_id) model_version_id, id AS run_id, name, protocol, session_id, test_from,
               test_to, n_samples, brier_score AS brier, logloss, ece, accuracy_pct, odds_source, n_bets,
               total_stake_units, total_profit_units, roi_pct, yield_pct, roi_ci_low, roi_ci_high,
               max_drawdown_units, near_close_lv_mean, code_version, finished_at, details
        FROM analytics.backtest_runs WHERE status = 'completed'
        ORDER BY model_version_id, finished_at DESC NULLS LAST, id DESC
    """)
    return {int(r["model_version_id"]): r for r in rows}


def comparisons(conn: Conn, run_ids: list[int]) -> list[Row]:
    if not run_ids:
        return []
    return fetch_all(conn, """
        SELECT backtest_run_id, baseline_key, market_key, line, n_common, model_logloss, baseline_logloss,
               logloss_diff, logloss_diff_ci_low, logloss_diff_ci_high, model_brier, baseline_brier, brier_diff,
               brier_diff_ci_low, brier_diff_ci_high, verdict
        FROM analytics.backtest_comparisons WHERE backtest_run_id = ANY(%s)
        ORDER BY backtest_run_id, market_key, baseline_logloss
    """, (run_ids,))


def latest_session(conn: Conn) -> Row | None:
    return fetch_one(conn, """
        SELECT id, session_uuid::text AS session_uuid, name, protocol, competition_ids, validation_season,
               test_season, test_from, test_to, n_targets, primary_baseline, dataset_hash, code_version, finished_at,
               selection, config
        FROM analytics.backtest_sessions WHERE status = 'completed'
        ORDER BY finished_at DESC NULLS LAST, id DESC LIMIT 1
    """)


def competition_names(conn: Conn, ids: list[int]) -> dict[int, str]:
    if not ids:
        return {}
    rows = fetch_all(conn, "SELECT id, name FROM core.competitions WHERE id = ANY(%s)", (ids,))
    return {int(r["id"]): str(r["name"]) for r in rows}


def baseline_evaluations(conn: Conn, session_id: int) -> list[Row]:
    return fetch_all(conn, """
        SELECT baseline_key, source, bookmaker_code, price_kind, devig_method, market_key, line, n_samples,
               brier_score AS brier, logloss, ece, mean_overround
        FROM analytics.baseline_evaluations WHERE session_id = %s ORDER BY market_key, logloss
    """, (session_id,))


def market_baseline(conn: Conn) -> Row:
    """What the live de-vigged consensus holds: its fixtures, the methods in use and the last time.

    AP-A02 (plan de correcciones UX): the table has millions of rows, and ``count(DISTINCT fixture_id)`` with ``array_agg(DISTINCT
    devig_method)`` over all of them ran past the 10 s statement timeout in production, so ``GET /admin/models`` answered 500. The
    fixtures and the last time are read with the index ``(fixture_id, as_of DESC)``, one lookup per fixture (~1 s). The methods
    are NOT read with an ``EXISTS`` per method (BE-093: ``devig_method`` is the last column of the primary key, so a method no row
    holds - ``logarithmic`` is not computed yet - walked the whole table, 15 s in production): they are the methods of the
    consensus of the fixtures of the last 30 days and the next 7, the ones in use now, a hundred rows of each.
    """
    r = fetch_one(conn, """
        SELECT count(m.as_of) AS fixtures_with_consensus, max(m.as_of) AS last_as_of
        FROM core.fixtures f
        LEFT JOIN LATERAL (SELECT c.as_of FROM market.market_consensus c WHERE c.fixture_id = f.id
                           ORDER BY c.as_of DESC LIMIT 1) m ON true
    """)
    assert r is not None
    methods = fetch_all(conn, """
        SELECT DISTINCT c.devig_method AS method
        FROM (SELECT id FROM core.fixtures
               WHERE kickoff_at >= now() - interval '30 days' AND kickoff_at < now() + interval '7 days') f
        CROSS JOIN LATERAL (SELECT devig_method FROM market.market_consensus WHERE fixture_id = f.id LIMIT 100) c
        ORDER BY 1
    """)
    return {**r, "methods": [str(m["method"]) for m in methods]}


def candidate_totals(conn: Conn) -> list[Row]:
    """Every candidate ever evaluated, by decision and reason, in ONE read of the table: the page's totals read it four times
    (AP-A06). The reason goes without the figure the rule observed («ev below minimum (observed 0.012)»)."""
    return fetch_all(conn, r"""
        SELECT decision, split_part(rejection_reason, ' (observed ', 1) AS reason, count(*) AS n
        FROM picks.pick_candidates GROUP BY 1, 2
    """)


def pick_totals(conn: Conn) -> list[Row]:
    return fetch_all(conn, "SELECT mode, status, count(*) AS n FROM picks.picks GROUP BY 1, 2")


QUALIFIED_ONLY = """
        WHERE p.status IN ('qualified', 'published')
           OR EXISTS (SELECT 1 FROM picks.pick_events e WHERE e.pick_id = p.id
                      AND e.to_status IN ('qualified', 'published'))
"""


def picks(conn: Conn, *, limit: int, offset: int, qualified_only: bool = False) -> list[Row]:
    where = QUALIFIED_ONLY if qualified_only else ""
    return fetch_all(conn, """
        SELECT p.id, p.fixture_id, th.name || ' v ' || ta.name AS fixture, c.name AS competition, f.kickoff_at,
               p.market_key, p.selection, p.line, p.status, p.mode, m.name AS model, v.version AS model_version,
               p.prediction_id, p.data_cutoff_ts, p.feature_set_hash, p.calibrator_id IS NOT NULL AS calibrated,
               b.name AS bookmaker, p.market_odds, p.odds_captured_at, p.odds_payload_hash,
               p.p_calibrated AS p_model, p.p_calibrated_lo AS p_lo, p.p_calibrated_hi AS p_hi, p.p_market_fair,
               p.consensus_method, p.consensus_as_of, p.fair_odds, p.edge AS probability_edge, p.price_edge, p.ev,
               p.ev_adjusted AS ev_at_lower_bound, p.kelly_fraction, p.stake_units, p.stake_policy,
               p.decision_rule_version, p.code_version, p.qualification,
               COALESCE(pr.result_status, 'pending') AS result_status, pr.profit_units, pr.settled_at,
               pr.settlement_basis, pr.review_reason, p.created_at
        FROM picks.picks p
        JOIN core.fixtures f ON f.id = p.fixture_id
        JOIN core.teams th ON th.id = f.home_team_id JOIN core.teams ta ON ta.id = f.away_team_id
        JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
        JOIN core.competitions c ON c.id = cs.competition_id
        JOIN models.model_versions v ON v.id = p.model_version_id JOIN models.model_registry m ON m.id = v.model_id
        JOIN market.bookmakers b ON b.id = p.bookmaker_id
        LEFT JOIN picks.pick_results pr ON pr.pick_id = p.id
        """ + where + """
        ORDER BY p.created_at DESC, p.id DESC LIMIT %s OFFSET %s
    """, (limit, offset))


def pick_events(conn: Conn, pick_ids: list[int]) -> list[Row]:
    if not pick_ids:
        return []
    return fetch_all(conn, "SELECT pick_id, from_status, to_status, at, reason, event_kind FROM picks.pick_events "
                           "WHERE pick_id = ANY(%s) ORDER BY pick_id, at, id", (pick_ids,))


CANDIDATE_DECISIONS = ("selected", "rejected")
"""The decisions ``picks.pick_candidates`` admits (its CHECK, migration 0007)."""


def recent_candidates(conn: Conn, *, limit: int) -> list[Row]:
    """The newest candidates. The index is ``(decision, evaluated_at DESC)``, so the newest of each decision are read and then the
    newest of those: ordering the whole table for fifty rows took the page past the API's ten seconds (AP-A06)."""
    return fetch_all(conn, """
        WITH newest AS (
            SELECT x.id FROM unnest(%(decisions)s::text[]) AS d (decision)
            CROSS JOIN LATERAL (SELECT c.id, c.evaluated_at FROM picks.pick_candidates c WHERE c.decision = d.decision
                                ORDER BY c.evaluated_at DESC, c.id DESC LIMIT %(limit)s) x
            ORDER BY x.evaluated_at DESC, x.id DESC LIMIT %(limit)s
        )
        SELECT pc.id, pc.fixture_id, th.name || ' v ' || ta.name AS fixture, pc.market_key, pc.selection, pc.line,
               m.name AS model, b.name AS bookmaker, pc.market_odds, pc.p_calibrated AS p_model, pc.p_market_fair,
               pc.edge AS probability_edge, pc.ev, pc.decision, pc.rejection_reason, pc.decision_rule_version,
               pc.odds_captured_at, pc.evaluated_at
        FROM newest
        JOIN picks.pick_candidates pc ON pc.id = newest.id
        JOIN core.fixtures f ON f.id = pc.fixture_id
        JOIN core.teams th ON th.id = f.home_team_id JOIN core.teams ta ON ta.id = f.away_team_id
        JOIN models.predictions pd ON pd.id = pc.prediction_id
        JOIN models.model_versions v ON v.id = pd.model_version_id JOIN models.model_registry m ON m.id = v.model_id
        LEFT JOIN market.bookmakers b ON b.id = pc.bookmaker_id
        ORDER BY pc.evaluated_at DESC, pc.id DESC
    """, {"decisions": list(CANDIDATE_DECISIONS), "limit": limit})


def settled_summary(conn: Conn) -> Row:
    """Economic totals over BETS, not rows: the same model's pick on the same selection at the same
    captured price under the same rule is one bet, however many versions of the model made it (the
    engine made three such rows on 25 Sep 2026 before it evaluated one version per model)."""
    r = fetch_one(conn, """
        WITH bets AS (
            SELECT DISTINCT ON (v.model_id, p.fixture_id, p.market_key, p.selection, p.line, p.odds_captured_at,
                                p.decision_rule_version)
                   p.fixture_id, p.stake_units, pr.result_status, pr.profit_units
            FROM picks.picks p
            JOIN models.model_versions v ON v.id = p.model_version_id
            LEFT JOIN picks.pick_results pr ON pr.pick_id = p.id
            ORDER BY v.model_id, p.fixture_id, p.market_key, p.selection, p.line, p.odds_captured_at,
                     p.decision_rule_version, p.id
        ), per_fixture AS (
            SELECT fixture_id, sum(profit_units) AS profit FROM bets
             WHERE result_status IS NOT NULL AND result_status NOT IN ('pending') GROUP BY 1
        )
        SELECT count(*) FILTER (WHERE result_status NOT IN ('pending')) AS settled,
               count(*) FILTER (WHERE result_status = 'pending' OR result_status IS NULL) AS pending,
               sum(stake_units) FILTER (WHERE result_status NOT IN ('pending','void')) AS staked,
               sum(profit_units) FILTER (WHERE result_status NOT IN ('pending')) AS profit,
               count(*) FILTER (WHERE result_status IN ('win','half_win')) AS wins,
               (SELECT count(*) FROM per_fixture) AS fixtures,
               (SELECT stddev_samp(profit) FROM per_fixture) AS fixture_profit_sd
        FROM bets
    """)
    assert r is not None
    return r


PERFORMANCE_SLICES = """
WITH bets AS (
    SELECT DISTINCT ON (v.model_id, p.fixture_id, p.market_key, p.selection, p.line, p.odds_captured_at,
                        p.decision_rule_version)
           m.name AS model, p.market_key AS market, p.decision_rule_version AS rule,
           to_char(date_trunc('month', f.kickoff_at), 'YYYY-MM') AS month,
           CASE WHEN p.market_odds < 1.70 THEN '1: < 1.70' WHEN p.market_odds < 2.50 THEN '2: 1.70-2.49'
                WHEN p.market_odds < 4.00 THEN '3: 2.50-3.99' ELSE '4: >= 4.00' END AS odds_band,
           p.fixture_id, p.stake_units, p.market_odds, p.ev, pr.result_status, pr.profit_units
      FROM picks.picks p
      JOIN models.model_versions v ON v.id = p.model_version_id
      JOIN models.model_registry m ON m.id = v.model_id
      JOIN core.fixtures f ON f.id = p.fixture_id
      LEFT JOIN picks.pick_results pr ON pr.pick_id = p.id
     ORDER BY v.model_id, p.fixture_id, p.market_key, p.selection, p.line, p.odds_captured_at,
              p.decision_rule_version, p.id
), per_fixture AS (
    -- One row per slice and match, in one pass over the settled bets (grouping sets, not five copies of them).
    SELECT CASE WHEN GROUPING(market) = 0 THEN 'market' WHEN GROUPING(model) = 0 THEN 'model'
                WHEN GROUPING(rule) = 0 THEN 'rule' WHEN GROUPING(month) = 0 THEN 'month'
                ELSE 'odds_band' END AS dimension,
           CASE WHEN GROUPING(market) = 0 THEN market WHEN GROUPING(model) = 0 THEN model
                WHEN GROUPING(rule) = 0 THEN rule WHEN GROUPING(month) = 0 THEN month
                ELSE odds_band END AS key,
           count(*) AS n,
           sum(stake_units) FILTER (WHERE result_status <> 'void') AS staked,
           sum(profit_units) AS profit,
           count(*) FILTER (WHERE result_status IN ('win', 'half_win')) AS wins,
           sum(market_odds) AS odds_sum,
           sum(ev * stake_units) FILTER (WHERE result_status <> 'void') AS expected
      FROM bets
     WHERE result_status IS NOT NULL AND result_status NOT IN ('pending')
     GROUP BY GROUPING SETS ((market, fixture_id), (model, fixture_id), (rule, fixture_id), (month, fixture_id),
                             (odds_band, fixture_id))
)
SELECT dimension, key, sum(n)::int AS settled, sum(staked) AS staked, sum(profit) AS profit,
       count(*)::int AS fixtures, stddev_samp(profit) AS fixture_profit_sd, sum(wins)::int AS wins,
       sum(odds_sum) / sum(n) AS mean_odds, sum(expected) AS expected_profit
  FROM per_fixture
 GROUP BY dimension, key ORDER BY dimension, key
"""
"""The interval is clustered by fixture: several picks on one match (lines of one total, both models) win or lose
together, so 1,500 picks on 100 matches carry the information of about 100 bets, not 1,500. Until 5 Oct 2026 the
interval treated every pick as independent and showed +22.7% +/-6 for over/under, whose fixture-resampled interval
was -13% to +55%."""


def performance_slices(conn: Conn) -> list[Row]:
    return fetch_all(conn, PERFORMANCE_SLICES)
