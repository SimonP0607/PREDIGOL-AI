"""IA-392: the daily alarm of the readers' chronicle coverage and its cost (``fbi.ops.coverage_alarm``) - a closed Bogotá day judged
against what the plan asks, each alarm with its words."""

from __future__ import annotations

from typing import Any

from fbi.ops import coverage_alarm
from fbi.ops.coverage_alarm import judge

CAUSES = ("no_packet", "taken_back", "refused", "invalid", "no_story", "never_tried")


def day(eligible: int, told: int, *, never: int = 0, cost_per_told: float | None = 0.0063) -> dict[str, Any]:
    """A day as ``chronicle_coverage.summary`` gives it."""
    not_told = dict.fromkeys(CAUSES, 0) | {"refused": eligible - told - never, "never_tried": never}
    return {"day": "2026-12-14", "eligible": eligible, "told": told, "not_told": not_told, "cost_per_told": cost_per_told}


WEEK = [day(100, 97, cost_per_told=c) for c in (0.0061, 0.0064, 0.0063, 0.0066, 0.0060, 0.0065)]


def test_a_good_day_has_no_alarm() -> None:
    """The 13-dic-2026 as the code counted it: 153 of 155 told, none never tried, the usual cost."""
    assert judge(day(155, 153), WEEK) == []
    assert judge(day(0, 0), WEEK) == [], "a day with no match has no alarm"


def test_fewer_than_ninety_five_in_a_hundred_told_is_an_alarm() -> None:
    assert judge(day(100, 95), WEEK) == [], "the floor itself is not short of it"
    got = judge(day(288, 143), WEEK)
    assert [a.key for a in got] == ["coverage_low"]
    assert got[0].text_es == "143 de 288 partidos con crónica aceptada antes del pitido (50%; el mínimo es el 95%)", \
        "the 5-dic-2026, when the readers' daily ceiling was spent"


def test_a_match_the_job_never_reached_is_an_alarm() -> None:
    got = judge(day(100, 98, never=1), WEEK)
    assert [(a.key, a.text_es) for a in got] == [("never_tried", "1 partido con historia que el trabajo nunca intentó")]
    assert judge(day(100, 97, never=3), WEEK)[0].text_es == "3 partidos con historia que el trabajo nunca intentó"


def test_a_cost_per_match_told_twice_the_usual_is_an_alarm_once_there_is_a_usual() -> None:
    usual = 0.00630  # the median of WEEK
    assert judge(day(100, 97, cost_per_told=2 * usual), WEEK) == [], "twice the median is not above it"
    got = judge(day(100, 97, cost_per_told=0.0140), WEEK)
    assert [a.key for a in got] == ["cost_high"]
    assert got[0].text_es == "US$ 0.0140 por partido con crónica, más de 2 veces la mediana de los 6 días anteriores (US$ 0.0063)"
    assert judge(day(100, 97, cost_per_told=0.0140), WEEK[:coverage_alarm.MIN_DAYS_BEFORE - 1]) == [], \
        "fewer days with a cost than MIN_DAYS_BEFORE: no usual to read it against"
    assert judge(day(100, 97, cost_per_told=None), WEEK) == [], "a day that told nothing has no cost per match told"


def test_every_alarm_of_a_bad_day_is_said() -> None:
    got = judge(day(100, 80, never=5, cost_per_told=0.02), WEEK)
    assert [a.key for a in got] == ["coverage_low", "never_tried", "cost_high"]
