"""«Qué le sirve» (UX-532): the places a club can end the round in, by what it does in its match, and what it needs of the others.

Arithmetic on points, and only what holds whatever the goals are: two clubs level on points are said to be level - nobody knows the goals
of a match before it is played, and each league breaks a tie its own way. No model and no probability: it says what can happen, never how
likely it is.

For the club, each result of its match fixes its own points and its rival's. Every other match of the round then puts each of its two sides
behind the club, level with it or above it; matches that share no side do not touch each other, so the best and the worst place are sums.
Two matches of one side in the same round (one put off and played now) are looked at together.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from itertools import product
from typing import Final, Literal

Result = Literal["win", "draw", "loss"]
RESULTS: Final[tuple[Result, ...]] = ("win", "draw", "loss")
Outcome = Literal["home", "draw", "away"]
OUTCOMES: Final[tuple[Outcome, ...]] = ("home", "draw", "away")

WIN: Final = 3
DRAW: Final = 1
GIVES: Final[dict[Outcome, tuple[int, int]]] = {"home": (WIN, 0), "draw": (DRAW, DRAW), "away": (0, WIN)}
"""What each result of a match gives its two sides."""
TOGETHER: Final = 7
"""The most matches that share sides looked at together (3 ** 7 ways); with more, nothing is said."""
WHOLE: Final = 4
"""The most matches whose results are weighed in every mix (7 ** 4) to find the least the club needs (``_least``)."""
SUBSETS: Final[tuple[tuple[Outcome, ...], ...]] = (
    OUTCOMES, ("home", "draw"), ("draw", "away"), ("home", "away"), ("home",), ("draw",), ("away",))


@dataclass(frozen=True, slots=True)
class Game:
    """A match of the round that is not over."""

    id: int
    home: int
    away: int


@dataclass(frozen=True, slots=True)
class Wish:
    """What the club needs of another match to end as high as it can: any of these results."""

    game: int
    results: tuple[Outcome, ...]


@dataclass(frozen=True, slots=True)
class Reach:
    """Where a result of its match leaves the club."""

    points: int
    best: int
    worst: int
    wishes: tuple[Wish, ...]
    """What takes it to ``best``; empty when no other match changes its place."""
    level: tuple[int, ...]
    """At ``best``, the clubs it would be level with on points: the league's tie-break decides whether it is above them."""


def _chains(games: Sequence[Game]) -> list[list[Game]]:
    """The matches, those that share a side together."""
    out: list[list[Game]] = []
    for g in games:
        touching = [c for c in out if any({x.home, x.away} & {g.home, g.away} for x in c)]
        out = [c for c in out if c not in touching]
        out.append([*(x for c in touching for x in c), g])
    return out


def _stand(points: Mapping[int, int], mine: int, teams: Iterable[int]) -> tuple[int, tuple[int, ...]]:
    """How many of the teams end above the club, and which ones level with it."""
    above, level = 0, []
    for t in teams:
        if points[t] > mine:
            above += 1
        elif points[t] == mine:
            level.append(t)
    return above, tuple(level)


def _least(good: set[tuple[Outcome, ...]], size: int) -> list[tuple[Outcome, ...]]:
    """Of the ways that serve, the least that can be asked: for each match the results that do, so that any mix of them serves. The widest such
    mix; of two as wide, the one that asks of fewer matches, and of the first ones - with one match for each club, all the ways there are. What
    a match gives when nothing depends on it is every result."""
    free = [i for i in range(size) if all((*w[:i], o, *w[i + 1:]) in good for w in good for o in OUTCOMES)]
    bound = [i for i in range(size) if i not in free]
    if len(bound) > WHOLE:  # too many to try every mix: one way, widened match by match
        some: list[tuple[Outcome, ...]] = [(o,) for o in min(good)]
        for i in bound:
            for o in OUTCOMES:
                wider = [*some[:i], tuple(x for x in OUTCOMES if x in some[i] or x == o), *some[i + 1:]]
                if all(w in good for w in product(*wider)):
                    some = wider
        return [OUTCOMES if i in free else some[i] for i in range(size)]
    best: tuple[tuple[int, int, int], list[tuple[Outcome, ...]]] | None = None
    for mix in product(SUBSETS, repeat=len(bound)):
        each = list(mix)
        whole = [each[bound.index(i)] if i in bound else OUTCOMES for i in range(size)]
        if not all(w in good for w in product(*whole)):
            continue
        wide = 1
        for e in each:
            wide *= len(e)
        asked = [i for i, e in zip(bound, each, strict=True) if len(e) < len(OUTCOMES)]
        rank = (wide, -len(asked), -sum(asked))
        if best is None or rank > best[0]:
            best = (rank, whole)
    assert best is not None  # a way that serves is a mix by itself
    return best[1]


