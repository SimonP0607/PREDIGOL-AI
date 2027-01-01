"""SQL for the product's own endpoints: picks re-priced now, picks as taken once their match started."""

from __future__ import annotations

from datetime import datetime

from fbi.api.repositories import Conn, Row, fetch_all, fetch_one
from fbi.core.decision_versions import DECISION_CORE

CONSENSUS_METHOD = "shin"
"""The de-vigging the pick engine compares against (fbi.picks.engine.CONSENSUS_METHOD)."""

_BADGES = """
       f.kickoff_at, f.status_group AS fixture_status, f.home_team_id, f.away_team_id,
       th.name AS home_name, th.logo_url AS home_logo, ta.name AS away_name, ta.logo_url AS away_logo,
       c.id AS competition_id, c.name AS competition_name, c.country AS competition_country,
       c.logo_url AS competition_logo, c.flag_url AS competition_flag
"""

_BADGE_JOINS = """
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
"""

# The newest de-vigged consensus of each pick's own selection: one short read per pick, down the index of its match
# (fixture_id, as_of DESC). Its best_odds / best_bookmaker are the best price on offer at that capture.
# BE-151: it was one list for the whole window, joined afterwards; the planner expected one price per match and compared every pick
# with every price - 18.7 million pairs and 10 to 17 s on 26 Dec 2026 (4,464 picks in 137 matches), past the API's 10 s limit.
_NEWEST_CONSENSUS = """
  LEFT JOIN LATERAL (
      SELECT mc.p_fair, mc.best_odds, mc.best_bookmaker_id, mc.n_bookmakers, mc.as_of
        FROM market.market_consensus mc
       WHERE mc.fixture_id = p.fixture_id AND mc.market_key = p.market_key AND mc.selection = p.selection AND mc.line = p.line
         AND mc.devig_method = %(method)s AND mc.as_of <= %(now)s AND mc.as_of >= %(since)s
       ORDER BY mc.as_of DESC
       LIMIT 1) lc ON true
"""

PICK_CANDIDATES = """
WITH fx AS (
    SELECT f.id FROM core.fixtures f WHERE f.kickoff_at >= %(now)s AND f.kickoff_at < %(until)s
       AND (%(fixture)s::bigint IS NULL OR f.id = %(fixture)s)
)
SELECT p.id AS pick_id, p.fixture_id, """ + _BADGES + """,
       p.market_key, p.selection, p.line, p.status AS pick_status, p.created_at AS pick_created_at,
       v.status AS model_status, m.name AS model, p.p_calibrated AS p_model, p.p_push,
       p.p_calibrated_lo AS p_low, p.p_calibrated_hi AS p_high, p.model_version_id,
       lc.p_fair, lc.best_odds, lc.best_bookmaker_id AS bookmaker_id, b.name AS bookmaker, lc.as_of AS price_at,
       lc.n_bookmakers
  FROM picks.picks p
  JOIN fx ON fx.id = p.fixture_id
  JOIN core.fixtures f ON f.id = p.fixture_id
""" + _BADGE_JOINS + """
  JOIN models.model_versions v ON v.id = p.model_version_id
  JOIN models.model_registry m ON m.id = v.model_id
""" + _NEWEST_CONSENSUS + """
  LEFT JOIN market.bookmakers b ON b.id = lc.best_bookmaker_id
 WHERE (p.status IN ('qualified', 'published') OR (%(include_shadow)s AND p.status = 'shadow'))
   AND NOT EXISTS (SELECT 1 FROM picks.pick_results pr WHERE pr.pick_id = p.id AND pr.result_status <> 'pending')
 ORDER BY f.kickoff_at, p.id
"""

