"""The matches whose hour their league has not said yet (UX-582).

A calendar is written before a league shares a round out: until then all of its matches are on one day at one hour, with the state of any other. On 28 Dec 2026, 38 of
the 85 rounds from the 22nd to the 25th of January were like that - the ten matches of the first one of the Liga BetPlay at four in the afternoon of the 23rd -, and the
page, the phone's calendar and the picture of a match gave that hour as good. One rule for all of them and for the Telegram bot:

* more than a week ahead: nearer than that, a league has said its days and its hours;
* a whole round of four matches or more, all of it at one and the same moment;
* unless its rounds are played like that: where most of the season's played ones began at once (England's National League), it is the real hour.

A match the provider itself says has no hour yet (``TBD``) says so by its state, and is not looked for here."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Final

import psycopg

from fbi.core import match_state

NEAR: Final = timedelta(days=7)
LEAST: Final = 4
"""The matches of the smallest round that says something: two or three at one hour are not a pattern."""
OFF: Final = sorted(match_state.POSTPONED | match_state.CANCELLED)

UNSAID_SQL: Final = """
WITH seasons AS (
    SELECT DISTINCT competition_season_id AS id FROM core.fixtures
     WHERE kickoff_at > %(far)s AND round IS NOT NULL AND (%(season)s::bigint IS NULL OR competition_season_id = %(season)s::bigint)
), rounds AS (
    SELECT f.competition_season_id AS season, f.round, min(f.kickoff_at) AS first, max(f.kickoff_at) AS last
      FROM core.fixtures f JOIN seasons s ON s.id = f.competition_season_id
     WHERE f.round IS NOT NULL AND NOT f.status_short = ANY(%(off)s)
     GROUP BY 1, 2 HAVING count(*) >= %(least)s
), together AS (
    SELECT season FROM rounds WHERE last < %(at)s GROUP BY 1 HAVING count(*) FILTER (WHERE first = last) * 2 > count(*)
)
SELECT f.id FROM rounds r JOIN core.fixtures f ON f.competition_season_id = r.season AND f.round = r.round
 WHERE r.first = r.last AND r.first > %(far)s AND NOT f.status_short = ANY(%(off)s) AND NOT EXISTS (SELECT 1 FROM together t WHERE t.season = r.season)
 ORDER BY 1
"""


def read(conn: psycopg.Connection[Any], at: datetime, *, season: int | None = None) -> list[int]:
    """Their ids, in order: of every competition, or of one of its seasons (``core.competition_seasons``)."""
    return [int(r[0]) for r in conn.execute(UNSAID_SQL, {"at": at, "far": at + NEAR, "least": LEAST, "off": OFF, "season": season}).fetchall()]
