"""What the past meetings of two teams say of their cards (sixth axis, IA-580). Pure.

THE QUESTION. The owner (26-dec-2026): «todo esto tiene que pasar antes por el cruce de los dos equipos, sus estadísticas, su cara a cara». Each count of
a match was asked whether what the SAME two teams did in their other meetings says anything that the statistics of each do not say already. Of the
18,590 matches of a year said before they were played (17,021 with past meetings in the four years before):

* the goals and the corners: nothing (their slopes are within one and a half sampling errors of nought, and with them the next matches are said worse);
* the cards and the yellow cards: yes, a little. A fixture that goes over what its two teams give and take goes over again by a fifth of its excess, held
  as below (slope 0.18 for the cards and 0.19 for the yellow cards, more than four sampling errors from nought; a quarter with six meetings or more).
  Learnt month by month and tried on the month after, it says each match better by 0.68 and 0.65 thousandths of log loss, error 0.25.

THE SIGNAL. For each past meeting, in any competition and at either ground: the cards it had less the ones those two teams were giving and taking in the
matches around it (``AROUND`` days before and after, never later than the moment asked; the average of the competition times what each does more or
less than it, held by ``TEAM_HOLD`` matches). The mean of those distances, the older counting for less (``HALF_LIFE``) and held to nought by ``HOLD``
meetings, is the ``excess`` of the pair. The mean of both sides of the match is multiplied by (total + slope x excess) / total: the cards of a heated
fixture are shared like any other's.
"""

from __future__ import annotations

import bisect
from collections import defaultdict
from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
from typing import Final

from fbi.families.fit import Match, known_at

SLOPE: Final[Mapping[str, float]] = {"cards_lines_ft": 0.18, "yellow_ft": 0.19}
"""Of the excess of the past meetings, how much comes back in the next: measured by count (``scripts/ia_family_pairs.py``). A count that is not here
has none."""
HALF_LIFE: Final = timedelta(days=3650)
"""A meeting of ten years ago counts for half: what makes a fixture hot lasts longer than its players."""
HISTORY: Final = timedelta(days=4 * 365)
"""How far back the meetings are read: with three years the same signal gains two thirds of what it does with four."""
HOLD: Final = 6.0
AROUND: Final = timedelta(days=180)
TEAM_HOLD: Final = 6.0
MIN_AROUND: Final = 30
"""The matches of the competition around a meeting its average needs: with fewer that meeting is not read."""
LIMITS: Final = (0.75, 1.35)
"""No pair moves the cards of a match beyond this (of the 17,021 none went under x0.93 or over x1.11)."""


class _Sums:
    """How many matches and how many cards of a kind between two moments, off running sums."""

    def __init__(self) -> None:
        self.at: list[datetime] = []
        self.sums: list[tuple[float, float]] = [(0.0, 0.0)]

    def add(self, at: datetime, one: float, other: float) -> None:
        self.at.append(at)
        self.sums.append((self.sums[-1][0] + one, self.sums[-1][1] + other))

    def between(self, first: datetime, last: datetime) -> tuple[int, float, float]:
        i, j = bisect.bisect_left(self.at, first), bisect.bisect_left(self.at, last)
        return j - i, self.sums[j][0] - self.sums[i][0], self.sums[j][1] - self.sums[i][1]


class Meetings:
    """The past meetings of every two teams, with what was to be expected of each."""

    def __init__(self, by_competition: Mapping[int, Sequence[Match]], *, at: datetime) -> None:
        self.at = at
        self._competition: dict[int, _Sums] = defaultdict(_Sums)
        self._team: dict[tuple[int, int], _Sums] = defaultdict(_Sums)
        self._met: dict[tuple[int, int], list[tuple[int, Match]]] = defaultdict(list)
        played = sorted(((m, c) for c, ms in by_competition.items() for m in ms if known_at(m) <= at), key=lambda x: (x[0].kickoff_at, x[0].fixture_id))
        for m, c in played:
            self._competition[c].add(m.kickoff_at, m.home, m.away)
            self._team[(c, m.home_id)].add(m.kickoff_at, m.home, m.away)
            self._team[(c, m.away_id)].add(m.kickoff_at, m.away, m.home)
            self._met[self._key(m.home_id, m.away_id)].append((c, m))

    @staticmethod
    def _key(one: int, other: int) -> tuple[int, int]:
        return (one, other) if one < other else (other, one)

    def _expected(self, competition: int, m: Match) -> float | None:
        """The cards of a meeting as the two teams were giving and taking them around it."""
        first, last = m.kickoff_at - AROUND, min(m.kickoff_at + AROUND, self.at)
        n, home, away = self._competition[competition].between(first, last)
        if n < MIN_AROUND or home + away <= 0:
            return None
        home, away = home / n, away / n
        usual = (home + away) / 2

        def of(team: int) -> tuple[float, float]:
            seen, given, taken = self._team[(competition, team)].between(first, last)
            return (given + TEAM_HOLD * usual) / ((seen + TEAM_HOLD) * usual), (taken + TEAM_HOLD * usual) / ((seen + TEAM_HOLD) * usual)

        (home_gives, home_takes), (away_gives, away_takes) = of(m.home_id), of(m.away_id)
        return home * home_gives * away_takes + away * away_gives * home_takes

    def excess(self, one: int, other: int) -> tuple[float, int]:
        """(how many more cards than expected the meetings of two teams have had, held to nought; how many meetings say it)."""
        total = weight = 0.0
        read = 0
        for competition, m in self._met.get(self._key(one, other), ()):
            expected = self._expected(competition, m)
            if expected is None:
                continue
            w = 0.5 ** ((self.at - m.kickoff_at) / HALF_LIFE)
            total += w * (m.home + m.away - expected)
            weight += w
            read += 1
        return total / (weight + HOLD), read

    def factor(self, measure: str, home: int, away: int, total: float) -> float:
        """What both means of a match are multiplied by, its total being said ``total`` without this."""
        slope = SLOPE.get(measure)
        if slope is None or total <= 0:
            return 1.0
        excess, _ = self.excess(home, away)
        return min(max((total + slope * excess) / total, LIMITS[0]), LIMITS[1])


__all__ = ["AROUND", "HALF_LIFE", "HISTORY", "HOLD", "LIMITS", "MIN_AROUND", "SLOPE", "TEAM_HOLD", "Meetings"]
