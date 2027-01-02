"""Reads the pool, writes the waves and settles the combinations of the parlay laboratory (IA-257). Writes only ``ai.parlay_lab_*`` (append-only)."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from fbi.parlaylab import generator as g
from fbi.picks.daily import load_candidates, product_day
from fbi.picks.product_settlement import parlay_outcome

SETTLE_VERSION: Final = "parlay-lab-settle-v1"
LEG_RESULT: Final = {"win": "WIN", "loss": "LOSS", "push": "PUSH", "half_win": "HALF_WIN", "half_loss": "HALF_LOSS", "void": "VOID"}
OUTCOME: Final = {"WON": "won", "LOST": "lost", "VOID": "void", "PARTIAL_VOID": "partial_void"}
MIN_MINUTES_TO_KICKOFF: Final = 30
"""A combination is drawn only from selections whose match is at least this far away: it is registered before, not on, the whistle."""


def _d(x: Any) -> Decimal | None:
    return None if x is None else Decimal(str(x))


def load_pool(conn: psycopg.Connection[Any], *, at: datetime, until: datetime) -> list[g.PoolLeg]:
    """Every selection with a probability and a price whose match is still ahead: the candidates of the product (qualified, published or shadow)
    at the best price now. The probability of winning is the unconditional one (``p_model`` is conditional on the bet being settled)."""
    out: list[g.PoolLeg] = []
    for r in load_candidates(conn, at=at, until=until, include_shadow=True):
        odds, p = _d(r.get("best_odds")), _d(r.get("p_model"))
        if odds is None or p is None or odds <= 1 or not 0 < p < 1:
            continue
        if (r["kickoff_at"] - at).total_seconds() < MIN_MINUTES_TO_KICKOFF * 60:
            continue
        keep = 1 - (_d(r.get("p_push")) or Decimal(0))
        low, high = _d(r.get("p_low")), _d(r.get("p_high"))
        out.append(g.PoolLeg(
            pick_id=int(r["pick_id"]), fixture_id=int(r["fixture_id"]), kickoff_at=r["kickoff_at"], day=product_day(r["kickoff_at"]).isoformat(),
            home_team_id=int(r["home_team_id"]), away_team_id=int(r["away_team_id"]),
            competition_id=None if r.get("competition_id") is None else int(r["competition_id"]),
            market_key=r["market_key"], selection=r["selection"], line=Decimal(str(r["line"])), odds=odds, p_model=p * keep,
            p_low=None if low is None else low * keep, p_high=None if high is None else high * keep, p_market=_d(r.get("p_fair")),
            n_bookmakers=r.get("n_bookmakers"), price_at=r.get("price_at"), bookmaker=r.get("bookmaker"), model=r.get("model")))
    return out


def write_wave(conn: psycopg.Connection[Any], *, day: Any, slot: int, at: datetime, window: tuple[datetime, datetime], combos: list[g.Combo],
               report: g.WaveReport, budget: g.Budget, code_version: str | None, version: str = g.VERSION) -> tuple[int, int] | None:
    """One wave and its combinations; returns (combinations written, of them eligible), or ``None`` when that wave already exists (idempotent).
    A combination already registered by an earlier wave (same legs, same odds) is left as it was, not rewritten. The wave row carries its final
    counts from the start because the table is append-only."""
    with conn.cursor() as cur:
        cur.execute("SELECT 1 FROM ai.parlay_lab_waves WHERE rule_version = %s AND day = %s AND slot = %s", (version, day, slot))
        if cur.fetchone() is not None:
            return None
        cur.execute("SELECT combo_key FROM ai.parlay_lab_combos WHERE rule_version = %s AND combo_key = ANY(%s)", (version, [c.key for c in combos]))
        known = {str(r[0]) for r in cur.fetchall()}
        fresh = [c for c in combos if c.key not in known]
        eligible = sum(c.eligible for c in fresh)
        cur.execute(
            "INSERT INTO ai.parlay_lab_waves (rule_version, day, slot, generated_at, window_from, window_to, pool_size, pool_used, fixtures, attempts, "
            "n_combos, n_eligible, seconds, stopped_by, budgets, by_stratum, code_version) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id",
            (version, day, slot, at, window[0], window[1], report.pool_size, report.pool_used, report.fixtures, report.attempts, len(fresh), eligible,
             report.seconds, report.stopped_by, Jsonb({"max_combos": budget.max_combos, "max_pool": budget.max_pool, "max_seconds": budget.max_seconds}),
             Jsonb(report.by_stratum), code_version))
        wave = cur.fetchone()
        assert wave is not None
        for c in fresh:
            cur.execute(
                "INSERT INTO ai.parlay_lab_combos (wave_id, rule_version, combo_key, n_legs, structure, scope, band, stratum, combined_odds, p_joint, "
                "p_joint_low, p_joint_method, ev, eligible, exploratory_reasons, dependence, first_kickoff, last_kickoff, known_at) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id",
                (int(wave[0]), version, c.key, c.n_legs, c.structure, c.scope, c.band, c.stratum, c.combined_odds, c.p_joint, c.p_joint_low,
                 c.p_joint_method, c.ev, c.eligible, Jsonb(list(c.exploratory_reasons)), Jsonb(list(c.dependence)),
                 c.legs[0].kickoff_at, c.legs[-1].kickoff_at, at))
            made = cur.fetchone()
            assert made is not None
            for n, x in enumerate(c.legs, 1):
                cur.execute(
                    "INSERT INTO ai.parlay_lab_legs (combo_id, leg_no, pick_id, fixture_id, kickoff_at, market_key, selection, line, odds, n_bookmakers, "
                    "p_model, p_low, p_high, p_market, price_at, bookmaker, model, known_at) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    (int(made[0]), n, x.pick_id, x.fixture_id, x.kickoff_at, x.market_key, x.selection, x.line, x.odds, x.n_bookmakers,
                     x.p_model.quantize(Decimal("0.000001")), None if x.p_low is None else x.p_low.quantize(Decimal("0.000001")),
                     None if x.p_high is None else x.p_high.quantize(Decimal("0.000001")),
                     None if x.p_market is None else x.p_market.quantize(Decimal("0.000001")), x.price_at, x.bookmaker, x.model, at))
    return len(fresh), eligible


SETTLEABLE_SQL = """
SELECT c.id, c.last_kickoff
  FROM ai.parlay_lab_combos c
 WHERE c.last_kickoff < %(before)s
   AND NOT EXISTS (SELECT 1 FROM ai.parlay_lab_settlements s WHERE s.combo_id = c.id)
 ORDER BY c.last_kickoff, c.id
 LIMIT %(n)s
