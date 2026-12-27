"""IA-600: what a reader's page gets of each man who starts: the lines in a fixed order, the half line told as «so many or more», and the version the API reads is
the one that says it."""

from __future__ import annotations

from decimal import Decimal

import pytest

from fbi.api import switches, wellbeing_routes
from fbi.api.services import starters as svc
from fbi.familylevel import starters


def test_the_api_reads_what_the_pass_says() -> None:
    assert starters.VERSION == svc.VERSION and tuple(starters.STATS) == svc.STATS
    assert set(starters.POSITIONS) - {"?"} == set(svc.POSITIONS), "a position nobody knows is not told"


def test_the_lines_come_in_a_fixed_order_and_say_how_many_or_more() -> None:
    said = [{"stat": "fouls", "p_over": {"1.5": 0.2541, "0.5": 0.5634}}, {"stat": "goals", "p_over": {"0.5": 0.31019, "1.5": 0.0042}}]
    got = [(x.stat, x.at_least, x.probability, x.pct) for x in svc.lines_of([dict(r) for r in said])]
    assert got == [("goals", 1, 0.3102, 31), ("goals", 2, 0.0042, 0), ("fouls", 1, 0.5634, 56), ("fouls", 2, 0.2541, 25)]
    assert svc.lines_of([]) == []
    assert svc.lines_of([{"stat": "cards", "p_over": {"0.5": Decimal("0.155")}}])[0].pct == 16


def test_it_is_closed_until_the_owner_says_so(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(switches.STARTERS_READERS, raising=False)
    assert not switches.starters_on()
    monkeypatch.setenv(switches.STARTERS_READERS, "on")
    assert switches.starters_on()


def test_a_reader_of_only_football_is_the_page_s_to_decide_as_with_the_forecast() -> None:
    for route in ("/matches/7893/starters", "/matches/7893/forecast"):
        assert wellbeing_routes.mixed("GET", route) and not wellbeing_routes.blocked("GET", route)
