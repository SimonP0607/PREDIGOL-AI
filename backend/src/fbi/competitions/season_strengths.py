"""How strong each club of a league is, HOW SURE WE ARE OF IT, and the matches left of a season played out with both (IA-696, protocol
``SA-IA696-TEMPORADA``; owner's request of 31-dic-2026, «Cómo termina la temporada»).

WHY ANOTHER MODEL. The engine played the matches left with the scores of our Dixon-Coles model (``scenario_store.fit_scores``), and IA-156
measured it on closed seasons: it did not pass. It took the strength of every club as KNOWN. Of the clubs it gave 75 of 100, 62 to 68 made it;
of those it gave 2 of 100, 3 did. A season is twenty or thirty matches of the same club: an error in its strength does not cancel out from one
to the next, it adds up. So a simulated season here first draws how strong each club really is - within what its matches allow to be - and
lets that change from week to week, and only then plays the matches.

THE MODEL. Goals of each side, Poisson, with the league's mean, its home advantage and an attack and a defence per club:

    log goals_home = mu + home + attack[h] - defence[a]
    log goals_away = mu        + attack[a] - defence[h]

fitted on the league's own matches of the last ``window_days`` (an older match weighs less, ``xi`` a day), with a Gaussian prior on each
strength: clubs of one league differ by about ``sigma``. A club that was not in the league the seasons before has no match to say how good it
is, and where it comes from says something: one that has just gone up starts below the average (``from_below``), one that has just come down,
above (``from_above``). The low scores are corrected as Dixon and Coles do, with a fixed ``rho``.

* what is not known of a strength: the curvature of the fit at its optimum (Laplace), drawn once per simulated season, all clubs together;
* what will change: a random walk, ``tau`` a week for each attack and each defence.

THE NUMBERS are in ``MEN`` and ``WOMEN`` (women's leagues are more unequal and change more) and NOBODY TUNES THEM HERE: they were chosen on 554
tables of 132 leagues closed before July 2025, written down with the rule to pass, and examined on 292 tables of 141 leagues nobody had
simulated. The record of that examination is ``config/competitions/season_outlook_record.json`` (``season_outlook.record``). Another number is
another version and another examination, on tables this one has not seen.

THE SAME SEASON, THE SAME LUCK. Every random number belongs to something that stays from one day to the next - a club, a club's week, a match -
and not to its place in a list: when a result comes in, the rest of the season is played with the same draws, so a figure moves because
something happened and not because the dice were thrown again.

Pure: matches in, goals out. No database, no clock, no network.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from enum import IntEnum
from typing import Final

import numpy as np
from numpy.typing import NDArray

VERSION: Final = "season-strengths-v1"
RESULT_AVAILABLE_AFTER: Final = timedelta(hours=3)
"""A result is known this long after its kick-off."""
MIN_TRAIN: Final = 100
"""Fewer results than these say nothing of a league: no season is played out."""
WEEK: Final = timedelta(days=7)
MOST_GOALS: Final = 15
"""No side scores more in a simulated match (with four expected goals, one match in 200,000 would)."""
_LOW, _HIGH = -4.0, 2.3
"""The logarithm of a side's expected goals stays between these (0.02 and 10): a draw far in the tail is not another sport."""


class Arrival(IntEnum):
    """What is known of a club when the season starts."""

    HERE = 0
    """It played in the league in one of the seasons before."""
    FROM_BELOW = 1
    FROM_ABOVE = 2
    UNKNOWN = 3
    """It is new and the league it comes from is not known."""


@dataclass(frozen=True, slots=True)
class Settings:
    window_days: int
    xi: float
    sigma: float
    from_below: float
    from_above: float
    unknown: float
    sigma_new: float
    tau: float
    rho: float
    mu_sd: float = 0.5
    home: float = 0.25
    home_sd: float = 0.15

    @property
    def tag(self) -> str:
        return (f"window={self.window_days}d,xi={self.xi:g},sigma={self.sigma:g},new={self.from_below:g}/{self.from_above:g}/"
                f"{self.unknown:g}±{self.sigma_new:g},tau={self.tau:g},rho={self.rho:g}")


MEN: Final = Settings(window_days=730, xi=0.002, sigma=0.33, from_below=-0.13, from_above=0.12, unknown=-0.05, sigma_new=0.22,
                      tau=0.025, rho=-0.03)
WOMEN: Final = replace(MEN, sigma=0.50, from_below=-0.25, sigma_new=0.30, tau=0.055)


def settings_of(gender: str | None) -> Settings:
    """The numbers of a league: ``core.competitions.gender``."""
    return WOMEN if gender == "women" else MEN


@dataclass(frozen=True, slots=True)
class Played:
    """A result of the league, at the end of the 90 minutes."""

    kickoff_at: datetime
    home: int
    away: int
    home_goals: int
    away_goals: int
    neutral: bool = False


@dataclass(frozen=True, slots=True)
class Left:
    """A match still to be played. Its number may be below zero (one that is not on the calendar yet)."""

    fixture_id: int
    kickoff_at: datetime
    home: int
    away: int
    neutral: bool = False


