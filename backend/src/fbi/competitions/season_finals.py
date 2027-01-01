"""What comes after the table (IA-699, protocol ``SA-IA699-FINALES``): the groups of a league that splits, and the knock-outs that decide a title.

WHY. «Cómo termina la temporada» tells what a table decides. In Scotland, Denmark or Austria the table decides who plays the championship group, and the
title, the places abroad and who goes down are decided there; in Colombia, Mexico or Australia the table decides who plays the quadrangulars or the
knock-outs, and the champion comes out of them. Nobody knows the matches of that phase until the table is over, but its rules are known. So every
simulated season goes on: its own table says who plays it and against whom, and its matches are played with the same strengths
(``season_strengths.Seasons.meeting``).

A LEAGUE THAT SPLITS (``play_split``): groups by places, each two of a group once or twice, with all the points of the first phase or half of them. With
one round, the calendar is the one of every round robin, in which the better placed of an even group have one home match more; the league sets the
grounds, and it is not known before. The order of a group: points, goal difference, goals for and the place in the first phase. The exact criteria of each
regulation change which of two clubs level on everything goes first, and not how often a club ends level.

KNOCK-OUTS (``play_off``): rounds of ties among the clubs of these places and the winners of the round before. Two matches: the second at the better
placed; one: at its ground, or at a neutral one. A tie still level: the better placed goes on, or an extra time (a third of a match) and then penalties,
which are a coin, or the better placed. Who meets whom: the best against the worst, by the places of the table, with the clubs that are left or as the
bracket said before the first match; the better half drawn against the other; or a draw.

What each league plays is in ``fbi.competitions.after_the_table``.

Pure: the tables of the seasons in, the places out. No database, no clock, no network.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence
from dataclasses import dataclass, replace
from typing import Final, Literal

import numpy as np
from numpy.typing import NDArray

from fbi.competitions.season_strengths import Seasons

Carried = Literal["all", "half_up", "half_down"]
"""The points a club takes to its group: all of them, or half (an odd number, rounded up or down)."""
Pairs = Literal["seeds", "bracket", "halves", "draw"]
"""Who meets whom: the best against the worst of the clubs left (``seeds``); the same, fixed before the first match as if the better placed won every tie
(``bracket``: the second against the winner of the third and the sixth); the better half drawn against the other half; or a draw among all."""
Level = Literal["better", "extra_time", "extra_time_better", "penalties"]
"""What decides a tie that ends level: the better placed in the table; an extra time and then penalties, or then the better placed; or penalties."""
SPLIT: Final = 1
GROUP: Final = 2
TIE: Final = 3
"""The slots of these matches (``Seasons.meeting``): of a league that splits, of the groups before a final, of a tie."""
EXTRA_TIME: Final = 1 / 3


@dataclass(frozen=True, slots=True)
class Group:
    """A group of a league that splits: the clubs of these places of the first phase."""

    first: int
    last: int
    legs: int
    """How many times each two of its clubs meet."""
    carried: Carried
    goals: bool = True
    """Whether the goals of the first phase count in its table."""

    @property
    def size(self) -> int:
        return self.last - self.first + 1


@dataclass(frozen=True, slots=True)
class Table:
    """A table at its end in each simulated season: a row per club, in the order of ``clubs``, and a column per season."""

    clubs: tuple[int, ...]
    place: NDArray[np.int64]
    """From 1."""
    points: NDArray[np.int64]
    difference: NDArray[np.int64]
    scored: NDArray[np.int64]


def without(table: Table, barred: Collection[int]) -> Table:
    """The places as the clubs that can take them have them: the ones of ``barred`` (a second team, which cannot go up) go after all the others, which
    move up."""
    out = np.isin(table.clubs, sorted(barred))
    if not out.any():
        return table
    place = np.argsort(np.argsort(table.place + len(table.clubs) * out[:, None], axis=0, kind="stable"), axis=0, kind="stable") + 1
    return replace(table, place=place)


def rounds_of(size: int, legs: int) -> list[list[tuple[int, int]]]:
    """The rounds of a group, each match (home, away) by the order of the clubs in it: the circle of every round robin. In the first leg the clubs of an
    even group are at home one more time or one less, the first one more; in the second the grounds change."""
    ring: list[int | None] = [*range(size), *([None] if size % 2 else [])]
    out: list[list[tuple[int, int]]] = []
    for _ in range(len(ring) - 1):
        pairs = [(ring[i], ring[-1 - i]) for i in range(len(ring) // 2)]
        out.append([(min(a, b), max(a, b)) if (a + b) % 2 else (max(a, b), min(a, b)) for a, b in pairs if a is not None and b is not None])
        ring = [ring[0], ring[-1], *ring[1:-1]]
    back = [[(b, a) for a, b in pairs] for pairs in out]
    return [pairs for leg in range(legs) for pairs in (out if leg % 2 == 0 else back)]


def start_of(points: NDArray[np.int64], carried: Carried) -> NDArray[np.int64]:
    return points if carried == "all" else -(-points // 2) if carried == "half_up" else points // 2


def play_split(table: Table, groups: Sequence[Group], seasons: Seasons, *, first_week: int) -> Table:
    """The end of the season of every club of ``table``: each group played from ``first_week`` on, a round a week, and its clubs placed in the places
    the group takes. A club of no group keeps its place."""
    order = np.argsort(table.place, axis=0, kind="stable")
    place, points = table.place.copy(), table.points.copy()
    difference, scored = table.difference.copy(), table.scored.copy()
    season = np.arange(seasons.sims)
    for g, group in enumerate(groups):
        who = order[group.first - 1:group.last]
        own = np.zeros((3, group.size, seasons.sims), dtype=np.int64)
        for week, pairs in enumerate(rounds_of(group.size, group.legs)):
            for m, (h, a) in enumerate(pairs):
                gh, ga = seasons.meeting(table.clubs, who[h], who[a], weeks=first_week + week, slot=(SPLIT, g, week, m))
                for mine, theirs, club in ((gh, ga, h), (ga, gh, a)):
                    own[:, club] += np.stack([np.where(mine > theirs, 3, np.where(mine == theirs, 1, 0)), mine - theirs, mine])
        total = start_of(np.take_along_axis(table.points, who, axis=0), group.carried) + own[0]
        gd, gf = own[1], own[2]
        if group.goals:
            gd, gf = gd + np.take_along_axis(table.difference, who, axis=0), gf + np.take_along_axis(table.scored, who, axis=0)
        # the clubs of ``who`` are in the order of the first phase: a stable sort leaves the better placed first
        rank = np.argsort(np.argsort(-(total * 10**8 + (gd + 5000) * 10**4 + gf), axis=0, kind="stable"), axis=0, kind="stable")
        for i in range(group.size):
            place[who[i], season] = group.first + rank[i]
            points[who[i], season], difference[who[i], season], scored[who[i], season] = total[i], gd[i], gf[i]
    return Table(table.clubs, place, points, difference, scored)


@dataclass(frozen=True, slots=True)
class Ties:
    """A round of knock-outs: the clubs of the places ``enter`` and the winners of the round before."""

    enter: tuple[int, ...]
    legs: Literal[1, 2]
    pairs: Pairs
    level: Level
    neutral: bool = False
    """Whether a single match is played at neither's ground."""


