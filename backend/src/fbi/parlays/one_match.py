"""Whether several things of ONE match come in together as often as Mi parlay says they do (``SA-IA731-JUNTAS``, IA-731; the owner's tenth axis). Reading only.

A reader of Mi parlay is told how likely two, three or four things of a match are at once, counted on the one account of the goals its page is written from (``fbi.parlays.together``). On the
5,437 matches it was looked at with (15-oct to 30-dic-2026) that count was within 1.2 points of what happened in every combination, where multiplying missed by up to 17. Here the same code that
answers a reader is asked of matches nobody had seen, once, in the report of a Monday.

The favourite is the side the page sees likelier to win: that way a combination is one question whoever plays at home. What a match's page said last before its kick-off is what is asked.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row

from fbi.core.calendar import DAY_TZ
from fbi.parlays.together import Thing, goals_of, together
from fbi.picks.settlement import Status, market_outcome

PROTOCOL: Final = "SA-IA731-JUNTAS"
PAGE: Final = "forecast-v1"
SINCE: Final = date(2027, 1, 3)
"""The first day, of Bogotá, after the rule was written."""
ASKED: Final = (3000, 6000)
"""The matches of its look, and of the one widening."""
DAYS: Final = 28
CLOSE: Final = 2.0
"""In points: what a combination may be off by."""
SURE: Final = 3.5
"""And how many standard errors, of whole days, before it is called wrong: with twenty-two of them some is always off by something."""
WEEK: Final = timedelta(days=7)

SAID_SQL: Final = """
SELECT f.id AS fixture_id, f.kickoff_at, r.reg_goals_home AS home, r.reg_goals_away AS away,
       max(m.p::float8) FILTER (WHERE m.market_key = '1X2' AND m.selection = 'Home') AS wins, max(m.p::float8) FILTER (WHERE m.market_key = '1X2' AND m.selection = 'Draw') AS draws,
       max(m.p::float8) FILTER (WHERE m.market_key = '1X2' AND m.selection = 'Away') AS loses, max(m.p::float8) FILTER (WHERE m.market_key = 'OU' AND m.selection = 'Over') AS over
  FROM core.fixtures f
  JOIN core.fixture_results r ON r.fixture_id = f.id
  CROSS JOIN (VALUES ('1X2', 0::numeric), ('OU', 2.5::numeric)) AS k (market_key, line)
  JOIN models.match_forecasts m ON m.fixture_id = f.id AND m.version = %(page)s AND m.market_key = k.market_key AND m.line = k.line AND m.calibration = 'CALIBRATED'
       AND m.known_at = (SELECT max(x.known_at) FROM models.match_forecasts x
                          WHERE x.fixture_id = f.id AND x.version = %(page)s AND x.market_key = k.market_key AND x.line = k.line AND x.known_at < f.kickoff_at)
 WHERE f.status_group = 'finished' AND f.kickoff_at >= %(since)s AND f.kickoff_at < %(until)s AND r.reg_goals_home IS NOT NULL AND r.reg_goals_away IS NOT NULL
 GROUP BY f.id, f.kickoff_at, r.reg_goals_home, r.reg_goals_away
HAVING count(*) = 5
 ORDER BY f.kickoff_at, f.id
