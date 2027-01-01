"""What comes after a table (IA-699): the rounds of a group, a league that splits in which nobody changes group, what each club takes to its own, and the
knock-outs - who meets whom, what decides a tie that ends level, and that the clubs that cannot go up leave their place to the next."""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime, timedelta
from typing import Any

import numpy as np
import pytest
from numpy.typing import NDArray

from fbi.competitions import season_finals as sf
from fbi.competitions import season_strengths as ss

AT = datetime(2026, 12, 20, 12, tzinfo=UTC)
CLUBS = tuple(range(101, 113))
SIMS = 2000


def strengths(gap: float, *, sure: bool = False) -> ss.Strengths:
    """Twelve clubs in a line: each one ``gap`` of attack and of defence better than the next."""
    n = len(CLUBS)
    step = gap * (np.arange(n)[::-1] - (n - 1) / 2)
    mode = np.concatenate([[0.1, 0.25], step, step])
    return ss.Strengths(CLUBS, AT, mode, np.eye(2 * n + 2) * (1e9 if sure else 60.0), ss.MEN, 500)


def table(points: NDArray[np.int64] | None = None, sims: int = SIMS) -> sf.Table:
    """The table of every season: the clubs in their order."""
    n = len(CLUBS)
    own = np.arange(n, 0, -1, dtype=np.int64) * 5 if points is None else points
    zero = np.zeros((n, sims), dtype=np.int64)
    return sf.Table(CLUBS, np.repeat(np.arange(1, n + 1)[:, None], sims, axis=1), np.repeat(own[:, None], sims, axis=1), zero, zero)


def share(winners: NDArray[np.int64]) -> NDArray[np.float64]:
    return np.bincount(winners, minlength=len(CLUBS)) / len(winners)


@pytest.mark.parametrize(("size", "legs"), [(4, 1), (4, 2), (4, 3), (6, 1), (6, 2), (7, 2), (10, 1)])
def test_every_two_clubs_of_a_group_meet_as_often_as_its_rules_say(size: int, legs: int) -> None:
    rounds = sf.rounds_of(size, legs)
    met = Counter(frozenset(m) for pairs in rounds for m in pairs)
    assert set(met.values()) == {legs} and len(met) == size * (size - 1) // 2
    assert all(len({c for m in pairs for c in m}) == 2 * len(pairs) for pairs in rounds), "one match each in a round"
    at_home = Counter(h for pairs in rounds for h, _ in pairs)
    assert max(at_home.values()) - min(at_home[c] for c in range(size)) <= (1 if legs % 2 else 0)
    if legs % 2 and size % 2 == 0:
        assert at_home[0] == max(at_home.values()), "with one match left over, it is the better placed's"


def test_nobody_leaves_its_group_and_every_place_has_one_club() -> None:
    seasons = ss.Seasons(strengths(0.08), sims=SIMS, seed=5)
    groups = (sf.Group(1, 4, 2, "all"), sf.Group(7, 12, 1, "all"))
    end = sf.play_split(table(), groups, seasons, first_week=3)
    assert (np.sort(end.place, axis=0) == np.arange(1, 13)[:, None]).all()
    assert (end.place[:4] <= 4).all() and (end.place[6:] >= 7).all()
    assert (end.place[4:6] == np.array([[5], [6]])).all() and (end.points[4:6] == np.array([[40], [35]])).all(), "a club of no group stays where it was"
    assert (end.points[:4] >= table().points[:4]).all() and (end.points[:4] <= table().points[:4] + 18).all()
    first = np.mean(end.place[0] == 1)
    assert first > np.mean(end.place[1] == 1) > np.mean(end.place[3] == 1)
    again = sf.play_split(table(), groups, ss.Seasons(strengths(0.08), sims=SIMS, seed=5), first_week=3)
    assert (again.place == end.place).all(), "the same season has the same luck"


