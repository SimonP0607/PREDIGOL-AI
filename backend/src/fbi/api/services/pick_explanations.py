"""The explanations kept when a pick was first seen (IA-254), read for the Admin Console (IA-255). Reading only.

``ai.pick_explanations`` is written by the worker's ``pick_explanations`` job (born OFF): one row per pick, built BEFORE the match, never
rewritten. This service only reads it: the list (counts by verdict and by whether the evidence of that moment could be rebuilt, and the
newest rows) and one pick's full row (the six-part explanation of IA-251 and the basic chronicle of IA-252 in both languages, exactly
as kept). Nothing is recomputed here: what is shown is what was written then. A table the database does not have yet leaves the answer
«sin datos»; nothing else fails.
"""

from __future__ import annotations

from typing import Any, Final, Literal

from fbi.api.problem import ApiError
from fbi.api.repositories import Conn, fetch_all, fetch_one

VERSION: Final = "pick-explanations-read-v1"
Verdict = Literal["explicable", "en_conflicto", "sin_respaldo"]
EXISTS_SQL: Final = "SELECT to_regclass('ai.pick_explanations') IS NOT NULL AS ok"
TOTALS_SQL: Final = """
SELECT count(*)::int AS stored, count(*) FILTER (WHERE rebuildable)::int AS rebuildable,
       count(*) FILTER (WHERE verdict = 'explicable')::int AS explicable,
       count(*) FILTER (WHERE verdict = 'en_conflicto')::int AS en_conflicto,
       count(*) FILTER (WHERE verdict = 'sin_respaldo')::int AS sin_respaldo,
       min(built_at) AS oldest_built_at, max(built_at) AS newest_built_at
  FROM ai.pick_explanations
"""
ITEMS_SQL: Final = """
SELECT e.pick_id, e.fixture_id, th.name AS home, ta.name AS away, e.kickoff_at, p.market_key, p.selection, p.line::float8 AS line,
       p.market_odds::float8 AS odds, e.decided_at, e.built_at, e.verdict, e.conflicts, e.rebuildable, r.result_status AS result
  FROM ai.pick_explanations e
  JOIN picks.picks p ON p.id = e.pick_id
  JOIN core.fixtures f ON f.id = e.fixture_id
  JOIN core.teams th ON th.id = f.home_team_id JOIN core.teams ta ON ta.id = f.away_team_id
  LEFT JOIN picks.pick_results r ON r.pick_id = e.pick_id
 WHERE (%(verdict)s::text IS NULL OR e.verdict = %(verdict)s)
   AND (%(rebuildable)s::boolean IS NULL OR e.rebuildable = %(rebuildable)s)
   AND (%(cursor)s::bigint IS NULL OR e.pick_id < %(cursor)s)
 ORDER BY e.pick_id DESC LIMIT %(n)s
"""
DETAIL_SQL: Final = """
SELECT e.pick_id, e.fixture_id, th.name AS home, ta.name AS away, e.kickoff_at, p.market_key, p.selection, p.line::float8 AS line,
       p.market_odds::float8 AS odds, e.decided_at, e.built_at, e.version, e.basic_version, e.plan_hash, e.verdict, e.conflicts,
       e.rebuildable, e.explanation, e.basic, e.notes, e.code_version, r.result_status AS result
  FROM ai.pick_explanations e
  JOIN picks.picks p ON p.id = e.pick_id
  JOIN core.fixtures f ON f.id = e.fixture_id
  JOIN core.teams th ON th.id = f.home_team_id JOIN core.teams ta ON ta.id = f.away_team_id
  LEFT JOIN picks.pick_results r ON r.pick_id = e.pick_id
 WHERE e.pick_id = %(id)s
"""


def _there(conn: Conn) -> bool:
    row = fetch_one(conn, EXISTS_SQL)
    return bool(row and row["ok"])


def listing(conn: Conn, *, verdict: Verdict | None, rebuildable: bool | None, cursor: int | None, limit: int) -> dict[str, Any]:
    """Counts of everything kept and the newest ``limit`` rows (filtered); ``next_cursor`` is the last pick id when there may be more."""
    if not _there(conn):
        return {"version": VERSION, "available": False, "no_data": "sin dato", "reason": "tabla_inexistente", "totals": None, "items": [],
                "next_cursor": None}
    totals = fetch_one(conn, TOTALS_SQL) or {}
    items = fetch_all(conn, ITEMS_SQL, {"verdict": verdict, "rebuildable": rebuildable, "cursor": cursor, "n": limit + 1})
    more = len(items) > limit
    items = items[:limit]
    stored = int(totals.get("stored") or 0)
    return {
        "version": VERSION, "available": True, "no_data": None if stored else "sin dato",
        "reason": None if stored else "aun_no_se_guarda_ninguna",
        "totals": {"stored": stored, "rebuildable": int(totals.get("rebuildable") or 0),
                   "not_rebuildable": stored - int(totals.get("rebuildable") or 0),
                   "by_verdict": {k: int(totals.get(k) or 0) for k in ("explicable", "en_conflicto", "sin_respaldo")},
                   "oldest_built_at": totals.get("oldest_built_at"), "newest_built_at": totals.get("newest_built_at")},
        "items": items, "next_cursor": items[-1]["pick_id"] if more and items else None,
    }


def detail(conn: Conn, pick_id: int) -> dict[str, Any]:
    """One pick's row as it was written before its match: the six-part explanation and the basic chronicle in both languages."""
    if not _there(conn):
        raise ApiError(404, "not_found", "explanations are not kept yet")
    row = fetch_one(conn, DETAIL_SQL, {"id": pick_id})
    if row is None:
        raise ApiError(404, "not_found", "no explanation was kept for this pick")
    return {"version": VERSION, "kept_before_kickoff": row["built_at"] < row["kickoff_at"], **row}
