"""Counts, freshness and the job ledger - for Overview and Data Quality."""

from __future__ import annotations

from datetime import datetime

from fbi.api.repositories import Conn, Row, fetch_all, fetch_one


def database_stats(conn: Conn) -> Row:
    """The catalogue's own counts and the schema: small tables, read each time."""
    r = fetch_one(conn, """
        SELECT (SELECT version_num FROM alembic_version) AS revision,
               (SELECT count(*) FROM core.competitions) AS competitions_known,
               (SELECT count(*) FROM core.competitions WHERE is_tracked) AS competitions_tracked,
               (SELECT count(*) FROM core.teams) AS teams,
               (SELECT count(*) FROM market.bookmakers) AS bookmakers,
               (SELECT count(*) FROM market.markets WHERE is_tracked) AS markets_tracked
    """)
    assert r is not None
    return r


def history_counts(conn: Conn) -> Row:
    """How many rows the history holds: every one of them is counted, so its caller keeps the answer (AP-A06)."""
    r = fetch_one(conn, """
        SELECT (SELECT count(*) FROM core.fixtures) AS fixtures,
               (SELECT count(*) FROM core.fixture_results) AS fixtures_with_result,
               (SELECT count(*) FROM market.odds_snapshots) AS odds_snapshots,
               (SELECT count(*) FROM market.near_close_snapshots) AS near_close_snapshots,
               (SELECT count(*) FROM raw.ingestion_payloads) AS raw_payloads,
               (SELECT count(*) FROM models.predictions) AS predictions,
               (SELECT count(*) FROM picks.picks) AS picks,
               ended.finished, ended.finished_with_result
        FROM (SELECT count(*) AS finished, count(r.fixture_id) AS finished_with_result
              FROM core.fixtures f LEFT JOIN core.fixture_results r ON r.fixture_id = f.id
              WHERE f.status_group = 'finished') ended
    """)
    assert r is not None
    return r


def fixture_counts(conn: Conn, at: datetime) -> Row:
    """The matches ahead and the ones whose result is late, through the index of the matches not played yet."""
    r = fetch_one(conn, """
        SELECT count(*) FILTER (WHERE f.status_group = 'scheduled' AND f.kickoff_at BETWEEN %(at)s AND %(at)s + interval '24 hours') AS upcoming_24h,
               count(*) FILTER (WHERE f.status_group = 'scheduled' AND f.kickoff_at BETWEEN %(at)s AND %(at)s + interval '7 days') AS upcoming_7d,
               count(*) FILTER (WHERE c.is_tracked AND ((f.status_group = 'scheduled' AND f.kickoff_at < %(at)s - interval '15 minutes') OR (f.status_group = 'live' AND f.kickoff_at < %(at)s - interval '210 minutes'))) AS awaiting_result
        FROM core.fixtures f
        JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
        JOIN core.competitions c ON c.id = cs.competition_id
        WHERE f.status_group IN ('scheduled', 'live') AND f.kickoff_at <= %(at)s + interval '7 days'
    """, {"at": at})
    assert r is not None
    return r


def next_fixture_id(conn: Conn, at: datetime) -> int | None:
    r = fetch_one(conn, """
        SELECT f.id FROM core.fixtures f
        WHERE f.status_group = 'scheduled' AND f.kickoff_at >= %s ORDER BY f.kickoff_at, f.id LIMIT 1
    """, (at,))
    return int(r["id"]) if r else None


_LAST_RUN = """COALESCE(
                   (SELECT max(finished_at) FROM raw.ingestion_runs WHERE job_type = '{job}' AND status IN ('completed','partial')
                       AND started_at > now() - interval '1 day'),
                   (SELECT max(finished_at) FROM raw.ingestion_runs WHERE job_type = '{job}' AND status IN ('completed','partial')))"""