"""

LEGS_SQL = """
SELECT l.leg_no, l.odds, l.fixture_id, pr.result_status
  FROM ai.parlay_lab_legs l LEFT JOIN picks.pick_results pr ON pr.pick_id = l.pick_id
 WHERE l.combo_id = %(c)s ORDER BY l.leg_no
"""


def settle(conn: psycopg.Connection[Any], *, at: datetime, before: datetime, limit: int = 2000) -> dict[str, int]:
    """Settle the combinations whose last match started before ``before`` and whose every leg has a final result. A combination with a leg still
    pending, or whose leg has no result row, waits: nothing is guessed. The frozen odds of the leg are used, never the pick's later ones."""
    counts = {"looked": 0, "settled": 0, "waiting": 0, **dict.fromkeys(OUTCOME.values(), 0)}
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(SETTLEABLE_SQL, {"before": before, "n": limit})
        combos = [int(r["id"]) for r in cur.fetchall()]
    for combo_id in combos:
        counts["looked"] += 1
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(LEGS_SQL, {"c": combo_id})
            legs = cur.fetchall()
        statuses = [(LEG_RESULT.get(str(x["result_status"]), "PENDING"), Decimal(x["odds"])) for x in legs]
        outcome = parlay_outcome([(s, o) for s, o in statuses])
        if outcome is None or outcome[1] is None:
            counts["waiting"] += 1
            continue
        status, profit = outcome
        won = sum(s in ("WIN", "HALF_WIN") for s, _ in statuses)
        lost = sum(s in ("LOSS", "HALF_LOSS") for s, _ in statuses)
        void = sum(s in ("VOID", "PUSH") for s, _ in statuses)
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO ai.parlay_lab_settlements (combo_id, result, n_won, n_lost, n_void, profit_units, leg_results, settle_version, known_at) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (combo_id) DO NOTHING",
                (combo_id, OUTCOME[status], won, lost, void, profit, Jsonb([{"leg": x["leg_no"], "result": s.lower()} for x, (s, _) in zip(legs, statuses, strict=True)]),
                 SETTLE_VERSION, at))
        counts["settled"] += 1
        counts[OUTCOME[status]] += 1
    return counts


# --- IA-260: pre-registered hypotheses, the rows they are judged on, and the daily report ---------------------------------------------------------