Goals = tuple[NDArray[np.int64], NDArray[np.int64]]
"""The goals of the home side and of the away side of a match in each simulated season."""


@dataclass(frozen=True, slots=True)
class Strengths:
    """The fit: the most likely value of every parameter (``mu``, ``home``, the attacks, the defences, in the order of ``teams``) and the
    curvature there, which says how sure it is."""

    teams: tuple[int, ...]
    at: datetime
    mode: NDArray[np.float64]
    precision: NDArray[np.float64]
    settings: Settings
    n_train: int

    def attack(self, team: int) -> float:
        return float(self.mode[2 + self.teams.index(team)])

    def defence(self, team: int) -> float:
        return float(self.mode[2 + len(self.teams) + self.teams.index(team)])


def known(history: Iterable[Played], *, at: datetime, settings: Settings) -> list[Played]:
    """The results the fit may use at ``at``: known by then and inside the window."""
    since = at - timedelta(days=settings.window_days)
    return [m for m in history if m.kickoff_at + RESULT_AVAILABLE_AFTER < at and m.kickoff_at >= since]


def fit(history: Iterable[Played], teams: Iterable[int], arrivals: Mapping[int, Arrival], *, at: datetime, settings: Settings
        ) -> Strengths | None:
    """The strengths at ``at`` of the clubs of ``teams`` and of every other one their matches were against. ``arrivals``: what is known of the
    clubs that were not in the league before (a club it does not name was). None with fewer than ``MIN_TRAIN`` results."""
    train = known(history, at=at, settings=settings)
    if len(train) < MIN_TRAIN:
        return None
    ids = tuple(sorted({*teams, *(m.home for m in train), *(m.away for m in train)}))
    index, n, size = {t: i for i, t in enumerate(ids)}, len(ids), len(train)
    h = np.array([index[m.home] for m in train])
    a = np.array([index[m.away] for m in train])
    weight = np.array([math.exp(-settings.xi * ((at - m.kickoff_at) / timedelta(days=1))) for m in train])
    goals = np.array([m.home_goals for m in train] + [m.away_goals for m in train], dtype=np.float64)
    x = np.zeros((2 * size, 2 * n + 2))
    row = np.arange(size)
    x[:, 0] = 1.0
    x[:size, 1] = [0.0 if m.neutral else 1.0 for m in train]
    x[row, 2 + h], x[size + row, 2 + a] = 1.0, 1.0
    x[row, 2 + n + a], x[size + row, 2 + n + h] = -1.0, -1.0
    w = np.concatenate([weight, weight])

    start = {Arrival.HERE: 0.0, Arrival.FROM_BELOW: settings.from_below, Arrival.FROM_ABOVE: settings.from_above,
             Arrival.UNKNOWN: settings.unknown}
    mean, tight = np.zeros(2 * n + 2), np.zeros(2 * n + 2)
    mean[0] = math.log(max(float((w * goals).sum() / w.sum()), 0.3)) - settings.home / 2
    mean[1], tight[0], tight[1] = settings.home, settings.mu_sd ** -2, settings.home_sd ** -2
    for t, i in index.items():
        arrival = arrivals.get(t, Arrival.HERE)
        mean[2 + i] = mean[2 + n + i] = start[arrival]
        tight[2 + i] = tight[2 + n + i] = (settings.sigma if arrival is Arrival.HERE else settings.sigma_new) ** -2

    theta, hessian, diagonal = mean.copy(), np.eye(2 * n + 2), np.arange(2 * n + 2)
    for _ in range(50):  # Newton: the log-posterior is concave, a handful of steps are enough
        expected = np.exp(np.clip(x @ theta, _LOW, 3.0))
        gradient = x.T @ (w * (goals - expected)) - tight * (theta - mean)
        hessian = (x.T * (w * expected)) @ x
        hessian[diagonal, diagonal] += tight
        step = np.linalg.solve(hessian, gradient)
        longest = float(np.abs(step).max())
        theta = theta + (step if longest <= 1.0 else step / longest)
        if longest < 1e-8:
            break
    else:
        return None
    return Strengths(ids, at, theta, hessian, settings, size)


def _draws(seed: int, *of: int, shape: tuple[int, int], normal: bool) -> NDArray[np.float64]:
    """The random numbers that belong to something (``of``): a club, a club's week, a match. The same every time they are asked for."""
    rng = np.random.default_rng([seed, *of])
    return rng.standard_normal(shape) if normal else rng.random(shape)


def _scored(expected: NDArray[np.float64], luck: NDArray[np.float64]) -> NDArray[np.int64]:
    """Goals of a side in each season: the Poisson of its expected goals, read at ``luck``."""
    k = np.arange(MOST_GOALS)
    chance = np.exp(-expected)[:, None] * expected[:, None] ** k / np.array([math.factorial(int(i)) for i in k], dtype=np.float64)
    return np.asarray((luck[:, None] > np.cumsum(chance, axis=1)).sum(axis=1), dtype=np.int64)