@dataclass(frozen=True, slots=True)
class Groups:
    """Groups before the last rounds (Colombia's quadrangulars): the clubs of the first places, the best of them one in each group and the others drawn, a
    club of each pair of places in each group; every two of a group meet twice. The first of each group goes on; level on points, the head of it."""

    clubs: int
    groups: int


@dataclass(frozen=True, slots=True)
class Challenge:
    """Costa Rica: the winner so far against the leader of the table, over two matches, when they are not the same club."""

    level: Level


Round = Ties | Groups | Challenge


def _tie(better: NDArray[np.int64], worse: NDArray[np.int64], order: NDArray[np.int64], table: Table, seasons: Seasons, *, legs: int, level: Level, neutral: bool,
         week: int, slot: tuple[int, ...]) -> NDArray[np.int64]:
    """The place of who goes on, in each season. ``better`` and ``worse``: the places of the two clubs in the table of each season."""
    season = np.arange(seasons.sims)
    first, second = order[better - 1, season], order[worse - 1, season]
    gap = np.zeros(seasons.sims, dtype=np.int64)
    if legs == 2:
        away_first, home_first = seasons.meeting(table.clubs, second, first, weeks=week, slot=(TIE, *slot, 0))
        gap += home_first - away_first
    here, there = seasons.meeting(table.clubs, first, second, weeks=week + legs - 1, slot=(TIE, *slot, 1), neutral=neutral)
    gap += here - there
    if level in ("extra_time", "extra_time_better"):
        more, fewer = seasons.meeting(table.clubs, first, second, weeks=week + legs - 1, slot=(TIE, *slot, 2), neutral=neutral, share=EXTRA_TIME)
        gap = np.where(gap == 0, more - fewer, gap)
    if level in ("extra_time", "penalties"):
        gap = np.where(gap == 0, np.where(seasons.chance(TIE, *slot, 3)[0] < 0.5, 1, -1), gap)
    return np.where(gap >= 0, better, worse)


