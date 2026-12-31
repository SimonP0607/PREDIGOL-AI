"""The lines of a club against its league (``fbi.stats.club_lines``): how far, with how much error, and what stands out. The same functions told the study what goes on (SA-IA671-CLUB)
and tell the sheet what a club did."""

from __future__ import annotations

from dataclasses import fields, replace
from typing import Any

import numpy as np
import pytest

from fbi.research import protocol
from fbi.stats import club_lines as cl


def sides(n: int, *, club: int = 1, start: float = 0.0, **given: Any) -> cl.Sides:
    """``n`` matches of a club, a week apart; what is not given is the same in all of them."""
    usual: dict[str, Any] = {
        "club": club, "rival": 9, "match": np.arange(n), "day": start + 7.0 * np.arange(n), "home": np.arange(n) % 2 == 0, "points": 1.0, "scored": 1.0, "conceded": 1.0, "half": 1.0,
        "corners": 10.0, "cards": 4.0, "xf": 1.4, "xa": 1.4, "first": 0.0, "reds": 0.0, "rest": 7.0, "third": cl.MIDDLE, "weight": 1.0}
    kinds = {"club": np.int64, "rival": np.int64, "match": np.int64, "home": np.bool_, "third": np.int64}
    return cl.Sides(**{f.name: np.broadcast_to(np.asarray(given.get(f.name, usual[f.name]), dtype=kinds.get(f.name, np.float64)), (n,)).copy() for f in fields(cl.Sides)})


def join(*parts: cl.Sides) -> cl.Sides:
    return cl.Sides(**{f.name: np.concatenate([getattr(p, f.name) for p in parts]) for f in fields(cl.Sides)})


def spec(key: str, league: cl.Sides | None = None) -> cl.Spec:
    return next(s for s in (*cl.FIXED, *cl.CASES, cl.POINTS, cl.EVEN, *(cl.specs(league) if league is not None else ())) if s.key == key)


def seen(key: str, club: cl.Sides, league: cl.Sides) -> cl.Seen:
    found = cl.seen(spec(key, league), club, league)
    assert found is not None
    return found


# ── what stands out ───────────────────────────────────────────────────────────────────────────────

def test_a_share_is_measured_against_its_league_with_the_error_of_those_matches() -> None:
    club = sides(20, scored=np.array([3.0] * 15 + [0.0] * 5))
    league = join(club, sides(80, club=2, scored=np.array([3.0] * 35 + [0.0] * 45)))
    s = seen("over_2_5", club, league)
    assert (s.value, s.normal, s.n) == (0.75, 0.5, 20) and s.error == pytest.approx((0.25 / 20) ** 0.5) and s.distance == pytest.approx(0.25)


@pytest.mark.parametrize(("over", "stands"), [
    ([1] * 9 + [0] + [1] * 9 + [0], True),        # both halves say it
    ([1] * 10 + [1] * 4 + [0] * 6, False),        # the second half does not
    ([1] * 6 + [0] * 4 + [1] * 6 + [0] * 4, False)])  # both do, and it is not far enough
def test_it_stands_out_when_it_is_far_and_both_halves_say_so(over: list[int], stands: bool) -> None:
    club = sides(20, scored=np.where(np.array(over) == 1, 3.0, 0.0))
    league = sides(200, club=2, scored=np.array([3.0, 0.0] * 100))
    assert seen("over_2_5", club, league).stands_out is stands


def test_without_the_matches_it_needs_there_is_no_line() -> None:
    league = sides(100, club=2, scored=np.array([3.0, 0.0] * 50))
    assert cl.seen(spec("over_2_5"), sides(9, scored=3.0), league) is None and cl.seen(spec("over_2_5"), sides(10, scored=3.0), league) is not None
    unknown = replace(sides(20), xf=np.full(20, np.nan))
    assert cl.seen(spec("xg_for"), unknown, league) is None, "what nobody measured is not a zero"


def test_old_matches_count_less_in_the_mean_and_in_how_many_they_are() -> None:
    old, new = sides(10, scored=3.0, weight=0.25), sides(10, start=70.0, scored=0.0)
    s = seen("over_2_5", join(old, new), sides(100, club=2, scored=np.array([3.0, 0.0] * 50)))
    assert s.value == pytest.approx(2.5 / 12.5) and s.n == pytest.approx(12.5 ** 2 / (10 * 0.0625 + 10))


def test_a_condition_is_what_the_club_does_there_beyond_what_it_does_always() -> None:
    """A good club wins more against anybody: only what it adds against the top third, over what its league adds, is a line."""
    club = sides(20, points=3.0, third=np.array([cl.TOP] * 10 + [cl.BOTTOM] * 10))
    league = sides(200, club=2, points=np.array([0.0, 3.0] * 100), third=np.array([cl.TOP, cl.BOTTOM] * 100))
    s = seen("top_third", club, league)
    assert (s.value, s.normal, s.distance) == (0.0, -1.5, 1.5) and s.n == 10


