"""The strengths a season is played out with (IA-696): they come out of the results, they say how sure they are, a club new to the league starts
where the ones like it start, nothing known later enters, the low scores are Dixon and Coles's, and the luck of a match is its own - what is not
touched by a result does not move. The numbers are the ones of the examination and nobody changes them alone."""

from __future__ import annotations

import json
import math
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import numpy as np
import pytest

from fbi.competitions import season_outlook as so
from fbi.competitions import season_strengths as ss

AT = datetime(2026, 12, 31, 12, tzinfo=UTC)
CLUBS = tuple(range(1, 13))
TRUE = {t: 0.5 - (t - 1) / 11 for t in CLUBS}
"""Club 1 is the best (attack and defence +0.5) and club 12 the worst (-0.5)."""


def league(rounds: int = 2, *, clubs: tuple[int, ...] = CLUBS, until: datetime = AT, seed: int = 3) -> list[ss.Played]:
    """Every club against every other, home and away, ``rounds`` times, two matches a day, the last one two days before ``until``."""
    rng = np.random.default_rng(seed)
    pairs = [(h, a) for _ in range(rounds) for h in clubs for a in clubs if h != a]
    rng.shuffle(pairs)
    out = []
    for i, (h, a) in enumerate(pairs):
        out.append(ss.Played(until - timedelta(days=2, hours=12 * (len(pairs) - i)), h, a,
                             int(rng.poisson(math.exp(0.1 + 0.25 + TRUE[h] - TRUE[a]))), int(rng.poisson(math.exp(0.1 + TRUE[a] - TRUE[h])))))
    return out


def fitted(history: list[ss.Played], arrivals: dict[int, ss.Arrival] | None = None, *, clubs: tuple[int, ...] = CLUBS) -> ss.Strengths:
    out = ss.fit(history, clubs, arrivals or {}, at=AT, settings=ss.MEN)
    assert out is not None
    return out


def spread(s: ss.Strengths, team: int) -> float:
    """What is not known of a club's attack (one standard deviation)."""
    i = 2 + s.teams.index(team)
    return float(np.sqrt(np.linalg.inv(s.precision)[i, i]))


def test_the_strengths_come_out_of_the_results() -> None:
    s = fitted(league(3))
    got = np.array([s.attack(t) + s.defence(t) for t in CLUBS])
    want = np.array([2 * TRUE[t] for t in CLUBS])
    assert np.corrcoef(got, want)[0, 1] > 0.95
    assert got[0] == max(got) and got[-1] == min(got)
    assert s.n_train == 3 * 12 * 11 and s.mode[1] == pytest.approx(0.25, abs=0.12), "the home advantage"


def test_a_league_with_few_results_is_not_played_out() -> None:
    assert ss.fit(league()[: ss.MIN_TRAIN - 1], CLUBS, {}, at=AT, settings=ss.MEN) is None


def test_nothing_known_later_enters() -> None:
    history = league()
    later = [ss.Played(AT - timedelta(hours=2), 12, 1, 9, 0), ss.Played(AT + timedelta(days=1), 12, 1, 9, 0),
             ss.Played(AT - timedelta(days=ss.MEN.window_days + 1), 12, 1, 9, 0)]
    assert np.allclose(fitted(history).mode, fitted([*history, *later]).mode), "not over yet, not played yet, too old"


def test_a_club_new_to_the_league_starts_where_the_ones_like_it_start_and_is_known_worse() -> None:
    clubs = (*CLUBS, 13, 14, 15)
    s = fitted(league(), {13: ss.Arrival.FROM_BELOW, 14: ss.Arrival.FROM_ABOVE, 15: ss.Arrival.UNKNOWN}, clubs=clubs)
    assert [round(s.attack(t), 2) for t in (13, 14, 15)] == [-0.13, 0.12, -0.05] == [round(s.defence(t), 2) for t in (13, 14, 15)]
    assert spread(s, 13) == pytest.approx(ss.MEN.sigma_new, abs=0.01) and spread(s, 5) < 0.75 * spread(s, 13)


def test_an_old_match_says_less_than_a_recent_one() -> None:
    history = league()
    recent = fitted([*history, *(ss.Played(AT - timedelta(days=3, hours=i), 12, 1, 5, 0) for i in range(4))])
    old = fitted([*history, *(ss.Played(AT - timedelta(days=700, hours=i), 12, 1, 5, 0) for i in range(4))])
    assert recent.attack(12) > old.attack(12) > fitted(history).attack(12)


