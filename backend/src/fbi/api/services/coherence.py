"""The battery of contradictions of one day (IA-273, second audit C-20), for the Admin Console. Reading only.

What every module showed or could show that day (Bogotá): the picks of the day's matches (qualified or published: what a reader may be
shown; shadow: the owner's evaluation) and the legs of the parlays of the day (daily and multi-day; ``qualified`` for readers,
``evaluation`` for the owner). ``fbi.picks.coherence.battery`` lists every pair of selections of one match that cannot both win. The audit's
acceptance: 0 contradictions at the reader level seven days in a row.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any, Final

from fbi.api.repositories import Conn, fetch_all
from fbi.picks.coherence import Shown, battery
from fbi.picks.daily import DAY_TZ, product_day

VERSION: Final = "coherence-read-v1"

PICKS_SQL: Final = """
SELECT DISTINCT ON (p.fixture_id, p.market_key, p.selection, p.line, x.reader)
       p.id, p.fixture_id, p.market_key, p.selection, p.line, x.reader
  FROM picks.picks p JOIN core.fixtures f ON f.id = p.fixture_id
 CROSS JOIN LATERAL (SELECT (p.status IN ('qualified', 'published') OR p.published_at IS NOT NULL) AS reader) x
 WHERE f.kickoff_at >= %(start)s AND f.kickoff_at < %(end)s
 ORDER BY p.fixture_id, p.market_key, p.selection, p.line, x.reader, p.id DESC
"""
"""One row per selection and level. A settled pick counts for readers only when it was published (``published_at``): once settled, the
table no longer says it was qualified."""
LEGS_SQL: Final = """
SELECT l.parlay_id, l.leg_no, l.fixture_id, l.market_key, l.selection, l.line, p.kind, p.source
  FROM picks.parlays p JOIN picks.parlay_legs l ON l.parlay_id = p.id
 WHERE p.day = %(day)s AND p.status <> 'BUILDING'
"""


def shown_of(picks: list[dict[str, Any]], legs: list[dict[str, Any]]) -> list[Shown]:
    out = [Shown("picks", "reader" if r["reader"] else "owner", int(r["fixture_id"]), str(r["market_key"]),
                 str(r["selection"]), Decimal(r["line"]), f"pick:{r['id']}") for r in picks]
    out += [Shown(f"parlay_{r['kind']}", "reader" if r["source"] == "qualified" else "owner", int(r["fixture_id"]), str(r["market_key"]),
                  str(r["selection"]), Decimal(r["line"]), f"parlay:{r['parlay_id']}#{r['leg_no']}") for r in legs]
    # what a reader may see the owner sees too: the owner's level holds both
    return out + [Shown(s.module, "owner", s.fixture_id, s.market_key, s.selection, s.line, s.ref) for s in out if s.level == "reader"]


def day_report(conn: Conn, *, day: date | None = None, at: datetime | None = None, limit: int = 100) -> dict[str, Any]:
    """The battery of a Bogotá day (today by default)."""
    the_day = day or product_day(at or datetime.now(DAY_TZ))
    start = datetime.combine(the_day, time.min, tzinfo=DAY_TZ)
    picks = fetch_all(conn, PICKS_SQL, {"start": start, "end": start + timedelta(days=1)})
    legs = fetch_all(conn, LEGS_SQL, {"day": the_day})
    return {"read_version": VERSION, "day": the_day.isoformat(), **battery(shown_of(picks, legs)).as_json(limit)}


__all__ = ["VERSION", "day_report", "shown_of"]