FRESHNESS = f"""
        WITH RECURSIVE endpoints AS (
            (SELECT endpoint FROM raw.ingestion_payloads ORDER BY endpoint LIMIT 1)
            UNION ALL
            SELECT (SELECT p.endpoint FROM raw.ingestion_payloads p WHERE p.endpoint > e.endpoint ORDER BY p.endpoint LIMIT 1)
              FROM endpoints e WHERE e.endpoint IS NOT NULL
        )
        SELECT (SELECT max(newest.fetched_at) FROM endpoints e CROSS JOIN LATERAL (
                    SELECT p.fetched_at FROM raw.ingestion_payloads p WHERE p.endpoint = e.endpoint
                     ORDER BY p.fetched_at DESC LIMIT 1) newest) AS last_payload_at,
               {_LAST_RUN.format(job="fixtures_sync")} AS last_fixtures_sync_at,
               {_LAST_RUN.format(job="results_sync")} AS last_results_sync_at,
               {_LAST_RUN.format(job="odds_capture")} AS last_odds_capture_at,
               COALESCE((SELECT max(captured_at) FROM market.odds_snapshots WHERE captured_at > now() - interval '3 hours'),
                        (SELECT max(captured_at) FROM market.odds_snapshots)) AS last_snapshot_at
"""
"""When each thing last arrived, without walking its table (AP-A06). The newest payload of each endpoint is the first entry of the
index ``(endpoint, fetched_at DESC)``; a run or a price of the last hours is found by date, and only when there is none is the
whole table read - ``COALESCE`` reads the second only then."""


def freshness(conn: Conn) -> Row:
    r = fetch_one(conn, FRESHNESS)
    assert r is not None
    return r


def recent_runs(conn: Conn, *, limit: int, job_type: str | None = None, status: str | None = None) -> list[Row]:
    return fetch_all(conn, """
        SELECT id, job_type, job_name, status, started_at, finished_at, duration_ms, api_calls,
               payloads_stored, rows_written, rows_updated, errors, last_error, notes,
               CASE WHEN owner_pid IS NOT NULL THEN owner_host || ':' || owner_pid END AS owner,
               heartbeat_at, deadline_at
        FROM raw.ingestion_runs
        WHERE (%(job_type)s::text IS NULL OR job_type = %(job_type)s::text)
          AND (%(status)s::text IS NULL OR status = %(status)s::text)
        ORDER BY started_at DESC, id DESC LIMIT %(limit)s
    """, {"limit": limit, "job_type": job_type, "status": status})


def coverage_by_competition(conn: Conn, at: datetime, horizon_hours: int) -> list[Row]:
    return fetch_all(conn, """
        SELECT c.id AS competition_id, c.name AS competition, cs.season,
               count(DISTINCT f.id) FILTER (WHERE f.status_group = 'scheduled'
                   AND f.kickoff_at BETWEEN %(at)s AND %(at)s + make_interval(hours => %(h)s)) AS fixtures_in_horizon,
               count(DISTINCT f.id) FILTER (WHERE f.status_group = 'scheduled'
                   AND f.kickoff_at BETWEEN %(at)s AND %(at)s + make_interval(hours => %(h)s)
                   AND EXISTS (SELECT 1 FROM market.odds_snapshots o WHERE o.fixture_id = f.id)) AS fixtures_with_odds,
               (SELECT count(DISTINCT o.bookmaker_id) FROM market.odds_snapshots o JOIN core.fixtures f2 ON f2.id = o.fixture_id
                  WHERE f2.competition_season_id = cs.id AND o.captured_at >= %(at)s - interval '24 hours') AS bookmakers_seen_24h,
               (SELECT count(DISTINCT o.market_key) FROM market.odds_snapshots o JOIN core.fixtures f2 ON f2.id = o.fixture_id
                  WHERE f2.competition_season_id = cs.id AND o.captured_at >= %(at)s - interval '24 hours') AS markets_seen_24h,
               (SELECT max(o.captured_at) FROM market.odds_snapshots o JOIN core.fixtures f2 ON f2.id = o.fixture_id
                  WHERE f2.competition_season_id = cs.id) AS last_capture_at,
               count(DISTINCT f.id) FILTER (WHERE ((f.status_group = 'scheduled' AND f.kickoff_at < %(at)s - interval '15 minutes') OR (f.status_group = 'live' AND f.kickoff_at < %(at)s - interval '210 minutes'))) AS fixtures_awaiting_result
        FROM core.competitions c
        JOIN core.competition_seasons cs ON cs.competition_id = c.id
        LEFT JOIN core.fixtures f ON f.competition_season_id = cs.id
        WHERE c.is_tracked AND cs.is_current
        GROUP BY c.id, cs.id ORDER BY c.name
    """, {"at": at, "h": horizon_hours})