def test_the_low_scores_are_the_ones_of_dixon_and_coles() -> None:
    """With the expected goals fixed, the share of each score is the product of two Poisson times the correction of the article."""
    n = 400_000
    rng = np.random.default_rng(5)
    lam, mu, rho = 1.4, 1.1, -0.03
    home, away = np.full(n, lam), np.full(n, mu)
    gh, ga = ss._low_scores(ss._scored(home, rng.random(n)), ss._scored(away, rng.random(n)), home, away, rho, rng.random(n))

    def poisson(x: int, y: int) -> float:
        return math.exp(-lam - mu) * lam ** x * mu ** y / math.factorial(x) / math.factorial(y)

    want = {(0, 0): poisson(0, 0) * (1 - lam * mu * rho), (0, 1): poisson(0, 1) * (1 + lam * rho), (1, 0): poisson(1, 0) * (1 + mu * rho),
            (1, 1): poisson(1, 1) * (1 - rho), (2, 1): poisson(2, 1), (3, 0): poisson(3, 0)}
    for (x, y), p in want.items():
        assert float(np.mean((gh == x) & (ga == y))) == pytest.approx(p, abs=4 * math.sqrt(p * (1 - p) / n))


def left(days: dict[int, int]) -> list[ss.Left]:
    return [ss.Left(100 + i, AT + timedelta(days=d), 1 + i % 12, 1 + (i + 5) % 12) for i, d in days.items()]


def test_the_luck_of_a_match_is_its_own() -> None:
    """Another match less on the list, or the order of the list: the goals of the rest are the same."""
    s = fitted(league())
    matches = left({0: 3, 1: 3, 2: 17, 3: 60})
    whole = ss.play(ss.Seasons(s, sims=500, seed=9), matches)
    part = ss.play(ss.Seasons(s, sims=500, seed=9), list(reversed(matches[1:])))
    assert set(whole) == {100, 101, 102, 103} and set(part) == {101, 102, 103}
    for k, (gh, ga) in part.items():
        assert (gh == whole[k][0]).all() and (ga == whole[k][1]).all()
    other = ss.play(ss.Seasons(s, sims=500, seed=10), matches)
    assert (other[100][0] != whole[100][0]).any()


def test_a_season_carries_one_strength_from_match_to_match_and_it_moves_with_the_weeks() -> None:
    """In a season in which a club is better than it seems it is so in all its matches: its goals in two of them go together. Farther away there
    is more to change, and a little more spread."""
    s = fitted(league(1)[-110:])
    matches = [ss.Left(i, AT + timedelta(days=7 * i), 1, 7, neutral=True) for i in range(40)]
    drawn = ss.play(ss.Seasons(s, sims=6000, seed=4), matches)
    together = np.corrcoef(drawn[0][0], drawn[1][0])[0, 1]
    assert together > 0.03, "known strengths would give two independent matches"
    sure = ss.play(ss.Seasons(replace(s, precision=s.precision * 1e9, settings=replace(ss.MEN, tau=0.0)), sims=6000, seed=4), matches)
    assert abs(float(np.corrcoef(sure[0][0], sure[1][0])[0, 1])) < 0.04
    assert float(drawn[39][0].var()) > float(drawn[0][0].var()) > float(sure[0][0].var())


def test_a_club_the_fit_does_not_know_has_no_goals() -> None:
    s = fitted(league())
    assert ss.play(ss.Seasons(s, sims=10, seed=1), [ss.Left(7, AT + timedelta(days=1), 1, 99)]) == {}
    gh, ga = ss.play(ss.Seasons(s, sims=10, seed=1), [ss.Left(-8, AT - timedelta(days=3), 1, 2)])[-8]
    assert gh.shape == ga.shape == (10,), "one put off (its day went by) and one that is not on the calendar are played too"


def test_the_numbers_are_the_ones_of_the_examination() -> None:
    """Another number is another version, and another examination on tables this one has not seen."""
    record = so.record()
    assert record["model"] == ss.VERSION and record["settings"] == {"men": ss.MEN.tag, "women": ss.WOMEN.tag}
    assert json.dumps(record["settings"], ensure_ascii=False) == (
        '{"men": "window=730d,xi=0.002,sigma=0.33,new=-0.13/0.12/-0.05±0.22,tau=0.025,rho=-0.03", '
        '"women": "window=730d,xi=0.002,sigma=0.5,new=-0.25/0.12/-0.05±0.3,tau=0.055,rho=-0.03"}')
    assert ss.settings_of("women") is ss.WOMEN and ss.settings_of("men") is ss.settings_of(None) is ss.MEN