def _groups(r: Groups, order: NDArray[np.int64], table: Table, seasons: Seasons, *, week: int, slot: int) -> NDArray[np.int64]:
    """The places of the first of each group, in each season."""
    season, n = np.arange(seasons.sims), r.groups
    seats = np.empty((n, r.clubs // n, seasons.sims), dtype=np.int64)
    for pot in range(r.clubs // n):
        drawn = np.argsort(seasons.chance(GROUP, slot, pot, size=n), axis=0) if pot else np.repeat(np.arange(n)[:, None], seasons.sims, axis=1)
        seats[:, pot] = pot * n + 1 + drawn
    winners = np.empty((n, seasons.sims), dtype=np.int64)
    for g in range(n):
        own = np.zeros((3, seats.shape[1], seasons.sims), dtype=np.int64)
        for k, pairs in enumerate(rounds_of(seats.shape[1], 2)):
            for m, (h, a) in enumerate(pairs):
                gh, ga = seasons.meeting(table.clubs, order[seats[g, h] - 1, season], order[seats[g, a] - 1, season], weeks=week + k // 2, slot=(GROUP, slot, g, k, m))
                for mine, theirs, club in ((gh, ga, h), (ga, gh, a)):
                    own[:, club] += np.stack([np.where(mine > theirs, 3, np.where(mine == theirs, 1, 0)), mine - theirs, mine])
        head = np.zeros_like(own[0])
        head[0] = 1
        winners[g] = seats[g, np.argmax(own[0] * 10**9 + head * 10**8 + (own[1] + 500) * 10**4 + own[2], axis=0), season]
    return winners


def play_off(table: Table, rounds: Sequence[Round], seasons: Seasons, *, first_week: int) -> NDArray[np.int64]:
    """The champion of each season: its row in ``table.clubs``. A round of two matches takes two weeks' end, and one of six (a group), three weeks."""
    order, season = np.argsort(table.place, axis=0, kind="stable"), np.arange(seasons.sims)
    left = np.empty((0, seasons.sims), dtype=np.int64)
    expected: list[int] = []  # the place of who wins each tie of the round before when the better placed wins them all: what a bracket is made with
    week = first_week
    for n, r in enumerate(rounds):
        if isinstance(r, Groups):
            left, week, expected = _groups(r, order, table, seasons, week=week, slot=n), week + 3, list(range(1, r.groups + 1))
            continue
        if isinstance(r, Challenge):
            leader = np.ones(seasons.sims, dtype=np.int64)
            against = np.where(left[0] == 1, 2, left[0])
            left, week = np.where(left[0] == 1, 1, _tie(leader, against, order, table, seasons, legs=2, level=r.level, neutral=False, week=week, slot=(n, 0)))[None, :], week + 1
            continue
        seats = np.concatenate([left, *(np.full((1, seasons.sims), p, dtype=np.int64) for p in r.enter)])
        here, size, seeds = np.sort(seats, axis=0), len(seats), [*expected, *r.enter]
        expected = sorted(seeds)[:size // 2]
        if r.pairs == "seeds":
            one, other = here[:size // 2], here[size // 2:][::-1]
        elif r.pairs == "bracket":
            fixed = seats[np.argsort(seeds)]
            one, other = np.minimum(fixed[:size // 2], fixed[size // 2:][::-1]), np.maximum(fixed[:size // 2], fixed[size // 2:][::-1])
        else:
            at = np.argsort(seasons.chance(TIE, n, size=size), axis=0)
            if r.pairs == "halves":
                at = np.argsort(seasons.chance(TIE, n, size=size // 2), axis=0)
                one, other = here[:size // 2], np.take_along_axis(here[size // 2:], at, axis=0)
            else:
                mixed = np.take_along_axis(here, at, axis=0)
                one, other = np.minimum(mixed[:size // 2], mixed[size // 2:]), np.maximum(mixed[:size // 2], mixed[size // 2:])
        left = np.stack([_tie(one[k], other[k], order, table, seasons, legs=r.legs, level=r.level, neutral=r.neutral, week=week, slot=(n, k)) for k in range(size // 2)])
        week += 1
    return np.asarray(order[left[0] - 1, season], dtype=np.int64)