def _chain(chain: Sequence[Game], points: Mapping[int, int], mine: int) -> tuple[tuple[int, tuple[int, ...]], int, tuple[Wish, ...]]:
    """What a chain of matches does to the club: its best end (above, level), the most teams it can leave at the club's height or over it, and
    the results that give the best end when not every one does."""
    teams = sorted({t for g in chain for t in (g.home, g.away) if t in points})
    ends: dict[tuple[Outcome, ...], tuple[int, tuple[int, ...]]] = {}
    for way in product(OUTCOMES, repeat=len(chain)):
        after = dict(points)
        for g, outcome in zip(chain, way, strict=True):
            for team, gain in zip((g.home, g.away), GIVES[outcome], strict=True):
                if team in after:
                    after[team] += gain
        ends[way] = _stand(after, mine, teams)
    best = min((above, len(level)) for above, level in ends.values())
    worst = max(above + len(level) for above, level in ends.values())
    good = {way for way, (above, level) in ends.items() if (above, len(level)) == best}
    each = _least(good, len(chain))
    # who is level is read on a way that serves: a mix that leaves other clubs level instead is as good a way of it
    end = ends[tuple(e[0] for e in each)]
    return end, worst, tuple(Wish(g.id, e) for g, e in zip(chain, each, strict=True) if len(e) < len(OUTCOMES))


def reach(points: Mapping[int, int], team: int, match: Game, others: Sequence[Game], result: Result) -> Reach | None:
    """Where ``result`` of its ``match`` leaves ``team``, with the points of its table before the round's matches left (``others``). None when
    too many matches share sides to be looked at one by one."""
    at_home = match.home == team
    outcome: Outcome = "draw" if result == "draw" else "home" if (result == "win") == at_home else "away"
    after = dict(points)
    for side, gain in zip((match.home, match.away), GIVES[outcome], strict=True):
        if side in after:
            after[side] += gain
    mine = after[team]
    games = [g for g in others if g.id != match.id and team not in (g.home, g.away) and (g.home in after or g.away in after)]
    playing = {t for g in games for t in (g.home, g.away)}
    above, level = _stand(after, mine, sorted(t for t in after if t != team and t not in playing))
    most = above + len(level)
    wishes: list[Wish] = []
    for chain in _chains(games):
        if len(chain) > TOGETHER:
            return None
        (over, same), worst, wanted = _chain(chain, after, mine)
        above, level, most = above + over, (*level, *same), most + worst
        wishes.extend(wanted)
    order = {g.id: i for i, g in enumerate(games)}
    return Reach(points=mine, best=1 + above, worst=1 + most, wishes=tuple(sorted(wishes, key=lambda w: order[w.game])), level=level)


def reaches(points: Mapping[int, int], team: int, match: Game, others: Sequence[Game]) -> dict[Result, Reach] | None:
    """The three results of the club's match. None when any of them cannot be told."""
    out = {r: reach(points, team, match, others, r) for r in RESULTS}
    told = {r: x for r, x in out.items() if x is not None}
    return told if len(told) == len(RESULTS) else None
