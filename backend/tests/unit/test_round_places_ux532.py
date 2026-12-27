"""«Qué le sirve» (UX-532): the places a club can end the round in, against every way the round can end."""

from __future__ import annotations

import random
from itertools import product

import pytest

from fbi.statmath.round_places import GIVES, OUTCOMES, RESULTS, Game, Reach, Result, reach, reaches

ARSENAL, LIVERPOOL, CHELSEA, VILLA, CITY, HULL, COVENTRY, BRIGHTON = range(1, 9)
TABLE = {LIVERPOOL: 42, ARSENAL: 39, CHELSEA: 38, VILLA: 36, CITY: 35, HULL: 20, COVENTRY: 18, BRIGHTON: 10}
MINE = Game(9, ARSENAL, BRIGHTON)
OTHERS = [Game(10, HULL, LIVERPOOL), Game(11, COVENTRY, CHELSEA), Game(12, VILLA, CITY)]
"""Chelsea and City play away."""


def test_what_each_result_does_and_what_it_needs_of_the_others() -> None:
    told = reaches(TABLE, ARSENAL, MINE, OTHERS)
    assert told is not None
    win, draw, loss = (told[r] for r in RESULTS)
    # with 42 it catches the leader only if the leader loses, and then they are level: the tie-break decides
    assert (win.points, win.best, win.worst, win.level) == (42, 1, 2, (LIVERPOOL,))
    assert [(w.game, w.results) for w in win.wishes] == [(10, ("home",))]
    # with 40 it stays second unless Chelsea win
    assert (draw.points, draw.best, draw.worst, draw.level) == (40, 2, 3, ())
    assert [(w.game, w.results) for w in draw.wishes] == [(11, ("home", "draw"))]
    # with 39, Chelsea must lose and Villa not win
    assert (loss.best, loss.worst) == (2, 4)
    assert {w.game: w.results for w in loss.wishes} == {11: ("home",), 12: ("draw", "away")}


def test_a_place_no_other_match_changes_asks_for_nothing() -> None:
    told = reach({1: 50, 2: 30, 3: 10, 4: 9}, 2, Game(1, 2, 3), [Game(2, 1, 4)], "win")
    assert told == Reach(points=33, best=2, worst=2, wishes=(), level=())


def test_the_rival_counts_too() -> None:
    """Two clubs side by side that play each other: the one that loses is passed by the other."""
    told = reaches({1: 20, 2: 19}, 1, Game(1, 2, 1), [])
    assert told is not None
    assert [(told[r].best, told[r].worst) for r in RESULTS] == [(1, 1), (1, 1), (2, 2)]


def test_clubs_of_another_table_change_nothing() -> None:
    """A group's table: the matches of the other groups are left out."""
    told = reach({1: 6, 2: 6, 3: 3, 4: 0}, 1, Game(1, 1, 4), [Game(2, 2, 3), Game(3, 77, 88)], "win")
    assert told is not None and (told.best, told.worst) == (1, 2) and [w.game for w in told.wishes] == [2]


def _every_way(points: dict[int, int], team: int, match: Game, others: list[Game], result: Result) -> tuple[int, int, set[tuple[str, ...]]]:
    """The best place (level clubs behind), the worst (level clubs ahead) and the ways that give the best, one by one."""
    ends: dict[tuple[str, ...], tuple[int, int]] = {}
    outcome = "draw" if result == "draw" else "home" if (result == "win") == (match.home == team) else "away"
    for way in product(OUTCOMES, repeat=len(others)):
        after = dict(points)
        for g, o in ((match, outcome), *zip(others, way, strict=True)):
            for side, gain in zip((g.home, g.away), GIVES[o], strict=True):  # type: ignore[index]
                after[side] += gain
        above = sum(p > after[team] for t, p in after.items() if t != team)
        ends[way] = (above, sum(p == after[team] for t, p in after.items() if t != team))
    best = min(ends.values())
    return 1 + best[0], 1 + max(a + b for a, b in ends.values()), {way for way, end in ends.items() if end == best}


@pytest.mark.parametrize("seed", range(60))
def test_it_says_the_same_as_going_through_every_way(seed: int) -> None:
    rnd = random.Random(seed)
    clubs = list(range(1, 11))
    points = {c: rnd.randint(10, 22) for c in clubs}
    rnd.shuffle(clubs)
    pairs = [Game(i, clubs[2 * i], clubs[2 * i + 1]) for i in range(5)]
    match, others = pairs[0], pairs[1:]
    if seed % 3 == 0:  # a match put off, played these days too: one club twice
        others.append(Game(9, others[0].home, others[1].away))
    team = match.home if seed % 2 else match.away
    for result in RESULTS:
        told = reach(points, team, match, others, result)
        best, worst, ways = _every_way(points, team, match, others, result)
        assert told is not None and (told.best, told.worst) == (best, worst)
        wanted = {w.game: set(w.results) for w in told.wishes}
        said = [way for way in product(OUTCOMES, repeat=len(others)) if all(o in wanted.get(g.id, set(OUTCOMES)) for g, o in zip(others, way, strict=True))]
        assert said and set(said) <= ways  # every way that fits what is said gives the best place
        if seed % 3:
            assert set(said) == ways  # and with one match for each club there is no other


def test_a_club_that_plays_twice_is_asked_the_least_that_serves() -> None:
    """Coventry, with 16, passes 21 points only by winning both: it is enough that it does not win one of them - never «let it win the other»."""
    told = reach({1: 18, 2: 34, 3: 16, 4: 23, 5: 26}, 1, Game(1, 1, 2), [Game(2, 3, 4), Game(3, 3, 5)], "win")
    assert told is not None and (told.points, told.best, told.worst) == (21, 4, 5)
    assert [(w.game, w.results) for w in told.wishes] == [(2, ("draw", "away"))]


def test_a_long_chain_is_asked_one_way_that_serves() -> None:
    points = {1: 20, 2: 5, **dict.fromkeys(range(3, 9), 19)}
    chain = [Game(i, i, i + 1) for i in range(3, 8)]  # five matches, each club of the middle twice
    for result in RESULTS:
        told = reach(points, 1, Game(1, 1, 2), chain, result)
        best, worst, ways = _every_way(points, 1, Game(1, 1, 2), chain, result)
        assert told is not None and (told.best, told.worst) == (best, worst)
        wanted = {w.game: set(w.results) for w in told.wishes}
        said = [way for way in product(OUTCOMES, repeat=5) if all(o in wanted.get(g.id, set(OUTCOMES)) for g, o in zip(chain, way, strict=True))]
        assert said and set(said) <= ways


def test_too_many_matches_that_share_clubs_say_nothing() -> None:
    chain = [Game(i, i, i + 1) for i in range(3, 12)]
    assert reaches(dict.fromkeys(range(1, 14), 10), 1, Game(1, 1, 2), chain) is None
