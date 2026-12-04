"""«Por qué estas dos»: the explanations kept of PrediGol's parlays (IA-259), read for the Admin Console (IA-271, second audit C-22).

``ai.parlay_explanations`` is written by the worker (``FBI_PARLAY_EXPLANATIONS``, shadow) the first time a parlay is ready and before its
first match: one row per parlay, never rewritten - the verdict, «one in N», the checks that failed and the ones not measured, each leg and the
explanation of the combination (``parlay-explanation-v1``: nine checks, the effect of removing each leg, the joint risk with the dependence
measured or «sin medir»). This service only reads it: the list (counts by verdict, the newest rows) and one parlay's row exactly as kept.
Nothing is recomputed. No reader sees it: a reader's route is a later step, with the owner's word. A table the database does not have yet
answers «sin dato».
"""

from __future__ import annotations

from typing import Any, Final

from fbi.api.problem import ApiError
from fbi.api.repositories import Conn, fetch_all, fetch_one

VERSION: Final = "parlay-explanations-read-v1"
EXISTS_SQL: Final = "SELECT to_regclass('ai.parlay_explanations') IS NOT NULL AS ok"
COUNT_SQL: Final = """
SELECT count(*)::int AS stored, min(built_at) AS oldest_built_at, max(built_at) AS newest_built_at FROM ai.parlay_explanations
"""
BY_VERDICT_SQL: Final = "SELECT verdict, count(*)::int AS n FROM ai.parlay_explanations GROUP BY verdict ORDER BY verdict"
ITEMS_SQL: Final = """
SELECT e.parlay_id, e.kind, e.source, e.built_at, e.first_kickoff_at, e.verdict, e.n_legs, e.one_in, e.failed, e.unmeasured
  FROM ai.parlay_explanations e
 WHERE (%(verdict)s::text IS NULL OR e.verdict = %(verdict)s) AND (%(cursor)s::bigint IS NULL OR e.parlay_id < %(cursor)s)
 ORDER BY e.parlay_id DESC LIMIT %(n)s
"""
DETAIL_SQL: Final = """
SELECT e.parlay_id, e.kind, e.source, e.ready_at, e.built_at, e.first_kickoff_at, e.version, e.verdict, e.n_legs, e.one_in, e.failed,
       e.unmeasured, e.legs, e.explanation, e.notes, e.code_version
  FROM ai.parlay_explanations e WHERE e.parlay_id = %(id)s
"""


def _there(conn: Conn) -> bool:
    row = fetch_one(conn, EXISTS_SQL)
    return bool(row and row["ok"])


def listing(conn: Conn, *, verdict: str | None, cursor: int | None, limit: int) -> dict[str, Any]:
    """Counts of everything kept and the newest ``limit`` rows; ``next_cursor`` is the last parlay id when there may be more."""
    if not _there(conn):
        return {"version": VERSION, "available": False, "no_data": "sin dato", "reason": "tabla_inexistente", "totals": None, "items": [],
                "next_cursor": None}
    totals = fetch_one(conn, COUNT_SQL) or {}
    by_verdict = {str(r["verdict"]): int(r["n"]) for r in fetch_all(conn, BY_VERDICT_SQL)}
    items = fetch_all(conn, ITEMS_SQL, {"verdict": verdict, "cursor": cursor, "n": limit + 1})
    more = len(items) > limit
    items = items[:limit]
    stored = int(totals.get("stored") or 0)
    return {"version": VERSION, "available": True, "no_data": None if stored else "sin dato",
            "reason": None if stored else "aun_no_se_guarda_ninguna",
            "totals": {"stored": stored, "by_verdict": by_verdict, "oldest_built_at": totals.get("oldest_built_at"),
                       "newest_built_at": totals.get("newest_built_at")},
            "items": items, "next_cursor": items[-1]["parlay_id"] if more and items else None}


def detail(conn: Conn, parlay_id: int) -> dict[str, Any]:
    """One parlay's explanation exactly as it was kept before its first match - «Por qué estas dos»."""
    if not _there(conn):
        raise ApiError(404, "not_found", "parlay explanations are not kept yet")
    row = fetch_one(conn, DETAIL_SQL, {"id": parlay_id})
    if row is None:
        raise ApiError(404, "not_found", "no explanation was kept for this parlay")
    return {**row, "read_version": VERSION, "kept_before_first_match": row["built_at"] < row["first_kickoff_at"]}


__all__ = ["VERSION", "detail", "listing"]
