"""IA-590 (the owner's review of 26-dic-2026: «que no se te salte nada»; «Mercados a mirar» only told goals): the packet's ``count_form`` block - THE
CORNERS, THE CARDS, THE SHOTS AND THE GOALS OF THE FIRST HALF of each side's last matches, against what is usual in the match's competition.

``counts`` - for each of ``COUNTS`` that the competition gives:

  ``line``    the half line the matches of the competition fall on either side of most evenly (``central``): 9.5 corners in most leagues, 8.5 or 10.5 in
              others; 4.5 cards in half of them and from 2.5 to 6.5 in the rest. One line for all of football would tell the league and not the two sides,
              which is what the count of goals taught (``fbi.ai.market_form``).
  ``league``  the matches of this competition of the ``DAYS`` days before the kick-off whose count is known (``n``) and those over the line (``over``).
  ``home``, ``away``   the side's last ``N`` matches with that count, of any competition: how many (``n``), how many went over the line (``over``),
              what they add up to (``total``) and whether they are its last ones, none left out for want of the count (``last``).

The count of a match is of the two sides together, as its market is: the corners, the shots, the cards (a yellow is one and a red is one more, as
the houses' lines count them) and the goals before half-time. A match known to have gone to extra time has only the last of them: the provider's
figures are of the 120 minutes, and those markets end at 90. A competition with fewer than ``MIN_MATCHES`` of them has no line, and no such count here.

``way`` says when two sides point the same way, the owner's rule of 23-dic-2026 (seven of ten, or three) with one thing more: both have to stand
``APART`` of a hundred from what is usual there. In a league where 64 matches of a hundred have one goal at most before half-time, seven of ten is what
anybody would have.

A block ONLY CODE READS (``fbi.ai.views.CODE_BLOCKS``), like ``market_form``: no model is given it and it is no fact of the structured reading; the
chronicle's story reads it (``fbi.api.services.story.count_facts``). It counts what has happened: no probability, no price, no pick. Pure but for the
two queries the packet's builder runs."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime
from typing import Any, Final, Literal

import psycopg
from psycopg.rows import dict_row

from fbi.core.match_state import extra_time_sql

VERSION: Final = "count-form-v1"
Count = Literal["corners", "cards", "shots", "goals_1h"]
COUNTS: Final[tuple[Count, ...]] = ("corners", "cards", "shots", "goals_1h")
DAYS: Final = 365
"""The days before kick-off whose matches say what is usual in a competition (``market_form.DAYS``)."""
MIN_MATCHES: Final = 50
"""The matches a competition needs for its line to be told."""
N: Final = 10
"""The matches of each side that are counted."""
LOOK_BACK: Final = 20
"""How many of a side's last matches are read to find ``N`` with a count: a cup's first rounds often come without one."""
WITHIN: Final = 400
"""... and how many days back, as the dossier's own window."""
MANY: Final = 7
FEW: Final = 3
APART: Final = 15
"""How far from what is usual in the competition, of a hundred matches, both sides have to be."""
Way = Literal["many", "few"]
WAYS: Final[tuple[Way, ...]] = ("many", "few")

_COUNTS_SQL: Final = """
SELECT m.id, m.goals_1h, CASE WHEN NOT m.extra_time THEN h.corners + a.corners END AS corners,
       CASE WHEN NOT m.extra_time THEN h.shots + a.shots END AS shots,
       CASE WHEN NOT m.extra_time AND h.yellow_cards IS NOT NULL AND a.yellow_cards IS NOT NULL
            THEN h.yellow_cards + a.yellow_cards + COALESCE(h.red_cards, 0) + COALESCE(a.red_cards, 0) END AS cards
  FROM m
  LEFT JOIN LATERAL (SELECT s.corners, s.shots, s.yellow_cards, s.red_cards FROM core.fixture_team_stats s
                      WHERE s.fixture_id = m.id AND s.team_side = 'home' AND s.fetched_at <= %(at)s
                      ORDER BY (s.source = 'api-football') DESC, s.fetched_at DESC LIMIT 1) h ON true
  LEFT JOIN LATERAL (SELECT s.corners, s.shots, s.yellow_cards, s.red_cards FROM core.fixture_team_stats s
                      WHERE s.fixture_id = m.id AND s.team_side = 'away' AND s.fetched_at <= %(at)s
                      ORDER BY (s.source = 'api-football') DESC, s.fetched_at DESC LIMIT 1) a ON true
 ORDER BY m.kickoff_at DESC, m.id DESC
"""
LEAGUE_SQL: Final = f"""
WITH m AS (
    SELECT f.id, f.kickoff_at, r.ht_goals_home + r.ht_goals_away AS goals_1h, {extra_time_sql("f", "r")} AS extra_time
      FROM core.fixtures f
      JOIN core.fixture_results r ON r.fixture_id = f.id AND r.settled_at <= %(at)s
      JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
     WHERE cs.competition_id = %(competition)s AND f.status_group = 'finished'
       AND f.kickoff_at < %(kickoff)s AND f.kickoff_at >= %(kickoff)s - make_interval(days => %(days)s))
""" + _COUNTS_SQL
SIDE_SQL: Final = f"""
WITH m AS (
    SELECT f.id, f.kickoff_at, r.ht_goals_home + r.ht_goals_away AS goals_1h, {extra_time_sql("f", "r")} AS extra_time
      FROM core.fixtures f
      JOIN core.fixture_results r ON r.fixture_id = f.id AND r.settled_at <= %(at)s
     WHERE (f.home_team_id = %(team)s OR f.away_team_id = %(team)s) AND f.status_group = 'finished'
       AND f.kickoff_at < %(kickoff)s AND f.kickoff_at >= %(kickoff)s - make_interval(days => %(within)s)
     ORDER BY f.kickoff_at DESC, f.id DESC LIMIT %(look)s)
""" + _COUNTS_SQL
"""The counts of a set of finished matches as they were known at ``at``: those of a competition's last year, and those of a side's last ones."""


