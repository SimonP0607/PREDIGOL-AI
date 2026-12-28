"""How each pick ended (IA-635; step 7 of the owner's seventh axis): by the settlement rules of every other pick, and with what the houses gave it at the close.

It is the raw material of the forward measurement: what was said against what happened, and the price taken against the closing one - the earliest sign that a pick
knew something. Every pick counts, stood or withdrawn, won or lost. A result the provider corrects is a later row; the last one stands.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from fbi.market import closing_value, in_force
from fbi.market.closing_reference import Close, Key, closing_probabilities
from fbi.market.eligibility import CORE
from fbi.picks.ideas.prices import bets_of
from fbi.picks.product_settlement import settle_single

WINDOW: Final = timedelta(days=5)
"""How far back a pick without a result is looked for: a match with none after 72 hours is void (``settlement.VOID_AFTER``)."""
CORRECTED_FOR: Final = timedelta(days=2)
"""How long a result already kept is compared with the one of now."""

OPEN_SQL: Final = """
SELECT p.id, p.fixture_id, p.market_key AS unit, p.selection, p.line, p.odds, p.kickoff_at AS taken_kickoff,
       CASE WHEN p.market_key = ANY(%(core)s) THEN p.market_key ELSE p.content->'pick'->>'key' END AS market_key,
       f.status_short, r.reg_goals_home, r.reg_goals_away, r.et_goals_home, r.et_goals_away, r.ft_goals_home, r.ft_goals_away,
       CASE WHEN p.market_key <> ALL(%(core)s) THEN (SELECT to_jsonb(o.*) FROM market.fixture_outcomes o WHERE o.fixture_id = p.fixture_id) END AS outcome,
       last.status AS had, last.profit_units AS had_profit
  FROM intel.idea_picks p
  JOIN core.fixtures f ON f.id = p.fixture_id
  LEFT JOIN core.fixture_results r ON r.fixture_id = f.id
  LEFT JOIN LATERAL (SELECT x.status, x.profit_units, x.settled_at FROM intel.idea_pick_results x WHERE x.pick_id = p.id
                      ORDER BY x.settled_at DESC, x.id DESC LIMIT 1) last ON true
 WHERE p.kickoff_at < %(at)s AND p.kickoff_at >= %(since)s
   AND (last.status IS NULL OR p.kickoff_at >= %(recent)s)
 ORDER BY p.kickoff_at, p.id
"""
"""A market that is not one of the five is settled by the rule of its stable key («corners_over_under.FT.match»; ``fbi.picks.rule_settlement``), on the figures of the
view: a count nobody has waits, and is void three days after."""
INSERT_SQL: Final = """
INSERT INTO intel.idea_pick_results (pick_id, status, profit_units, basis, closing_fair, closing_at, detail, settled_at)
VALUES (%(pick)s, %(status)s, %(profit)s, %(basis)s, %(fair)s, %(closing_at)s, %(detail)s, %(at)s)
ON CONFLICT ON CONSTRAINT idea_pick_results_once DO NOTHING
"""


def closes_of(conn: psycopg.Connection[Any], keys: Sequence[Key]) -> dict[Key, Close]:
    """What the houses gave each selection at the close, without their margin. The five markets of the pipeline have it kept; of a corner, a card or a shot it is read
    from the last prices before the match, the ones that stay in force once it has started - of one house, when it is the only one."""
    out = closing_probabilities(conn, [k for k in keys if k[1] in CORE])
    for fid in sorted({k[0] for k in keys if k[1] not in CORE}):
        found = in_force.book(conn, fid)
        quotes = [] if found is None else in_force.unify(found.quotes)
        for key in (k for k in keys if k[0] == fid and k[1] not in CORE):
            bets = bets_of(key[1])
            fair = in_force.implied([q for q in quotes if q.bet_id in bets and q.period == "FT"]).get((key[2], key[3]))
            if fair is not None and found is not None:
                last = found.in_force.checked_at or fair[2]
                out[key] = Close(fair[0], None, last, int((found.kickoff_at - last).total_seconds() // 60))
    return out


def settle_pass(conn: psycopg.Connection[Any], *, at: datetime) -> int:
    """Settles the picks whose match is over; how many rows it wrote."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(OPEN_SQL, {"at": at, "since": at - WINDOW, "recent": at - CORRECTED_FOR, "core": sorted(CORE)})
        rows = cur.fetchall()
    done = [(r, s) for r in rows if (s := settle_single(r, Decimal(r["odds"]), at=at)).is_final and s.profit_units is not None
            and (r["had"], None if r["had"] is None else Decimal(r["had_profit"])) != (str(s.status), s.profit_units)]
    if not done:
        return 0
    keys = {int(r["id"]): (int(r["fixture_id"]), str(r["unit"]), str(r["selection"]), Decimal(r["line"])) for r, _ in done}
    closes = closes_of(conn, list(keys.values()))
    for r, s in done:
        close = closes.get(keys[int(r["id"])])
        fair = None if close is None or not 0 < close.p_fair < 1 else close.p_fair
        detail = {} if close is None or fair is None else {**close.evidence(), "clv": round(closing_value.clv(float(r["odds"]), fair), 6)}
        conn.execute(INSERT_SQL, {"pick": r["id"], "status": str(s.status), "profit": s.profit_units, "basis": s.basis, "fair": None if fair is None else round(fair, 6),
                                  "closing_at": None if close is None else close.as_of, "detail": Jsonb(detail), "at": at})
    return len(done)