def _low_scores(home: NDArray[np.int64], away: NDArray[np.int64], expected_home: NDArray[np.float64], expected_away: NDArray[np.float64],
                rho: float, luck: NDArray[np.float64]) -> Goals:
    """Dixon and Coles: 0-0 and 1-1 happen a little more than two Poisson say, and 0-1 and 1-0 that much less. With ``rho`` below zero the four
    move by the same amount, so a 0-1 becomes a 0-0 with probability ``-rho * expected_home``, and a 1-0 a 1-1 with ``-rho * expected_away``."""
    nil = (home == 0) & (away == 1) & (luck < -rho * expected_home)
    level = (home == 1) & (away == 0) & (luck < -rho * expected_away)
    return home, np.where(nil, 0, np.where(level, 1, away)).astype(np.int64)


class Seasons:
    """The seasons played out from a fit: in each one the clubs are as strong as their matches allow (one draw per season) and that changes week by
    week. ``goals`` plays a match between two clubs; ``meeting`` (IA-699), one whose clubs are not the same in every season - of a phase decided by
    the places of a table."""

    def __init__(self, strengths: Strengths, *, sims: int, seed: int) -> None:
        self.strengths, self.sims, self.seed = strengths, sims, seed
        n = len(strengths.teams)
        self.index = {t: i for i, t in enumerate(strengths.teams)}
        normal = np.empty((2 * n + 2, sims))
        normal[:2] = _draws(seed, 1, 0, shape=(2, sims), normal=True)
        for t, i in self.index.items():
            normal[[2 + i, 2 + n + i]] = _draws(seed, 2, t, shape=(2, sims), normal=True)
        self._theta = strengths.mode[:, None] + np.linalg.solve(np.linalg.cholesky(strengths.precision).T, normal)
        self._now = math.floor(strengths.at.timestamp() / WEEK.total_seconds())
        self._walked: dict[int, list[NDArray[np.float64]]] = {}

    def strength(self, team: int, weeks: int) -> NDArray[np.float64]:
        """(attack, defence) of a club in each season, ``weeks`` from now."""
        i, n = self.index[team], len(self.index)
        path = self._walked.setdefault(team, [self._theta[[2 + i, 2 + n + i]]])
        while len(path) <= weeks:
            path.append(path[-1] + self.strengths.settings.tau * _draws(self.seed, 3, team, self._now + len(path), shape=(2, self.sims), normal=True))
        return path[weeks]

    def weeks_to(self, day: datetime) -> int:
        return max(math.floor((day - self.strengths.at) / WEEK), 0)

    def _score(self, home: NDArray[np.float64], away: NDArray[np.float64], luck: NDArray[np.float64], *, neutral: bool, share: float = 1.0) -> Goals:
        mu, at_home = self._theta[0], self._theta[1]
        expected_home = share * np.exp(np.clip(mu + (0.0 if neutral else at_home) + home[0] - away[1], _LOW, _HIGH))
        expected_away = share * np.exp(np.clip(mu + away[0] - home[1], _LOW, _HIGH))
        return _low_scores(_scored(expected_home, luck[0]), _scored(expected_away, luck[1]), expected_home, expected_away, self.strengths.settings.rho, luck[2])

    def goals(self, m: Left) -> Goals | None:
        """The goals of a match of the calendar in each season. None when the fit does not know a club of it."""
        if m.home not in self.index or m.away not in self.index:
            return None
        weeks = self.weeks_to(m.kickoff_at)
        luck = _draws(self.seed, 4 if m.fixture_id >= 0 else 5, abs(m.fixture_id), shape=(3, self.sims), normal=False)
        return self._score(self.strength(m.home, weeks), self.strength(m.away, weeks), luck, neutral=m.neutral)

    def meeting(self, clubs: Sequence[int], home: NDArray[np.int64], away: NDArray[np.int64], *, weeks: int, slot: Sequence[int], neutral: bool = False,
                share: float = 1.0) -> Goals:
        """The goals of a match whose home and away sides are, in each season, ``clubs[home]`` and ``clubs[away]``. ``slot``: what the match is (its
        phase, its place in it), so that its luck is always the same. ``share``: the part of a match it lasts (an extra time is a third)."""
        every, season = np.stack([self.strength(t, weeks) for t in clubs]), np.arange(self.sims)
        luck = _draws(self.seed, 6, *slot, shape=(3, self.sims), normal=False)
        return self._score(every[home, :, season].T, every[away, :, season].T, luck, neutral=neutral, share=share)

    def chance(self, *slot: int, size: int = 1) -> NDArray[np.float64]:
        """What is left to luck and is not a match - a draw, a shoot-out -: ``size`` numbers between 0 and 1 in each season, always the same."""
        return _draws(self.seed, 7, *slot, shape=(size, self.sims), normal=False)


def play(seasons: Seasons, matches: Iterable[Left]) -> dict[int, Goals]:
    """The goals of every match left in each season. A match of a club the fit does not know is left out: it has no goals."""
    return {m.fixture_id: goals for m in matches if (goals := seasons.goals(m)) is not None}