def test_each_club_takes_its_points_or_half_of_them() -> None:
    points = np.array([41, 40, 33, 30])
    assert sf.start_of(points, "all").tolist() == [41, 40, 33, 30]
    assert sf.start_of(points, "half_up").tolist() == [21, 20, 17, 15] and sf.start_of(points, "half_down").tolist() == [20, 20, 16, 15]
    seasons = ss.Seasons(strengths(0.05), sims=SIMS, seed=5)
    whole, half = (sf.play_split(table(), (sf.Group(1, 6, 1, carried),), seasons, first_week=1) for carried in ("all", "half_up"))
    assert np.mean(whole.place[0] == 1) > np.mean(half.place[0] == 1), "an advantage cut in half is easier to lose"


def test_level_on_points_the_goals_decide_and_then_the_first_table() -> None:
    """A group whose matches all end goalless: the order is the one the clubs brought."""
    class Nil(ss.Seasons):
        def meeting(self, *_: Any, **__: Any) -> ss.Goals:
            return np.zeros(self.sims, dtype=np.int64), np.zeros(self.sims, dtype=np.int64)

    seasons = Nil(strengths(0.0), sims=3, seed=1)
    level = table(np.full(12, 30), sims=3)
    end = sf.play_split(level, (sf.Group(1, 6, 1, "all"),), seasons, first_week=0)
    assert end.place[:6, 0].tolist() == [1, 2, 3, 4, 5, 6] and (end.points[:6] == 35).all()
    better = np.zeros((12, 3), dtype=np.int64)
    better[4] = 9
    moved = sf.play_split(sf.Table(CLUBS, level.place, level.points, better, level.scored), (sf.Group(1, 6, 1, "all"),), seasons, first_week=0)
    assert moved.place[:6, 0].tolist() == [2, 3, 4, 5, 1, 6]
    own = sf.play_split(sf.Table(CLUBS, level.place, level.points, better, level.scored), (sf.Group(1, 6, 1, "half_up", goals=False),), seasons, first_week=0)
    assert own.place[:6, 0].tolist() == [1, 2, 3, 4, 5, 6] and (own.points[:6] == 20).all(), "where the goals of the first phase do not count"


class Fixed(ss.Seasons):
    """The club of the lower number wins 1-0 wherever it plays, or every match ends goalless."""

    level = False

    def meeting(self, clubs: Any, home: NDArray[np.int64], away: NDArray[np.int64], **_: Any) -> ss.Goals:
        who, nil = np.asarray(clubs), np.zeros(self.sims, dtype=np.int64)
        return (nil, nil) if self.level else ((who[home] < who[away]).astype(np.int64), (who[home] > who[away]).astype(np.int64))


LIGUILLA = (sf.Ties(tuple(range(1, 9)), 2, "seeds", "better"), sf.Ties((), 2, "seeds", "better"), sf.Ties((), 2, "seeds", "extra_time"))
FINALS = (sf.Ties((3, 4, 5, 6), 1, "seeds", "extra_time"), sf.Ties((1, 2), 2, "seeds", "extra_time"), sf.Ties((), 1, "seeds", "extra_time", neutral=True))


@pytest.mark.parametrize("rounds", [LIGUILLA, FINALS, (sf.Groups(8, 2), sf.Ties((), 2, "seeds", "penalties")),
                                    (sf.Ties((1, 2, 3, 4), 2, "seeds", "better"), sf.Ties((), 2, "seeds", "better"), sf.Challenge("better"))])
def test_who_always_wins_is_the_champion_and_only_who_plays_can_be(rounds: tuple[sf.Round, ...]) -> None:
    assert (sf.play_off(table(), rounds, Fixed(strengths(0.0), sims=50, seed=2), first_week=1) == 0).all()
    real = share(sf.play_off(table(), rounds, ss.Seasons(strengths(0.05), sims=SIMS, seed=2), first_week=1))
    plays = {p for r in rounds for p in (r.enter if isinstance(r, sf.Ties) else range(1, 9) if isinstance(r, sf.Groups) else ())}
    assert sum(real) == pytest.approx(1) and all(real[i] == 0 for i in range(12) if i + 1 not in plays) and real[0] == max(real) < 0.9