STARTED_PICKS = """
WITH fx AS (
    SELECT f.id, f.kickoff_at FROM core.fixtures f
     WHERE f.kickoff_at <= %(now)s
       AND (%(fixture)s::bigint IS NOT NULL OR f.kickoff_at >= %(since)s)
       AND (%(fixture)s::bigint IS NULL OR f.id = %(fixture)s)
), made AS (
    SELECT p.*, COALESCE(NULLIF(p.status, 'settled'),
                         (SELECT e.from_status FROM picks.pick_events e
                           WHERE e.pick_id = p.id AND e.to_status = 'settled' AND e.event_kind = 'status'
                           ORDER BY e.at LIMIT 1)) AS was
      FROM picks.picks p JOIN fx ON fx.id = p.fixture_id
     WHERE p.created_at < fx.kickoff_at AND p.odds_captured_at < fx.kickoff_at
), last_pick AS (
    SELECT DISTINCT ON (made.fixture_id, made.market_key, made.selection, made.line) made.*,
           count(*) OVER (PARTITION BY made.fixture_id, made.market_key, made.selection, made.line) AS evaluations
      FROM made
     WHERE made.was IN ('qualified', 'published') OR (%(include_shadow)s AND made.was = 'shadow')
     ORDER BY made.fixture_id, made.market_key, made.selection, made.line, made.created_at DESC, made.id DESC
)
SELECT p.id AS pick_id, p.fixture_id, """ + _BADGES + """,
       f.status_short, p.market_key, p.selection, p.line, p.was AS pick_status, m.name AS model,
       p.created_at, p.odds_captured_at AS taken_at, p.market_odds AS odds_taken, b.name AS bookmaker,
       p.p_calibrated AS p_model, p.p_push, p.p_market_fair AS p_market, p.fair_odds, p.edge, p.ev, p.evaluations,
       ls.elapsed AS live_minute, ls.extra AS live_extra, ls.goals_home AS live_home, ls.goals_away AS live_away,
       r.reg_goals_home AS score_home, r.reg_goals_away AS score_away,
       pr.result_status, pr.profit_units, pr.settled_at, pr.review_reason,
       lv.near_close_odds, lv.lv_raw AS line_value
  FROM last_pick p
  JOIN core.fixtures f ON f.id = p.fixture_id
""" + _BADGE_JOINS + """
  JOIN models.model_versions v ON v.id = p.model_version_id
  JOIN models.model_registry m ON m.id = v.model_id
  LEFT JOIN market.bookmakers b ON b.id = p.bookmaker_id
  LEFT JOIN core.fixture_results r ON r.fixture_id = p.fixture_id
  LEFT JOIN picks.pick_results pr ON pr.pick_id = p.id
  LEFT JOIN picks.pick_line_value lv ON lv.pick_id = p.id
  LEFT JOIN LATERAL (
      SELECT s.elapsed, s.extra, s.goals_home, s.goals_away FROM core.fixture_live_states s
       WHERE s.fixture_id = p.fixture_id ORDER BY s.observed_at DESC LIMIT 1) ls ON true
 ORDER BY f.kickoff_at DESC, f.id, p.ev DESC, p.id
"""

IDEA_LIFE = """
  JOIN LATERAL (SELECT x.event, x.moved_by, x.reason, x.at, x.p_page, x.odds, x.detail->'lineups' AS lineups, x.detail->'new' AS new
                  FROM intel.idea_pick_events x WHERE x.pick_id = p.id {before}
                 ORDER BY x.at DESC, x.id DESC LIMIT 1) e ON true
"""
"""How a pick stands: what its last event says (IA-635); of a match that has started, the last one before it did."""
IDEA_STEP = """jsonb_build_object('at', e.at, 'event', e.event, 'moved_by', e.moved_by, 'reason', e.reason, 'page', e.p_page, 'odds', e.odds,
       'lineups', e.lineups, 'new', e.new) AS step"""
"""That last event, as the life of a pick tells its steps (``idea_board.step``)."""

IDEA_PICKS = """
SELECT p.id AS pick_id, p.fixture_id, """ + _BADGES + """, th.is_national AS home_is_national,
       p.version AS rule, p.idea, p.family, p.market_key, p.selection, p.line, p.strength, p.band, p.known_at, p.p_page, p.p_houses, p.odds, p.min_odds, p.bookmaker, p.price_at,
       p.content, e.event, """ + IDEA_STEP + """, n.p_page AS now_page, n.p_houses AS now_houses, n.odds AS now_odds, n.bookmaker AS now_bookmaker, n.price_at AS now_price_at,
       n.pick_id IS NOT NULL AS looked
  FROM intel.idea_picks p
  JOIN core.fixtures f ON f.id = p.fixture_id
""" + _BADGE_JOINS + IDEA_LIFE.format(before="") + """
  LEFT JOIN intel.idea_pick_now n ON n.pick_id = p.id
 WHERE p.scope = 'pick' AND e.event IN ('publicado', 'confirmado')
   AND f.kickoff_at >= %(now)s AND f.kickoff_at < %(until)s AND (%(fixture)s::bigint IS NULL OR f.id = %(fixture)s)
 ORDER BY p.strength DESC, f.kickoff_at, p.id
"""
"""The picks born from a reading (IA-635) that stand, of the matches still to come: in the order of their reasons, never of their value."""