ROWS_SQL = """
SELECT c.id, c.n_legs, c.structure, c.scope, c.band, c.eligible, c.p_joint::float8 AS p_joint, c.combined_odds::float8 AS combined_odds,
       c.p_joint_low::float8 AS p_joint_low,
       CASE WHEN count(l.p_market) = count(*) THEN exp(sum(ln(l.p_market::float8))) END AS p_market_joint,
       c.known_at, (c.first_kickoff AT TIME ZONE 'America/Bogota')::date AS day, s.result, s.profit_units::float8 AS profit_units,
       s.known_at AS settled_at, array_agg(DISTINCT l.pick_id) AS pick_ids, array_agg(DISTINCT l.market_key) AS markets,
       array_agg(DISTINCT l.fixture_id) AS fixture_ids
  FROM ai.parlay_lab_combos c JOIN ai.parlay_lab_legs l ON l.combo_id = c.id LEFT JOIN ai.parlay_lab_settlements s ON s.combo_id = c.id
 GROUP BY c.id, s.id
 ORDER BY c.id DESC LIMIT %(cap)s
"""
MAX_ROWS: Final = 50_000
SETTLED_SQL: Final = """
SELECT c.id, c.n_legs, c.structure, c.scope, c.band, c.eligible, c.p_joint::float8 AS p_joint, c.combined_odds::float8 AS combined_odds,
       CASE WHEN count(l.p_market) = count(*) THEN exp(sum(ln(l.p_market::float8))) END AS p_market_joint,
       c.known_at, (c.first_kickoff AT TIME ZONE 'America/Bogota')::date AS day, s.result, s.profit_units::float8 AS profit_units,
       s.n_void = 0 AND bool_and(l.market_key NOT IN ('AH', 'OU') OR abs(mod(l.line * 2, 2)) = 1) AS plain,
       array_agg(DISTINCT l.market_key) AS markets, array_agg(DISTINCT l.fixture_id) AS fixture_ids
  FROM ai.parlay_lab_combos c JOIN ai.parlay_lab_legs l ON l.combo_id = c.id JOIN ai.parlay_lab_settlements s ON s.combo_id = c.id
 WHERE c.known_at >= %(since)s AND (c.first_kickoff AT TIME ZONE 'America/Bogota')::date <= %(until)s
 GROUP BY c.id, s.id
"""
"""Every settled combination drawn since a moment and up to a day, with no limit of how many (IA-727). ``plain``: none of its matches was called off and none of its lines gives anything back, so
it could be won or lost and nothing else."""


def register_hypotheses(conn: psycopg.Connection[Any], *, at: datetime, code_version: str | None, items: Any, version: str) -> int:
    """Register the pre-registered hypotheses not registered yet (by key); one already registered is never rewritten. Returns how many were new."""
    from fbi.parlaylab.preregistered import definition_sha

    new = 0
    with conn.cursor() as cur:
        for it in items:
            cur.execute(
                "INSERT INTO ai.parlay_lab_hypotheses (key, title, statement, metric, direction, group_filter, baseline_filter, related, definition_sha, "
                "rule_version, registered_at, code_version) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (key) DO NOTHING",
                (it["key"], it["title"], it["statement"], it["metric"], it["direction"], Jsonb(it["group"]), Jsonb(it["baseline"]),
                 Jsonb(it.get("related", [])), definition_sha(it), version, at, code_version))
            new += cur.rowcount
    return new


def load_hypotheses(conn: psycopg.Connection[Any]) -> list[dict[str, Any]]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SELECT id, key, title, statement, metric, direction, group_filter, baseline_filter, related, definition_sha, rule_version, "
                    "registered_at FROM ai.parlay_lab_hypotheses ORDER BY id")
        return list(cur.fetchall())


def load_rows(conn: psycopg.Connection[Any], *, cap: int = MAX_ROWS) -> list[dict[str, Any]]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(ROWS_SQL, {"cap": cap})
        return list(cur.fetchall())


def load_settled(conn: psycopg.Connection[Any], *, since: datetime, until: date) -> list[dict[str, Any]]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(SETTLED_SQL, {"since": since, "until": until})
        return list(cur.fetchall())


def report_exists(conn: psycopg.Connection[Any], *, version: str, day: Any) -> bool:
    with conn.cursor() as cur:
        cur.execute("SELECT 1 FROM ai.parlay_lab_reports WHERE rule_version = %s AND day = %s", (version, day))
        return cur.fetchone() is not None


def write_report(conn: psycopg.Connection[Any], *, version: str, day: Any, at: datetime, payload: dict[str, Any], code_version: str | None) -> bool:
    with conn.cursor() as cur:
        cur.execute("INSERT INTO ai.parlay_lab_reports (rule_version, day, built_at, payload, code_version) VALUES (%s,%s,%s,%s,%s) "
                    "ON CONFLICT (rule_version, day) DO NOTHING", (version, day, at, Jsonb(payload), code_version))
        return cur.rowcount == 1