def lineage_gaps(conn: Conn) -> Row:
    r = fetch_one(conn, """
        SELECT (SELECT count(*) FROM core.fixtures WHERE source_payload_hash IS NULL) AS fixtures_without_lineage,
               (SELECT count(*) FROM core.fixture_results WHERE source_payload_hash IS NULL) AS results_without_lineage
    """)
    assert r is not None
    return r


REGISTERED_ISSUES = """
SELECT id, code, severity, entity_type, entity_id, provider, provider_entity_id,
       field AS field_name, observed, expected, detail, payload_hash, occurrences, status,
       detected_at, last_seen_at
  FROM audit.data_quality_issues
 WHERE (%(code)s::text IS NULL OR code = %(code)s)
   AND (%(status)s::text IS NULL OR status = %(status)s)
   AND (NOT %(open_only)s OR status IN ('open','acknowledged'))
 ORDER BY CASE severity WHEN 'critical' THEN 0 WHEN 'error' THEN 1 WHEN 'warning' THEN 2 ELSE 3 END,
          last_seen_at DESC
 LIMIT %(limit)s
"""

ISSUE_SUMMARY = """
SELECT code, code_name, is_provider_fact, severity, entity_type, issues, occurrences,
       first_detected_at, last_seen_at
  FROM audit.open_quality_issues
 ORDER BY CASE severity WHEN 'critical' THEN 0 WHEN 'error' THEN 1 WHEN 'warning' THEN 2 ELSE 3 END,
          issues DESC
"""

CHECK_RUNS = """
SELECT id, check_name, scope, severity, passed, population, offenders, issues_opened, checked_at,
       CASE WHEN population IS NULL OR population = 0 OR offenders IS NULL THEN NULL
            ELSE round(offenders::numeric / population, 6)::float8 END AS ratio
  FROM audit.data_quality_checks
 ORDER BY checked_at DESC
 LIMIT %(limit)s
"""

QUOTA_TODAY = """
SELECT quota_date, spent, budget, GREATEST(0, budget - spent) AS remaining, updated_at,
       CASE WHEN budget = 0 THEN NULL ELSE round(spent::numeric / budget, 6)::float8 END AS used_fraction
  FROM raw.provider_quota
 WHERE provider = %(provider)s
 ORDER BY quota_date DESC
 LIMIT 1
"""

PROVIDER_FACTS = """
SELECT (SELECT coalesce(sum(spent), 0) FROM raw.provider_quota
         WHERE provider = %(provider)s AND quota_date >= current_date - 6) AS last_7_days_spent,
       (SELECT count(*) FROM raw.ingestion_payloads) AS payloads_stored,
       (SELECT max(fetched_at) FROM raw.ingestion_payloads) AS newest_payload_at,
       (SELECT count(DISTINCT endpoint) FROM raw.ingestion_payloads) AS endpoints_seen,
       (SELECT count(*) FROM market.provider_markets) AS provider_markets_known,
       (SELECT count(*) FROM market.provider_markets WHERE market_key IS NOT NULL)
           AS provider_markets_mapped,
       (SELECT count(*) FROM market.provider_markets WHERE source = 'observed')
           AS provider_markets_observed_only
"""
