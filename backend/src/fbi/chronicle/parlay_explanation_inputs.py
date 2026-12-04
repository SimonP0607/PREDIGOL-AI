"""What the explanation of a parlay is made from, read from the database (``parlay-explanation-inputs-v1``): reading only.

The parlay as it was stored (``picks.parlays`` and ``picks.parlay_legs``: odds, price moment, lower probabilities, states, settlement) and, for each
leg, the explanation of its pick built as of the pick's own moment (``fbi.chronicle.pick_explanation_inputs``). It writes nothing and stores
nothing; nothing here is shown to a reader or read by a decision.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row

from fbi.chronicle import parlay_explanation as px
from fbi.chronicle import pick_explanation as pe
from fbi.chronicle import pick_explanation_inputs as pick_inputs

VERSION: Final = "parlay-explanation-inputs-v1"

PARLAY_SQL: Final = """
SELECT id, kind, source, rule_version, status, combined_odds, p_all_low, ready_at, settled_at, profit_units
  FROM picks.parlays WHERE id = %(id)s
"""
LEGS_SQL: Final = """
SELECT l.leg_no, l.pick_id, l.fixture_id, f.home_team_id, f.away_team_id, cs.competition_id, l.market_key, l.selection, l.odds, l.price_at,
       l.p_low, l.status
  FROM picks.parlay_legs l
  JOIN core.fixtures f ON f.id = l.fixture_id
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
 WHERE l.parlay_id = %(id)s ORDER BY l.leg_no
"""


@dataclass(frozen=True, slots=True)
class Loaded:
    parlay: px.ParlayIn
    picks: dict[int, pe.Explanation]
    """The explanation of each leg's pick, by leg number."""
    notes: dict[str, Any]


def load(conn: psycopg.Connection[Any], parlay_id: int) -> Loaded | None:
    """The explanation's inputs for one parlay, or None for a parlay that does not exist."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(PARLAY_SQL, {"id": parlay_id})
        head = cur.fetchone()
        if head is None:
            return None
        cur.execute(LEGS_SQL, {"id": parlay_id})
        rows = cur.fetchall()
    legs: list[px.LegIn] = []
    picks: dict[int, pe.Explanation] = {}
    for r in rows:
        got = pick_inputs.explain(conn, int(r["pick_id"]))
        explanation = None if got is None else got[0]
        qualified = False if got is None else got[1].pick.qualified
        if explanation is not None:
            picks[int(r["leg_no"])] = explanation
        legs.append(px.LegIn(
            leg_no=int(r["leg_no"]), fixture_id=int(r["fixture_id"]), home_team_id=int(r["home_team_id"]), away_team_id=int(r["away_team_id"]),
            competition_id=int(r["competition_id"]), odds=float(r["odds"]), p_low=float(r["p_low"]), price_at=r["price_at"], status=str(r["status"]),
            verdict=None if explanation is None else explanation.verdict, qualified=qualified,
            conflicts=() if explanation is None else explanation.conflicts,
            why=None if explanation is None else pe.why_short_of(explanation.as_json())))
    parlay = px.ParlayIn(
        parlay_id=int(head["id"]), source=str(head["source"]), combined_odds=float(head["combined_odds"]), p_all_low=float(head["p_all_low"]),
        ready_at=head["ready_at"], legs=tuple(legs), settled_at=head["settled_at"],
        profit_units=None if head["profit_units"] is None else float(head["profit_units"]))
    return Loaded(parlay, picks, {"version": VERSION, "kind": head["kind"], "rule_version": head["rule_version"], "status": str(head["status"])})


def explain(conn: psycopg.Connection[Any], parlay_id: int) -> tuple[px.Explanation, Loaded] | None:
    got = load(conn, parlay_id)
    return None if got is None else (px.explain(got.parlay), got)


__all__ = ["VERSION", "Loaded", "explain", "load"]
