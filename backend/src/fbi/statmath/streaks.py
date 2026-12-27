"""Rachas (UX-522): what a team has been repeating, match after match - «7 seguidos con más de 2,5 goles», «9 partidos sin perder».

A count of what already happened, never a forecast: no price, no probability of the next match, nothing that a decision reads. Pure: the
matches and the frequencies of the league come from ``fbi.api.services.streaks``.

* Every match counts at ninety minutes: extra time and penalties change no run. A figure that is not known (a half-time score, the corners)
  ends the run there: nobody can say it went on.
* ``KINDS``: what is looked at and from how many in a row it is told. Winning three or keeping three clean sheets in a row is seldom seen;
  scoring in four, most teams do: with one number for all, three teams in four would have «a run».
* ``rarity`` puts them in order: how often a team of that league would do it that many times in a row, had each match nothing to do with
  the one before. It only orders; a reader is told the frequency in the league and the count.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Final, Literal

Family = Literal["results", "goals", "clean_sheet", "first_half", "corners"]
Key = Literal["wins", "unbeaten", "winless", "losses", "over_25", "under_25", "btts", "scoring", "scoreless", "clean_sheets", "conceding",
              "scores_first_half", "goal_first_half", "corners_over_95", "corners_under_95"]

SHOWN: Final = 10
"""How many of its last matches are drawn."""
READ: Final = 41
"""How many of its last matches are read: a run longer than ``READ - 1`` is told as «more than» that."""


@dataclass(frozen=True, slots=True)
class Played:
    """One finished match of a team, seen from its side and at ninety minutes."""

    fixture_id: int
    kickoff_at: datetime
    home: bool
    rival_id: int
    competition_id: int
    scored: int
    conceded: int
    scored_first: int | None = None
    conceded_first: int | None = None
    corners: int | None = None
    """Those of the two teams."""


Test = Callable[[Played], bool | None]


@dataclass(frozen=True, slots=True)
class Kind:
    key: Key
    family: Family
    least: int
    happened: Test
    typical: float
    """How often it happens in a league of any country: what ``rarity`` uses for one with few matches yet."""


def _corners(over: bool) -> Test:
    return lambda m: None if m.corners is None else (m.corners > 9) is over


KINDS: Final[tuple[Kind, ...]] = (
    Kind("wins", "results", 3, lambda m: m.scored > m.conceded, 0.37),
    Kind("unbeaten", "results", 6, lambda m: m.scored >= m.conceded, 0.63),
    Kind("winless", "results", 6, lambda m: m.scored <= m.conceded, 0.63),
    Kind("losses", "results", 3, lambda m: m.scored < m.conceded, 0.37),
    Kind("over_25", "goals", 5, lambda m: m.scored + m.conceded > 2, 0.51),
    Kind("under_25", "goals", 5, lambda m: m.scored + m.conceded < 3, 0.49),
    Kind("btts", "goals", 5, lambda m: m.scored > 0 and m.conceded > 0, 0.51),
    Kind("scoring", "goals", 8, lambda m: m.scored > 0, 0.74),
    Kind("scoreless", "goals", 3, lambda m: m.scored == 0, 0.26),
    Kind("clean_sheets", "clean_sheet", 3, lambda m: m.conceded == 0, 0.26),
    Kind("conceding", "clean_sheet", 8, lambda m: m.conceded > 0, 0.74),
    Kind("scores_first_half", "first_half", 4, lambda m: None if m.scored_first is None else m.scored_first > 0, 0.46),
    Kind("goal_first_half", "first_half", 7,
         lambda m: None if m.scored_first is None or m.conceded_first is None else m.scored_first + m.conceded_first > 0, 0.71),
    Kind("corners_over_95", "corners", 5, _corners(True), 0.48),
    Kind("corners_under_95", "corners", 5, _corners(False), 0.52),
)
BY_KEY: Final[Mapping[Key, Kind]] = {k.key: k for k in KINDS}

IMPLIED: Final[Mapping[Key, tuple[Key, ...]]] = {
    "wins": ("unbeaten", "scoring"), "losses": ("winless", "conceding"), "btts": ("scoring", "conceding"), "scoreless": ("winless",),
    "clean_sheets": ("unbeaten",), "scores_first_half": ("scoring", "goal_first_half"),
}
"""What goes without saying: who won the last six did not lose them either. The second is told only when it is longer."""


@dataclass(frozen=True, slots=True)
class Run:
    key: Key
    count: int
    open_ended: bool
    """It goes back as far as what was read: it may be longer."""
    last: str
    """Its last ``SHOWN`` matches, the oldest first: ``1`` it happened, ``0`` it did not, ``-`` not known."""


def _length(kind: Kind, newest_first: Sequence[Played]) -> int:
    n = 0
    for m in newest_first:
        if kind.happened(m) is not True:
            break
        n += 1
    return n


def _mark(happened: bool | None) -> str:
    return "-" if happened is None else "1" if happened else "0"


def run_of(kind: Kind, newest_first: Sequence[Played]) -> Run:
    n = _length(kind, newest_first)
    return Run(key=kind.key, count=n, open_ended=n == len(newest_first) and n > 0,
               last="".join(_mark(kind.happened(m)) for m in reversed(newest_first[:SHOWN])))


def rarity(run: Run, rates: Mapping[Key, float]) -> float:
    kind = BY_KEY[run.key]
    return float(rates.get(run.key, kind.typical) ** run.count)


def runs(newest_first: Sequence[Played], rates: Mapping[Key, float]) -> list[Run]:
    """Every run a team arrives with, the one least seen in its league first; without the ones that go without saying."""
    found = [r for r in (run_of(k, newest_first) for k in KINDS) if r.count >= BY_KEY[r.key].least]
    count = {r.key: r.count for r in found}
    said = {weaker for strong, weak in IMPLIED.items() if strong in count for weaker in weak if count.get(weaker) == count[strong]}
    return sorted((r for r in found if r.key not in said), key=lambda r: (rarity(r, rates), -r.count, r.key))


def ended(newest_first: Sequence[Played], rates: Mapping[Key, float]) -> Run | None:
    """The run its last match put an end to, the one least seen first; None when it ended none. Not known is not ended."""
    if len(newest_first) < 2:
        return None
    last, before = newest_first[0], newest_first[1:]
    cut = [r for r in runs(before, rates) if BY_KEY[r.key].happened(last) is False]
    return cut[0] if cut else None


@dataclass(frozen=True, slots=True)
class Season:
    """What the matches of a league add up to, each count over the matches that have its figures."""

    matches: int
    draws: int
    over_25: int
    btts: int
    sides_scoring: int
    """Teams that scored, two to a match."""
    halves: int
    half_with_goal: int
    sides_scoring_first: int
    cornered: int
    corners_over: int


ENOUGH: Final = 40
"""Under this many matches a league's frequency is not told, and ``rarity`` uses the typical one."""


