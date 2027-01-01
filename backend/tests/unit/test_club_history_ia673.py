"""The matches of a season from the side of each club, and the season before (``fbi.stats.club_history``)."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from fbi.stats import club_history as history
from fbi.stats import club_lines as cl

from . import club_matches as cm

NOW, BEFORE = cm.league(cm.SEASON), cm.league(cm.SEASON - 1)
DAYS = cm.days(BEFORE, NOW)


def seasons(now: list[history.Played] = NOW, before: list[history.Played] = BEFORE) -> tuple[history.Season, history.Season]:
    return history.placed(history.season(now, DAYS)), history.placed(history.season(before, DAYS))


def one(**given: object) -> history.Season:
    base = history.Played(match=1, day=100.0, clubs=(1, 2), goals=(2, 1), half=(1, 0), corners=(6.0, 3.0), cards=(1.0, 4.0), chances=(1.7, 0.6), first="away", reds=(0, 1), coaches=(7, None),
                          starters=(frozenset({1, 2}), frozenset()))
    return history.season([replace(base, **given)], {1: [90.0, 97.0, 100.0, 104.0], 2: [100.0]})  # type: ignore[arg-type]


# ── a match from its two sides ────────────────────────────────────────────────────────────────────

def test_each_match_is_seen_from_its_two_sides() -> None:
    s = one()
    home, away = s.sides.take(s.rows_of(1)), s.sides.take(s.rows_of(2))
    assert [(x.points[0], x.scored[0], x.conceded[0], x.xf[0], x.xa[0], x.first[0], x.reds[0]) for x in (home, away)] == [(3.0, 2.0, 1.0, 1.7, 0.6, -1.0, 0.0), (0.0, 1.0, 2.0, 0.6, 1.7, 1.0, 1.0)]
    assert home.corners[0] == away.corners[0] == 9.0 and home.cards[0] == 5.0 and home.half[0] == 1.0 and bool(home.home[0]) and not away.home[0]
    assert list(s.coach) == [7.0, pytest.approx(float("nan"), nan_ok=True)] and s.men == (frozenset({1, 2}), frozenset())


def test_the_rest_is_since_its_last_match_of_any_competition() -> None:
    s = one()
    assert s.sides.rest[s.rows_of(1)[0]] == 3.0 and np.isnan(s.sides.rest[s.rows_of(2)[0]]), "the first match anybody knows of has no rest"


def test_what_nobody_says_is_not_a_zero() -> None:
    s = one(half=None, corners=None, cards=None, chances=None, first=None, reds=None).sides
    assert all(np.isnan(getattr(s, name)).all() for name in ("half", "corners", "cards", "xf", "xa", "first", "reds"))
    assert list(one(goals=(0, 0), first=None).sides.first) == [0.0, 0.0], "nobody scored first in a match without goals, and that is known"


def test_a_rival_stands_where_the_table_of_these_matches_puts_it() -> None:
    now, _ = seasons()
    thirds = cl.table(now.sides)
    assert sorted(thirds.values()) == [cl.TOP] * 3 + [cl.MIDDLE] * 4 + [cl.BOTTOM] * 3 and thirds[11] == cl.TOP and thirds[99] == cl.BOTTOM
    assert all(thirds[int(r)] == t for r, t in zip(now.sides.rival, now.sides.third, strict=True))


# ── the season before ─────────────────────────────────────────────────────────────────────────────

def test_the_season_before_counts_half_as_much_every_six_months() -> None:
    now, before = seasons()
    s = history.seen(now, before, 11)
    when = now.sides.day[now.rows_of(11)[-1]]
    assert (s.old, s.restart, len(s.club)) == (18, None, 36) and len(s.men) == 36 and list(s.club.weight[18:]) == [1.0] * 18
    assert list(s.club.weight[:18]) == pytest.approx([0.5 ** ((when - d) / 182.6) for d in s.club.day[:18]]) and s.club.weight[0] < 0.25
    assert len(s.league) == 2 * len(now) and s.league.weight.max() == 1.0


@pytest.mark.parametrize(("club", "why"), [(11, None), (22, "tecnico"), (33, "jugadores")])
def test_it_starts_again_with_another_coach_or_with_other_men(club: int, why: str | None) -> None:
    now, before = seasons()
    s = history.seen(now, before, club)
    assert s.restart == why and (s.old == 0) is (why is not None) and len(s.club) == (36 if why is None else 18)


def test_a_coach_nobody_named_changes_nothing() -> None:
    now, before = seasons([replace(m, coaches=(None, None)) for m in NOW])
    assert history.restarted(now, before, 22) is None and history.restarted(now, before, 33) == "jugadores"


def test_without_the_line_ups_of_before_only_the_coach_can_be_asked() -> None:
    now, before = seasons(before=[replace(m, starters=(frozenset(), frozenset())) for m in BEFORE])
    assert history.restarted(now, before, 33) is None and history.restarted(now, before, 22) == "tecnico"


def test_a_club_that_has_just_come_up_has_no_season_before() -> None:
    now, _ = seasons()
    without = history.placed(history.season([m for m in BEFORE if 11 not in m.clubs], DAYS))
    s = history.seen(now, without, 11)
    assert (s.old, s.restart, len(s.club)) == (0, None, 18) and history.seen(now, None, 11).old == 0