def test_a_case_is_what_the_club_takes_there_against_what_its_league_takes_there() -> None:
    """The same club: against the top third it takes three points a match where its league takes none (IA-690)."""
    club = sides(20, points=3.0, third=np.array([cl.TOP] * 10 + [cl.BOTTOM] * 10))
    league = sides(200, club=2, points=np.array([0.0, 3.0] * 98 + [3.0, 3.0, 3.0, 3.0]), third=np.array([cl.TOP, cl.BOTTOM] * 100))
    s = seen("against_alto", club, league)
    assert (s.value, s.normal, s.n) == (3.0, 0.06, 10) and s.stands_out
    assert seen("against_bajo", club, league).distance == 0.0, "and against the bottom third, what everybody does"
    few = sides(20, points=3.0, third=np.array([cl.TOP] * 4 + [cl.BOTTOM] * 16))
    assert cl.seen(spec("against_alto"), few, league) is None and cl.seen(spec("against_medio"), club, league) is None, "four matches say nothing, and none neither"


def test_home_against_away_is_one_line() -> None:
    club = sides(20, points=np.array([3.0, 0.0] * 10))
    s = seen("home_away", club, sides(200, club=2, points=np.array([2.0, 1.0] * 100)))
    assert (s.value, s.normal, s.distance) == (3.0, 1.0, 2.0) and s.stands_out


def test_the_change_of_form_is_the_last_five_against_the_ones_before() -> None:
    club = sides(20, xf=np.array([1.0] * 15 + [2.0] * 5))
    s = seen("xg_for_change", club, sides(20, club=2, xf=np.tile([1.0, 2.0], 10)))
    assert s.n == cl.LAST and s.value == pytest.approx(1.0) and s.stands_out


def test_a_man_is_missed_from_zero() -> None:
    """The league has no normal for one man."""
    started = np.array([True, True, True, False] * 5)
    club = sides(20, points=np.where(started, 3.0, 0.0))
    s = cl.absent(cl.without(started, np.ones(20, dtype=np.bool_)), club, sides(200, club=2, points=np.array([0.0, 3.0] * 100)))
    assert s is not None and (s.value, s.normal, s.n) == (-3.0, 0.0, 5) and s.stands_out
    assert cl.absent(cl.without(np.array([True] * 17 + [False] * 3), np.ones(20, dtype=np.bool_)), club, club) is None, "three absences say nothing"


def test_the_levels_of_corners_and_cards_are_the_ones_of_the_league() -> None:
    league = sides(101, club=2, corners=np.arange(101, dtype=np.float64), cards=np.nan)
    found = {s.key: s for s in cl.specs(league)}
    assert "corners_high" in found and "cards_high" not in found, "a league nobody counts the cards of has no line of cards"
    assert found["corners_high"].value(sides(1, corners=51.0))[0] == 1 and found["corners_high"].value(sides(1, corners=50.0))[0] == 0


def test_the_table_is_of_these_matches_and_a_rival_without_one_stands_nowhere() -> None:
    clubs = [sides(4, club=c, points=float(p), scored=float(g)) for c, p, g in ((1, 3, 1), (2, 3, 2), (3, 1, 1), (4, 1, 1), (5, 0, 0), (6, 0, 1))]
    thirds = cl.table(join(*clubs))
    assert thirds == {2: cl.TOP, 1: cl.TOP, 3: cl.MIDDLE, 4: cl.MIDDLE, 6: cl.BOTTOM, 5: cl.BOTTOM}
    assert list(cl.place(replace(sides(2), rival=np.array([2, 77])), thirds).third) == [cl.TOP, cl.NOWHERE]


# ── what was proved ───────────────────────────────────────────────────────────────────────────────

def test_only_the_chances_were_proved_to_go_on() -> None:
    """The pass mark was written before the data were looked at: what remains is 0.50 or more, and its interval starts at 0.30 or more."""
    assert set(cl.PROVEN) == {"xg_for", "xg_against"}
    assert all(low >= 0.30 and remains >= 0.50 and low < remains < high for remains, low, high in cl.PROVEN.values())
    assert "0,50 o más" in protocol.SA_IA671.pass_rule and "0,30 o más" in protocol.SA_IA671.pass_rule


def test_the_lines_the_study_did_not_ask_about_can_never_be_a_tendency() -> None:
    asked = {s.key for s in cl.FIXED} | set(cl.MANY)
    assert len(cl.CASES) == 9 and not {s.key for s in cl.CASES} & (asked | set(cl.PROVEN))


def test_what_comes_after_is_measured_the_same_way() -> None:
    """The study's other half: the same line in the matches that followed, against the league of those days."""
    club, league = sides(10, xf=2.0), sides(50, club=2, xf=1.5)
    after = cl.later(spec("xg_for"), club, league, club, league)
    assert after == cl.After(0.5, 10) and cl.later(spec("xg_for"), sides(3, xf=2.0), league, club, league) is None