def rates_of(s: Season) -> dict[Key, float]:
    """How often each thing happens in a league, seen from a team: between 0 and 1. Only what has ``ENOUGH`` matches."""
    out: dict[Key, float] = {}
    if s.matches >= ENOUGH:
        win = (s.matches - s.draws) / (2 * s.matches)
        scores = s.sides_scoring / (2 * s.matches)
        over = s.over_25 / s.matches
        out |= {"wins": win, "losses": win, "unbeaten": 1 - win, "winless": 1 - win, "over_25": over, "under_25": 1 - over,
                "btts": s.btts / s.matches, "scoring": scores, "conceding": scores, "scoreless": 1 - scores, "clean_sheets": 1 - scores}
    if s.halves >= ENOUGH:
        out |= {"goal_first_half": s.half_with_goal / s.halves, "scores_first_half": s.sides_scoring_first / (2 * s.halves)}
    if s.cornered >= ENOUGH:
        out |= {"corners_over_95": s.corners_over / s.cornered, "corners_under_95": 1 - s.corners_over / s.cornered}
    return out


__all__ = ["BY_KEY", "ENOUGH", "IMPLIED", "KINDS", "READ", "SHOWN", "Family", "Key", "Kind", "Played", "Run", "Season", "ended", "rarity",
           "rates_of", "run_of", "runs"]