IDEA_STARTED = """
SELECT p.id AS pick_id, p.fixture_id, """ + _BADGES + """, th.is_national AS home_is_national, f.status_short,
       p.version AS rule, p.idea, p.family, p.market_key, p.selection, p.line, p.strength, p.known_at AS created_at, p.price_at AS taken_at, p.odds AS odds_taken, p.bookmaker,
       p.p_page AS p_model, coalesce(p.p_houses, p.p_page) AS p_market, p.content, """ + IDEA_STEP + """,
       ls.elapsed AS live_minute, ls.extra AS live_extra, ls.goals_home AS live_home, ls.goals_away AS live_away,
       r.reg_goals_home AS score_home, r.reg_goals_away AS score_away, pr.status AS result_status, pr.profit_units, pr.settled_at
  FROM intel.idea_picks p
  JOIN core.fixtures f ON f.id = p.fixture_id
""" + _BADGE_JOINS + IDEA_LIFE.format(before="AND x.at < f.kickoff_at") + """
  LEFT JOIN core.fixture_results r ON r.fixture_id = p.fixture_id
  LEFT JOIN LATERAL (SELECT x.status, x.profit_units, x.settled_at FROM intel.idea_pick_results x WHERE x.pick_id = p.id
                      ORDER BY x.settled_at DESC, x.id DESC LIMIT 1) pr ON true
  LEFT JOIN LATERAL (
      SELECT s.elapsed, s.extra, s.goals_home, s.goals_away FROM core.fixture_live_states s
       WHERE s.fixture_id = p.fixture_id ORDER BY s.observed_at DESC LIMIT 1) ls ON true
 WHERE p.scope = 'pick' AND e.event IN ('publicado', 'confirmado') AND f.kickoff_at <= %(now)s
   AND (%(fixture)s::bigint IS NOT NULL OR f.kickoff_at >= %(since)s) AND (%(fixture)s::bigint IS NULL OR f.id = %(fixture)s)
 ORDER BY f.kickoff_at DESC, f.id, p.strength DESC, p.id
"""

INTEL_DECISIONS = """
SELECT DISTINCT ON (d.fixture_id, d.market_key, d.selection, d.line)
       d.id, d.fixture_id, d.market_key, d.selection, d.line, d.known_at, d.checkpoint, d.state, d.reasons, d.filters,
       d.odds, d.price_at, d.p_model, d.p_cal, d.p_market, d.ev_cal, d.edge_cal
  FROM intel.decisions d
 WHERE d.decision_version = %(version)s AND d.fixture_id = ANY(%(fixtures)s) AND d.known_at <= %(now)s
 ORDER BY d.fixture_id, d.market_key, d.selection, d.line, d.known_at DESC, d.id DESC
"""

LIVE_FRESHNESS = """
SELECT (SELECT max(observed_at) FROM core.fixture_live_states
         WHERE observed_at > %(now)s - interval '1 day') AS live_at
"""


def pick_candidates(conn: Conn, *, now: datetime, until: datetime, since: datetime,
                    include_shadow: bool, fixture_id: int | None = None) -> list[Row]:
    return fetch_all(conn, PICK_CANDIDATES, {"now": now, "until": until, "since": since,
                                             "include_shadow": include_shadow, "method": CONSENSUS_METHOD,
                                             "fixture": fixture_id})


def started_picks(conn: Conn, *, now: datetime, since: datetime, include_shadow: bool,
                  fixture_id: int | None = None) -> list[Row]:
    """The last pre-match pick per selection of the matches that kicked off since ``since`` (or of one match,
    whenever it kicked off), as it was taken - with the match's state and the result."""
    return fetch_all(conn, STARTED_PICKS, {"now": now, "since": since, "include_shadow": include_shadow,
                                           "fixture": fixture_id})


def idea_picks(conn: Conn, *, now: datetime, until: datetime, fixture_id: int | None = None) -> list[Row]:
    return fetch_all(conn, IDEA_PICKS, {"now": now, "until": until, "fixture": fixture_id})


def idea_started(conn: Conn, *, now: datetime, since: datetime, fixture_id: int | None = None) -> list[Row]:
    return fetch_all(conn, IDEA_STARTED, {"now": now, "since": since, "fixture": fixture_id})


def intel_decisions(conn: Conn, *, fixture_ids: list[int], now: datetime) -> list[Row]:
    """PrediGol Intelligence's newest decision (``decision-v1``, the pipeline's layer) on each selection of these matches as of
    ``now``, whatever its checkpoint: the calibrated probability, EV and edge, the state and the reasons (plan PICKS, F3). The
    pipeline decides before kick-off only (``intel.decisions`` refuses a ``known_at`` after it), so for a match that has started
    it is the decision it had at the whistle."""
    if not fixture_ids:
        return []
    return fetch_all(conn, INTEL_DECISIONS, {"version": DECISION_CORE, "fixtures": sorted(set(fixture_ids)), "now": now})


def live_freshness(conn: Conn, *, now: datetime) -> datetime | None:
    row = fetch_one(conn, LIVE_FRESHNESS, {"now": now})
    return row["live_at"] if row else None
