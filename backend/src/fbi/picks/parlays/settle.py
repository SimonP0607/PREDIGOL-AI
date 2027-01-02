"""How the parlays of the readings ended (IA-726): by the rules every other pick is settled with, a row each time one of its selections is decided.

One selection that fails loses the parlay at once, and the others go on being settled: how many were missing is what is learnt from it. A selection given back leaves the parlay with the ones
that are left, at their own odds; of two things of one match, both are given back. Each selection keeps what the houses gave it at the close: the earliest sign of whether it was well chosen.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
from decimal import Decimal
from itertools import groupby
from math import prod
from typing import Any, Final, Literal

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from fbi.market import closing_value
from fbi.picks.ideas.settle import closes_of
from fbi.picks.parlays.build import CENT
from fbi.picks.product_settlement import settle_single

WINDOW: Final = timedelta(days=7)
"""How long after its last match a parlay is looked at: a match without a result after 72 hours is void, and a result the provider corrects is a later row."""
Outcome = Literal["open", "won", "lost", "void", "partial_void"]
BACK: Final = ("push", "void")
LOST: Final = ("loss", "half_loss")

OPEN_SQL: Final = """
SELECT g.id, g.kind, g.odds AS total, l.leg_no, l.fixture_id, l.market_key, l.selection, l.line, l.odds, l.kickoff_at AS taken_kickoff,
       f.status_short, r.reg_goals_home, r.reg_goals_away, r.et_goals_home, r.et_goals_away, r.ft_goals_home, r.ft_goals_away, last.status AS had, last.legs AS had_legs
  FROM intel.given_parlays g
  JOIN intel.given_parlay_legs l ON l.parlay_id = g.id
  JOIN core.fixtures f ON f.id = l.fixture_id
  LEFT JOIN core.fixture_results r ON r.fixture_id = f.id
  LEFT JOIN LATERAL (SELECT x.status, x.legs FROM intel.given_parlay_results x WHERE x.parlay_id = g.id ORDER BY x.settled_at DESC, x.id DESC LIMIT 1) last ON true
 WHERE g.first_kickoff_at < %(at)s AND g.last_kickoff_at >= %(since)s
 ORDER BY g.id, l.leg_no
"""
INSERT_SQL: Final = """
INSERT INTO intel.given_parlay_results (parlay_id, status, profit_units, legs, settled_at) VALUES (%(parlay)s, %(status)s, %(profit)s, %(legs)s, %(at)s)
"""


def outcome(legs: Sequence[tuple[str, Decimal]], *, total: Decimal, one_match: bool) -> tuple[Outcome, Decimal | None]:
    """How a parlay stands by how its selections do - (status, odds) - and what a unit on it left; None while it can still be won. Pure."""
    states = [s for s, _ in legs]
    if any(s in LOST for s in states):
        return "lost", Decimal(-1)
    if "pending" in states:
        return "open", None
    back = [s for s in states if s in BACK]
    if not back:
        return "won", total - 1
    left = [o for s, o in legs if s not in BACK]
    if one_match or not left:
        return "void", Decimal(0)
    return "partial_void", (prod(left, start=Decimal(1)) - 1).quantize(CENT)


def _legs(rows: Sequence[Mapping[str, Any]], *, at: datetime) -> list[dict[str, Any]]:
    """How each selection stands, with what was kept of its close."""
    had = {int(x["no"]): x for x in rows[0]["had_legs"] or ()}
    out = []
    for r in rows:
        found = settle_single(dict(r), Decimal(r["odds"]), at=at)
        out.append({"no": int(r["leg_no"]), "status": str(found.status), "basis": found.basis, **{k: v for k, v in had.get(int(r["leg_no"]), {}).items() if k in ("close", "clv")}})
    return out


def settle_pass(conn: psycopg.Connection[Any], *, at: datetime) -> int:
    """Looks at every parlay with a match already begun; how many rows it wrote."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(OPEN_SQL, {"at": at, "since": at - WINDOW})
        rows = cur.fetchall()
    wrote = 0
    for parlay, group in groupby(rows, key=lambda r: int(r["id"])):
        of = list(group)
        legs = _legs(of, at=at)
        status, profit = outcome([(str(x["status"]), Decimal(r["odds"])) for x, r in zip(legs, of, strict=True)], total=Decimal(of[0]["total"]), one_match=of[0]["kind"] == "del_partido")
        before = [(int(x["no"]), str(x["status"])) for x in of[0]["had_legs"] or ()]
        if (status, [(x["no"], x["status"]) for x in legs]) == (of[0]["had"], before) or (not before and all(x["status"] == "pending" for x in legs)):
            continue
        fresh = {(int(r["fixture_id"]), str(r["market_key"]), str(r["selection"]), Decimal(r["line"])): (x, r) for x, r in zip(legs, of, strict=True)
                 if x["status"] != "pending" and "close" not in x}
        for key, close in closes_of(conn, list(fresh)).items():
            if 0 < close.p_fair < 1:
                x, r = fresh[key]
                x.update(close=round(close.p_fair, 6), clv=round(closing_value.clv(float(r["odds"]), close.p_fair), 6))
        conn.execute(INSERT_SQL, {"parlay": parlay, "status": status, "profit": profit, "legs": Jsonb(legs), "at": at})
        wrote += 1
    return wrote


__all__ = ["Outcome", "outcome", "settle_pass"]
