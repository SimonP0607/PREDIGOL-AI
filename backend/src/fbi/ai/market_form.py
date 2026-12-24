"""IA-538 (the owner, 23-dic-2026, of the paragraph of the markets to watch: «la idea es más específicamente a la liga»): the packet's
``market_form`` block - WHAT IS USUAL IN THE COMPETITION OF THE MATCH, in a market's own terms.

``league`` - of the matches of this competition (any of its seasons) that were played in the ``DAYS`` days before the kick-off and
whose result is known: how many there are (``n``), how many had more than 2.5 goals (``over_2_5``) and in how many both sides scored
(``btts``). Goals at 90 minutes, as those markets settle and as the dossier counts each side's last matches
(``fbi.intel.dossier.team_profile``). A year and not the season: in August a season is a handful of matches, and a competition
changes little from one to the next.

WHY. The chronicle told what the two sides' last ten matches have in common next to what such matches went on to be in every
competition PrediGol follows, and compared it with «un partido cualquiera». Most of that distance was the competition itself: two sides
with seven of ten matches over 2.5 goals play, nearly always, in a league where most matches are. Counted on 23-dic-2026 over the
matches since July 2024, in competitions where 55 to 60 matches of a hundred have more than 2.5 goals, the matches whose two sides came
like that had them 62 times of a hundred, and all the matches of those competitions 57: five more, not the ten the first count read as.
So the count is told against what is usual in the match's own competition (``level``), never against all of football.

``level`` - the band of five of a hundred a competition is in for a market (``BAND``), from the share of its matches of the year that
went that way: what ``fbi.api.services.market_patterns`` counts its matches by. The levels below ``LOWEST`` are one band and so are the
ones from ``HIGHEST``: few competitions are that far out, and a band of a handful of them is no count.

A block ONLY CODE READS (``fbi.ai.views.CODE_BLOCKS``), like ``table_form``: no model is given it and it is no fact of the structured
reading; the chronicle's story reads it for a paragraph the code writes (``fbi.api.services.story.market_facts``). It describes what
has happened: no probability, no price, no pick. The packet's version is what it was: a packet with no such block reads as before, and
the paragraph is not written until the packet is built again. Pure but for ``LEAGUE_SQL``, which the packet's builder runs."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row

VERSION: Final = "market-form-v1"
DAYS: Final = 365
"""The days before kick-off whose matches say what is usual in a competition."""
MIN_MATCHES: Final = 50
"""The matches a competition needs for what is usual in it to be told: fewer are a cup's first rounds, not a competition's habit."""
BAND: Final = 5
LOWEST: Final = 35
HIGHEST: Final = 65
LEVELS: Final = tuple(range(LOWEST, HIGHEST + BAND, BAND))
"""The levels there are: 35 (under 40 matches of a hundred), 40, 45, 50, 55, 60 and 65 (65 or more)."""
COUNTS: Final = ("over_2_5", "btts")

LEAGUE_SQL: Final = """
SELECT count(*) AS n, count(*) FILTER (WHERE gh + ga > 2) AS over_2_5, count(*) FILTER (WHERE gh > 0 AND ga > 0) AS btts
  FROM (SELECT COALESCE(r.reg_goals_home, r.goals_home) AS gh, COALESCE(r.reg_goals_away, r.goals_away) AS ga
          FROM core.fixtures f
          JOIN core.fixture_results r ON r.fixture_id = f.id AND r.settled_at <= %(at)s
          JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
         WHERE cs.competition_id = %(competition)s AND f.status_group = 'finished'
           AND f.kickoff_at < %(kickoff)s AND f.kickoff_at >= %(kickoff)s - make_interval(days => %(days)s)) x
 WHERE gh IS NOT NULL AND ga IS NOT NULL
"""
"""The matches of a competition played in the ``days`` before a kick-off whose result was known at ``at``, at 90 minutes."""


def level(yes: Any, n: Any) -> int | None:
    """The band a competition is in for a market: of a hundred of its matches, how many went that way, in fives - 57 of a hundred is
    55. None when the count is not one, or is of fewer than ``MIN_MATCHES`` matches. Pure, in whole numbers."""
    if isinstance(yes, bool) or isinstance(n, bool) or not isinstance(yes, int) or not isinstance(n, int) or n < MIN_MATCHES \
            or not 0 <= yes <= n:
        return None
    return min(HIGHEST, max(LOWEST, (100 * yes // n) // BAND * BAND))


def block(conn: psycopg.Connection[Any], *, competition_id: int, kickoff: datetime, at: datetime) -> dict[str, Any]:
    """The block of a match: what its competition's matches of the last year were, as counted at ``at``."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(LEAGUE_SQL, {"competition": competition_id, "kickoff": kickoff, "at": at, "days": DAYS})
        row = cur.fetchone() or {}
    return {"v": VERSION, "days": DAYS, "league": {"n": int(row.get("n") or 0), **{key: int(row.get(key) or 0) for key in COUNTS}}}
