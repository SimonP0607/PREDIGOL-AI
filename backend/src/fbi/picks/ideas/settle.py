"""How each pick ended (IA-635; step 7 of the owner's seventh axis): by the settlement rules of every other pick, and with what the houses gave it at the close.

It is the raw material of the forward measurement: what was said against what happened, and the price taken against the closing one - the earliest sign that a pick
knew something. Every pick counts, stood or withdrawn, won or lost. A result the provider corrects is a later row; the last one stands.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from fbi.market import closing_value
from fbi.market.closing_reference import closing_probabilities
from fbi.picks.product_settlement import settle_single

WINDOW: Final = timedelta(days=5)
"""How far back a pick without a result is looked for: a match with none after 72 hours is void (``settlement.VOID_AFTER``)."""
CORRECTED_FOR: Final = timedelta(days=2)
"""How long a result already kept is compared with the one of now."""

OPEN_SQL: Final = """
SELECT p.id, p.fixture_id, p.market_key, p.selection, p.line, p.odds, p.kickoff_at AS taken_kickoff,
       f.status_short, r.reg_goals_home, r.reg_goals_away, r.et_goals_home, r.et_goals_away, r.ft_goals_home, r.ft_goals_away,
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
INSERT_SQL: Final = """
INSERT INTO intel.idea_pick_results (pick_id, status, profit_units, basis, closing_fair, closing_at, detail, settled_at)
VALUES (%(pick)s, %(status)s, %(profit)s, %(basis)s, %(fair)s, %(closing_at)s, %(detail)s, %(at)s)
ON CONFLICT ON CONSTRAINT idea_pick_results_once DO NOTHING
"""


def settle_pass(conn: psycopg.Connection[Any], *, at: datetime) -> int:
    """Settles the picks whose match is over; how many rows it wrote."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(OPEN_SQL, {"at": at, "since": at - WINDOW, "recent": at - CORRECTED_FOR})
        rows = cur.fetchall()
    done = [(r, s) for r in rows if (s := settle_single(r, Decimal(r["odds"]), at=at)).is_final and s.profit_units is not None
            and (r["had"], None if r["had"] is None else Decimal(r["had_profit"])) != (str(s.status), s.profit_units)]
    if not done:
        return 0
    keys = {int(r["id"]): (int(r["fixture_id"]), str(r["market_key"]), str(r["selection"]), Decimal(r["line"])) for r, _ in done}
    closes = closing_probabilities(conn, list(keys.values()))
    for r, s in done:
        close = closes.get(keys[int(r["id"])])
        fair = None if close is None or not 0 < close.p_fair < 1 else close.p_fair
        detail = {} if close is None or fair is None else {**close.evidence(), "clv": round(closing_value.clv(float(r["odds"]), fair), 6)}
        conn.execute(INSERT_SQL, {"pick": r["id"], "status": str(s.status), "profit": s.profit_units, "basis": s.basis, "fair": None if fair is None else round(fair, 6),
                                  "closing_at": None if close is None else close.as_of, "detail": Jsonb(detail), "at": at})
    return len(done)