def _whole(x: Any) -> int | None:
    return x if isinstance(x, int) and not isinstance(x, bool) and x >= 0 else None


def central(values: Iterable[int]) -> tuple[float, int, int] | None:
    """The half line a competition's matches fall on either side of most evenly - (the line, the matches, those over it) - or None with fewer than
    ``MIN_MATCHES`` of them. The lower of two that are as even."""
    seen = Counter(values)
    n = sum(seen.values())
    if n < MIN_MATCHES:
        return None
    under, best = 0, (0, n)
    for v in range(max(seen) + 1):
        under += seen.get(v, 0)
        if abs(2 * (n - under) - n) < abs(2 * best[1] - n) or v == 0:
            best = (v, n - under)
    return best[0] + 0.5, n, best[1]


def side(values: Sequence[int | None], line: float) -> dict[str, Any]:
    """A side's last matches with a count, the newest first: how many there are, how many went over the line, what they add up to and whether none of
    its last ones had to be left out."""
    known = [(i, v) for i, v in enumerate(values) if v is not None][:N]
    return {"n": len(known), "over": sum(v > line for _, v in known), "total": sum(v for _, v in known),
            "last": bool(known) and known[-1][0] == len(known) - 1}


def way(count: Mapping[str, Any]) -> tuple[Way, int] | None:
    """The way two sides point together in a count and how far the nearer of the two is from what is usual, of a hundred matches - or None: one of them
    has fewer than ``N`` matches, they are not both at one end, or what they have is about what anybody has there."""
    league = count.get("league")
    sides = [count.get(s) for s in ("home", "away")]
    if not isinstance(league, Mapping) or not all(isinstance(s, Mapping) for s in sides):
        return None
    n, over = _whole(league.get("n")), _whole(league.get("over"))
    each = [_whole(s.get("over")) for s in sides if isinstance(s, Mapping) and _whole(s.get("n")) == N]
    if not n or over is None or over > n or len(each) != 2 or any(x is None or x > N for x in each):
        return None
    usual, least, most = 100 * over / n, min(x for x in each if x is not None), max(x for x in each if x is not None)
    if least >= MANY and 100 * least / N - usual >= APART:
        return "many", int(100 * least / N - usual)
    if most <= FEW and usual - 100 * most / N >= APART:
        return "few", int(usual - 100 * most / N)
    return None


def build(league: Sequence[Mapping[str, Any]], home: Sequence[Mapping[str, Any]], away: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The block from the rows of the three sets of matches. Pure."""
    counts: dict[str, Any] = {}
    for key in COUNTS:
        found = central(v for r in league if (v := _whole(r.get(key))) is not None)
        if found is not None:
            line, n, over = found
            counts[key] = {"line": line, "league": {"n": n, "over": over}, "home": side([_whole(r.get(key)) for r in home], line),
                           "away": side([_whole(r.get(key)) for r in away], line)}
    return {"v": VERSION, "days": DAYS, "counts": counts}


def block(conn: psycopg.Connection[Any], *, competition_id: int, home_id: int, away_id: int, kickoff: datetime, at: datetime) -> dict[str, Any]:
    """The block of a match, as counted at ``at``. A competition with no count to tell is not asked for its sides' matches."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(LEAGUE_SQL, {"competition": competition_id, "kickoff": kickoff, "at": at, "days": DAYS})
        league = cur.fetchall()
        if all(central(v for r in league if (v := _whole(r.get(key))) is not None) is None for key in COUNTS):
            return {"v": VERSION, "days": DAYS, "counts": {}}
        sides = []
        for team in (home_id, away_id):
            cur.execute(SIDE_SQL, {"team": team, "kickoff": kickoff, "at": at, "within": WITHIN, "look": LOOK_BACK})
            sides.append(cur.fetchall())
    return build(league, *sides)


__all__ = [
    "APART",
    "COUNTS",
    "DAYS",
    "FEW",
    "MANY",
    "MIN_MATCHES",
    "VERSION",
    "WAYS",
    "WITHIN",
    "Count",
    "N",
    "Way",
    "block",
    "build",
    "central",
    "side",
    "way",
]