def test_what_decides_a_tie_that_ends_level() -> None:
    nil = Fixed(strengths(0.0), sims=SIMS, seed=3)
    nil.level = True
    one = {level: share(sf.play_off(table(), (sf.Ties((3, 4), 2, "seeds", level),), nil, first_week=1)) for level in ("better", "extra_time_better", "penalties", "extra_time")}
    assert one["better"][2] == one["extra_time_better"][2] == 1, "the better placed goes on"
    assert one["penalties"][2] == pytest.approx(0.5, abs=0.04) and one["extra_time"][2] == one["penalties"][2], "a coin"


def test_a_bracket_is_fixed_before_the_first_match() -> None:
    """El Salvador: the first meets the winner of the fourth and the fifth, whoever it is; where the clubs are seeded again, the worst one left."""
    met: list[set[int]] = []

    class Upset(ss.Seasons):
        """The sixth puts the third out; in every other match the better placed wins."""

        def meeting(self, clubs: Any, home: NDArray[np.int64], away: NDArray[np.int64], **_: Any) -> ss.Goals:
            h, a = int(home[0]) + 1, int(away[0]) + 1
            met.append({h, a})
            wins = 6 if {h, a} == {3, 6} else min(h, a)
            return np.full(self.sims, int(h == wins)), np.full(self.sims, int(a == wins))

    for pairs, second in (("bracket", [{1, 4}, {2, 6}]), ("seeds", [{1, 6}, {2, 4}])):
        met.clear()
        sf.play_off(table(sims=1), (sf.Ties((3, 4, 5, 6), 1, "seeds", "better"), sf.Ties((1, 2), 1, pairs, "better"), sf.Ties((), 1, "seeds", "better")),  # type: ignore[arg-type]
                    Upset(strengths(0.0), sims=1, seed=1), first_week=1)
        assert met[:2] == [{3, 6}, {4, 5}] and met[2:4] == second


def test_a_club_that_cannot_go_up_leaves_its_place_to_the_next() -> None:
    barred = sf.without(table(), {102, 105})
    assert barred.place[:, 0].tolist() == [1, 11, 2, 3, 12, 4, 5, 6, 7, 8, 9, 10]
    assert sf.without(table(), ()) is not barred and (sf.without(table(), (999,)).place == table().place).all()
    won = share(sf.play_off(barred, (sf.Ties((1, 2, 3, 4), 1, "seeds", "extra_time"), sf.Ties((), 1, "seeds", "extra_time")), ss.Seasons(strengths(0.0), sims=SIMS, seed=8), first_week=1))
    assert won[1] == won[4] == 0 and all(won[i] > 0 for i in (0, 2, 3, 5)) and sum(won[6:]) == 0


def test_a_meeting_of_two_clubs_is_played_with_their_strengths_of_that_week() -> None:
    """The same as a match of the calendar, in law: the home advantage, a neutral ground and a part of a match."""
    seasons = ss.Seasons(strengths(0.06), sims=20000, seed=4)
    home, away = np.zeros(20000, dtype=np.int64), np.full(20000, 11, dtype=np.int64)
    gh, ga = seasons.meeting(CLUBS, home, away, weeks=2, slot=(9, 1))
    listed = seasons.goals(ss.Left(77, AT + timedelta(days=15), CLUBS[0], CLUBS[11]))
    assert listed is not None and np.mean(gh) == pytest.approx(np.mean(listed[0]), rel=0.03) and np.mean(ga) == pytest.approx(np.mean(listed[1]), rel=0.06)
    neutral = seasons.meeting(CLUBS, home, away, weeks=2, slot=(9, 1), neutral=True)[0]
    third = seasons.meeting(CLUBS, home, away, weeks=2, slot=(9, 1), share=sf.EXTRA_TIME)[0]
    assert np.mean(neutral) < np.mean(gh) and np.mean(third) == pytest.approx(np.mean(gh) / 3, rel=0.05)
    assert (seasons.meeting(CLUBS, home, away, weeks=2, slot=(9, 1))[0] == gh).all() and not (seasons.meeting(CLUBS, home, away, weeks=2, slot=(9, 2))[0] == gh).all()
