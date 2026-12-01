"""What the explanation of a pick is made from, read from the database (``pick-explanation-inputs-v1``): reading only, as of the pick's own
moment.

    the pick        its stored row - the market, the selection, the odds taken, the calibrated figure and the fair probability it was compared
                    with, the houses behind that consensus, its mode and why it did not qualify - exactly as it was when it was chosen
    the plan        ``fbi.chronicle.plan_v2_inputs.load`` for the pick's selection AT THE MOMENT IT WAS CHOSEN (never now): the statistics in
                    force then, the packet known then, the figure and the register of the research up to then
    the reviews     every review of the pick (``ai.pick_reviews``), with the reason it wrote; the explanation keeps only those before kick-off
    the siblings    the same selection as the other model versions of that moment gave it
    the changes     kick-off changes observed after the pick was chosen

It writes nothing and stores nothing; nothing here is shown to a reader or read by a decision.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row

from fbi.chronicle import pick_explanation as pe
from fbi.chronicle import plan_v2
from fbi.chronicle import plan_v2_inputs as inputs

VERSION: Final = "pick-explanation-inputs-v1"

PICK_SQL: Final = """
SELECT p.id, p.fixture_id, p.market_key, p.selection, p.line, p.market_odds, p.created_at, p.data_cutoff_ts, p.p_calibrated,
       p.p_market_fair, p.mode, p.qualification, (p.selection_reason->>'consensus_bookmakers') AS houses, p.model_version_id, p.status,
       f.kickoff_at
  FROM picks.picks p JOIN core.fixtures f ON f.id = p.fixture_id
 WHERE p.id = %(id)s
"""
REVIEWS_SQL: Final = """
SELECT engine, decision, reviewed_at, (output->>'reason') AS reason
  FROM ai.pick_reviews WHERE pick_id = %(id)s AND engine IN ('rules', 'llm', 'combined') ORDER BY reviewed_at, id LIMIT 40
"""
SIBLINGS_SQL: Final = """
SELECT DISTINCT ON (model_version_id) model_version_id, p_calibrated, data_cutoff_ts
  FROM picks.picks
 WHERE fixture_id = %(f)s AND market_key = %(m)s AND selection = %(s)s AND line = %(l)s AND created_at = %(at)s AND id <> %(id)s
   AND p_calibrated IS NOT NULL AND model_version_id IS NOT NULL
 ORDER BY model_version_id, id
"""
CHANGES_SQL: Final = """
SELECT count(*) AS n FROM core.fixture_kickoff_changes WHERE fixture_id = %(f)s AND observed_at > %(at)s
"""


@dataclass(frozen=True, slots=True)
class Loaded:
    pick: pe.PickIn
    plan: plan_v2.Plan
    reviews: tuple[pe.ReviewIn, ...]
    siblings: tuple[pe.SiblingIn, ...]
    kickoff_changes: int
    kickoff: datetime
    notes: dict[str, Any]
    """What the plan was made from and what was missing (``plan_v2_inputs.Loaded.notes``), plus the pick's state."""


def _f(value: Any) -> float | None:
    return None if value is None else float(value)


def pick_of(row: dict[str, Any]) -> pe.PickIn:
    q = row.get("qualification") or {}
    reasons = tuple(str(x) for x in (q.get("reasons") or ()))
    houses = row.get("houses")
    return pe.PickIn(
        pick_id=int(row["id"]), fixture_id=int(row["fixture_id"]), market=str(row["market_key"]), selection=str(row["selection"]),
        line=float(row["line"] or 0), odds=float(row["market_odds"]), decided_at=row["created_at"], data_cutoff=row["data_cutoff_ts"],
        p_calibrated=_f(row["p_calibrated"]), p_fair=_f(row["p_market_fair"]), houses=None if houses is None else int(houses),
        mode=str(row["mode"]), qualified=bool(q.get("qualified")), reasons=reasons)


def load(conn: psycopg.Connection[Any], pick_id: int) -> Loaded | None:
    """The explanation's inputs for one pick, or None for a pick that does not exist."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(PICK_SQL, {"id": pick_id})
        row = cur.fetchone()
        if row is None:
            return None
        pick = pick_of(row)
        cur.execute(REVIEWS_SQL, {"id": pick_id})
        reviews = tuple(pe.ReviewIn(str(r["engine"]), str(r["decision"]), r["reviewed_at"], r["reason"]) for r in cur.fetchall())
        cur.execute(SIBLINGS_SQL, {"f": pick.fixture_id, "m": pick.market, "s": pick.selection, "l": row["line"], "at": pick.decided_at,
                                   "id": pick_id})
        siblings = tuple(pe.SiblingIn(int(r["model_version_id"]), float(r["p_calibrated"]), r["data_cutoff_ts"]) for r in cur.fetchall())
        cur.execute(CHANGES_SQL, {"f": pick.fixture_id, "at": pick.decided_at})
        changes = int((cur.fetchone() or {}).get("n") or 0)
    asked = inputs.Asked(pick.market, pick.selection, pick.line)
    loaded = inputs.load(conn, pick.fixture_id, at=pick.decided_at, focus=inputs.FOCUS_ASKED, asked=asked)
    if loaded is None:
        return None
    plan = plan_v2.build(loaded.input)
    notes = {**loaded.notes, "pick_status": str(row["status"]), "model_version_id": row["model_version_id"], "version": VERSION}
    return Loaded(pick, plan, reviews, siblings, changes, row["kickoff_at"], notes)


def explain(conn: psycopg.Connection[Any], pick_id: int) -> tuple[pe.Explanation, Loaded] | None:
    got = load(conn, pick_id)
    if got is None:
        return None
    return pe.explain(got.pick, got.plan, reviews=got.reviews, siblings=got.siblings, kickoff_changes=got.kickoff_changes,
                      kickoff=got.kickoff), got


__all__ = ["VERSION", "Loaded", "explain", "load", "pick_of"]