"""
"""Of each match that is over, the five figures its page said last before the kick-off - who wins and 2.5 goals, calibrated - and the score of the ninety minutes."""

_GOALS: Final[Mapping[str, tuple[str, str, Decimal]]] = {
    "over_1_5": ("OU", "Over", Decimal("1.5")), "over_2_5": ("OU", "Over", Decimal("2.5")), "under_2_5": ("OU", "Under", Decimal("2.5")), "under_3_5": ("OU", "Under", Decimal("3.5")),
    "both": ("BTTS", "Yes", Decimal(0)), "not_both": ("BTTS", "No", Decimal(0))}
_FAVOURITE: Final[Mapping[str, tuple[str, str, str, Decimal]]] = {
    "wins": ("1X2", "Home", "Away", Decimal(0)), "does_not_lose": ("DC", "1X", "X2", Decimal(0)), "wins_by_two": ("AH", "Home", "Away", Decimal("-1.5"))}
"""The same thing said of the favourite when it plays at home and when it is away."""
COMBINATIONS: Final[tuple[tuple[str, ...], ...]] = (
    ("wins", "over_1_5"), ("wins", "over_2_5"), ("wins", "under_2_5"), ("wins", "under_3_5"), ("wins", "both"), ("wins", "not_both"), ("wins_by_two", "over_2_5"),
    ("does_not_lose", "over_1_5"), ("does_not_lose", "over_2_5"), ("does_not_lose", "under_3_5"), ("does_not_lose", "both"),
    ("over_2_5", "both"), ("over_2_5", "not_both"), ("under_2_5", "not_both"), ("under_3_5", "both"),
    ("wins", "under_3_5", "both"), ("wins", "over_1_5", "not_both"), ("wins", "under_3_5", "not_both"), ("wins", "over_1_5", "under_3_5"),
    ("does_not_lose", "under_3_5", "both"), ("does_not_lose", "over_1_5", "under_3_5"), ("does_not_lose", "under_2_5", "not_both"))
"""The twenty-two, all different: what people put together of a match."""


@dataclass(frozen=True, slots=True)
class Played:
    fixture_id: int
    day: date
    result: tuple[float, float, float]
    """What its page gave the home side, the draw and the away side."""
    over: float
    """And more than 2.5 goals."""
    home: int
    away: int

    @property
    def favourite_at_home(self) -> bool:
        return self.result[0] >= self.result[2]


@dataclass(frozen=True, slots=True)
class Gap:
    """One combination over all the matches, in points: how often it was said, how often it came in, and how many standard errors apart."""

    of: tuple[str, ...]
    matches: int
    said: float
    came: float
    errors: float

    @property
    def off(self) -> float:
        return self.said - self.came


def read(conn: psycopg.Connection[Any], *, since: datetime, until: datetime) -> list[Played]:
    """A week at a time, oldest first."""
    out: list[Played] = []
    at = since
    while at < until:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(SAID_SQL, {"since": at, "until": min(at + WEEK, until), "page": PAGE})
            out += [Played(int(r["fixture_id"]), r["kickoff_at"].astimezone(DAY_TZ).date(), (float(r["wins"]), float(r["draws"]), float(r["loses"])), float(r["over"]), int(r["home"]), int(r["away"]))
                    for r in cur.fetchall()]
        at += WEEK
    return out


def first(rows: Sequence[Played], asked: int) -> list[Played] | None:
    """The first days, whole, that hold so many matches in days enough; None: not yet. The same ones whenever it is looked at."""
    out: list[Played] = []
    for r in sorted(rows, key=lambda r: (r.day, r.fixture_id)):
        if len(out) >= asked and len({x.day for x in out}) >= DAYS and r.day != out[-1].day:
            break
        out.append(r)
    return out if len(out) >= asked and len({x.day for x in out}) >= DAYS else None


def _things(of: Iterable[str], at_home: bool) -> list[Thing]:
    """Each as Mi parlay asks for it. What the page writes beside each one is left at its most: of the goals of a match everything is counted, and nothing multiplied."""
    out = []
    for x in of:
        if x in _GOALS:
            market, selection, line = _GOALS[x]
        else:
            market, here, away, line = _FAVOURITE[x]
            selection = here if at_home else away
        out.append(Thing(market, selection, line, 1.0))
    return out


def gaps(rows: Sequence[Played]) -> tuple[list[Gap], int]:
    """(every combination, how many matches had no account of their goals and say nothing of any of them). Each day is one draw: the matches of a day are not independent."""
    asked = {(of, at_home): _things(of, at_home) for of in COMBINATIONS for at_home in (True, False)}
    days: dict[tuple[str, ...], dict[date, list[float]]] = {of: defaultdict(lambda: [0.0, 0.0, 0.0]) for of in COMBINATIONS}
    without = 0
    for r in rows:
        goals = goals_of(r.result, r.over)
        if goals is None:
            without += 1
            continue
        for of in COMBINATIONS:
            things = asked[of, r.favourite_at_home]
            said = together(things, goals).p
            if said is not None:  # one of them already holds the other in this match: Mi parlay says so and gives no figure
                there = days[of][r.day]
                there[0] += 1
                there[1] += said
                there[2] += all(market_outcome(t.market, t.selection, t.line, r.home, r.away) is Status.WIN for t in things)
    return [_gap(of, list(by.values())) for of, by in days.items() if by], without


def _gap(of: tuple[str, ...], days: Sequence[Sequence[float]]) -> Gap:
    n, said, came = (sum(d[i] for d in days) for i in range(3))
    off = (said - came) / n
    spread = math.sqrt(sum((d[1] - d[2] - d[0] * off) ** 2 for d in days) * len(days) / max(1, len(days) - 1)) / n
    return Gap(of, int(n), 100 * said / n, 100 * came / n, abs(off) / spread if spread > 0 else 0.0)


def judge(rows: Sequence[Played], *, widened: bool = False) -> dict[str, Any]:
    """The rule applied once to the first 3,000 matches, and once more to the first 6,000 if that says nothing."""
    taken = first(rows, ASKED[widened])
    if taken is None:
        return {"verdict": "sin_muestra", "matches": len(rows)}
    found, without = gaps(taken)
    worst = max(found, key=lambda g: abs(g.off))
    wrong = [g for g in found if abs(g.off) > CLOSE and g.errors > SURE]
    verdict = "no_pasa" if wrong else "pasa" if abs(worst.off) <= CLOSE else "inconcluso"
    return {"verdict": verdict, "matches": len(taken), "days": len({r.day for r in taken}), "without": without, "furthest": ["+".join(worst.of), round(worst.off, 2)],
            "wrong": ["+".join(g.of) for g in wrong], "combinations": {"+".join(g.of): [round(g.said, 2), round(g.came, 2), g.matches] for g in found}}


__all__ = ["ASKED", "CLOSE", "COMBINATIONS", "DAYS", "PAGE", "PROTOCOL", "SAID_SQL", "SINCE", "SURE", "Gap", "Played", "first", "gaps", "judge", "read"]
