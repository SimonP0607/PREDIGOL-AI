"""IA-691: a coach the provider files under two numbers is one man on the bench of his club, and somebody who sat there for him one night is not a new coach."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from typing import Any

import numpy as np
import pytest

from fbi.chronicle import club_sheet_job as job
from fbi.people import one_coach
from fbi.stats import club_history as history
from fbi.stats import club_sheet

from . import club_matches as cm

NOW, BEFORE = cm.league(cm.SEASON), cm.league(cm.SEASON - 1)


@pytest.mark.parametrize(("names", "found"), [
    ({1: {"Marco Rose"}, 2: {"M. Rose"}}, {1: 1, 2: 1}),
    ({1: {"Alaa Abdelaal"}, 2: {"Alaa Abdel Aal"}}, {1: 1, 2: 1}),          # the same name in other pieces
    ({1: {"Hussein Ammouta"}, 2: {"L. Ammouta"}}, {1: 1, 2: 1}),            # one bench, one surname
    ({1: {"Khaled Al Atwi"}, 2: {"Khaled Al Atawi"}}, {1: 1, 2: 1}),        # a letter apart
    ({1: {"K. Dalhoum"}, 2: {"Karim Delhoum"}}, {1: 1, 2: 1}),
    ({1: {"Ahmed Abdelaziz"}, 2: {"Ahmed Abdul Aziz"}}, {1: 1, 2: 1}),
    ({1: {"K. Dalhoum"}, 2: {"Samir Delhoum"}}, {1: 1, 2: 2}),              # another first name
    ({1: {"J. Rossi"}, 2: {"J. Russo"}}, {1: 1, 2: 2}),                     # two letters
    ({1: {"Luis Mora"}, 2: {"Luis Moya"}}, {1: 1, 2: 2}),                   # too short a surname
    ({1: {"Paulo Fonseca"}, 2: {"Rui Borges"}}, {1: 1, 2: 2}),
    ({1: {"M. Silva"}, 2: {"Marco Silva"}, 3: {"M. Silva"}}, {1: 1, 2: 1, 3: 1}),
    ({1: set(), 2: {"Marco Rose"}}, {1: 1, 2: 2})])                         # nobody named him
def test_who_is_who_on_the_bench_of_a_club(names: dict[int, set[str]], found: dict[int, int]) -> None:
    assert one_coach.each_once(sorted(names), names) == found


def test_two_men_born_on_different_days_are_two() -> None:
    names = {1: {"Pedro Martins"}, 2: {"P. Martins"}}
    assert one_coach.each_once([1, 2], names, {1: date(1970, 7, 17), 2: date(1982, 1, 3)}) == {1: 1, 2: 2}
    assert one_coach.each_once([1, 2], names, {1: date(1970, 7, 17)}) == {1: 1, 2: 1}, "and one day alone contradicts nothing"


def test_a_number_that_fits_two_men_is_neither() -> None:
    names, born = {1: {"Diego Alonso"}, 2: {"Daniel Alonso"}, 3: {"D. Alonso"}}, {1: date(1975, 4, 16), 2: date(1981, 2, 1)}
    assert one_coach.each_once([1, 2, 3], names, born) == {1: 1, 2: 2, 3: 3}


def test_each_goes_by_the_number_of_his_newest_sheet() -> None:
    names = {7: {"J. McGlynn"}, 8: {"John McGlynn"}}
    assert one_coach.each_once([8, 7, 8, 7], names) == {8: 8, 7: 8} and one_coach.each_once([7, 8], names) == {7: 7, 8: 7}


@pytest.mark.parametrize(("written", "name"), [
    (["E. Maresca", "Enzo Maresca"], "Enzo Maresca"), (["Torreira da Gama Lima Casado Alexandre", "Alexandre Gama"], "Alexandre Gama"), (["Míchel"], "Míchel"),
    (["R. Ben Shimon", "Ben Shimon Ran"], "Ran Ben Shimon"), (["Ben Shimon Ran"], "Ben Shimon Ran"), (["S. Thompson"], "S. Thompson"), ([], None), (["", "  "], None)])
def test_how_he_is_called(written: list[str], name: str | None) -> None:
    assert one_coach.called(written) == name


def test_a_man_who_sat_for_the_coach_is_not_a_new_coach() -> None:
    nan = float("nan")
    told = [([1, 1, 2, 1, 1], [1, 1, 1, 1, 1]), ([1, 2, 2, 1], [1, 1, 1, 1]), ([1, 2, 2, 2, 1], [1, 2, 2, 2, 1]), ([1, 1, 2], [1, 1, 2]), ([2, 1, 1], [2, 1, 1]),
            ([1, 2, nan, 1], [1, 1, nan, 1]), ([1, 2, 3, 1], [1, 2, 3, 1])]
    for sat, charge in told:
        np.testing.assert_array_equal(history.in_charge(np.array(sat, dtype=np.float64)), np.array(charge, dtype=np.float64))


def test_the_sheet_of_a_club_whose_coach_missed_one_match() -> None:
    mine = [m for m in NOW if 11 in m.clubs]
    away = mine[10]
    side = away.clubs.index(11)
    with_another = [replace(m, coaches=tuple(999 if i == side else c for i, c in enumerate(m.coaches))) if m is away else m for m in NOW]  # type: ignore[arg-type]
    usual, now = (club_sheet.sheets(ms, [], cm.days(NOW), {}, clubs=[11])[11]["tecnico"] for ms in (NOW, with_another))
    assert usual["came_in"] is now["came_in"] is False and now["before"] is None and now["since"] == usual["since"]
    assert (usual["with_him"]["n"], now["with_him"]["n"]) == (18, 17), "the match he did not sit is not his"


def test_the_season_before_still_counts_when_its_last_match_was_sat_by_another() -> None:
    last = max((m for m in BEFORE if 11 in m.clubs), key=lambda m: m.day)
    side = last.clubs.index(11)
    old = [replace(m, coaches=tuple(999 if i == side else c for i, c in enumerate(m.coaches))) if m is last else m for m in BEFORE]  # type: ignore[arg-type]
    days = cm.days(BEFORE, NOW)
    now, before, changed = history.season(NOW, days), history.season(old, days), history.season([replace(m, coaches=(999, 999)) for m in BEFORE], days)
    assert history.restarted(now, before, 11) is None and history.restarted(now, changed, 11) == "tecnico"


def test_the_pass_reads_each_bench_with_its_own_names() -> None:
    rows: list[dict[str, Any]] = [{"home": 1, "away": 2, "kh": 10, "ka": 20}, {"home": 2, "away": 1, "kh": 21, "ka": 11}, {"home": 1, "away": 3, "kh": 11, "ka": None}]
    known = [{"number": n, "name": name, "whole": None, "born": None, "written": written} for n, name, written in (
        (10, "M. Rose", ["M. Rose"]), (11, "Marco Rose", ["M. Rose", "Marco Rose"]), (20, "A. Rose", ["A. Rose"]), (21, "Ion Vidal", ["Ion Vidal"]))]
    who, called = job.benches(rows, known)
    assert who == {(1, 10): 11, (1, 11): 11, (2, 20): 20, (2, 21): 21}, "A. Rose sits on another bench: he is himself"
    assert called == {11: "Marco Rose", 20: "A. Rose", 21: "Ion Vidal"}
