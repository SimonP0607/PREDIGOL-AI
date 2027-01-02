"""IA-731: of each match that is over, what its page said last before the kick-off and how it ended (``fbi.parlays.one_match``), on a real database."""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from typing import Any

import psycopg
import pytest
from psycopg.rows import dict_row
from scripts import forward_tests

from fbi.core.calendar import local_day
from fbi.forecasting import match_forecast as mf
from fbi.parlays import one_match
from tests.integration.test_match_forecast import AT, World, world  # noqa: F401

pytestmark = pytest.mark.integration

KICKOFF = AT + timedelta(hours=5)
CAPTURE = AT - timedelta(hours=2)
Ended = Callable[[int, int, int], None]


@pytest.fixture()
def match(world: World) -> int:  # noqa: F811
    """A match of this evening with its model, its champions and the prices of two hours ago."""
    fid = world.fixture(KICKOFF)
    world.predict_all(fid, "dixon_coles")
    for market in ("1X2", "OU"):
        world.champion(market, "dixon_coles", "logit2", {"a": 0.0, "b": -0.2, "c": 1.2})
    world.consensus(fid, "1X2", "0", {"Home": 0.50, "Draw": 0.27, "Away": 0.23}, as_of=CAPTURE)
    world.consensus(fid, "OU", "2.5", {"Over": 0.56, "Under": 0.44}, as_of=CAPTURE)
    return fid


@pytest.fixture()
def ended(world: World) -> Ended:  # noqa: F811
    def _ended(fid: int, home: int, away: int) -> None:
        world.db.execute("UPDATE core.fixtures SET status_group = 'finished', status_short = 'FT' WHERE id = %s", (fid,))
        world.db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, settled_at) VALUES (%s, %s, %s, %s)", (fid, home, away, KICKOFF + timedelta(hours=2)))
    return _ended


def read(db: psycopg.Connection[Any]) -> list[one_match.Played]:
    return one_match.read(db, since=AT - timedelta(days=10), until=AT + timedelta(days=10))


def test_it_is_what_the_page_said_last_before_the_kick_off_and_the_score_of_the_ninety_minutes(world: World, match: int, ended: Ended, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    world.write(match)
    page = {(r["market_key"], r["selection"]): float(r["p"]) for r in world.stored(match) if r["version"] == mf.VERSION}
    world.write(match, KICKOFF + timedelta(minutes=5))
    assert read(world.db) == [], "it has not been played"
    ended(match, 2, 1)
    (found,) = read(world.db)
    assert found.result == pytest.approx((page["1X2", "Home"], page["1X2", "Draw"], page["1X2", "Away"])) and found.over == pytest.approx(page["OU", "Over"])
    assert (found.fixture_id, found.day, found.home, found.away, found.favourite_at_home) == (match, local_day(KICKOFF), 2, 1, True)
    monkeypatch.setattr(one_match, "SINCE", local_day(KICKOFF))
    (of,) = [t for t in forward_tests.TESTS if t.protocol == one_match.PROTOCOL]
    with world.db.cursor(row_factory=dict_row) as cur:
        seen = of.read(cur.connection, KICKOFF + timedelta(days=1))
    assert (seen.have, seen.days, seen.judge(0), seen.judge(1)) == (1, 1, None, None)


def test_a_match_whose_page_had_no_figure_when_it_began_is_left_out(world: World, match: int, ended: Ended) -> None:  # noqa: F811
    world.write(match)
    world.write(match, KICKOFF - timedelta(minutes=20))
    last = {r["calibration"] for r in world.stored(match) if r["version"] == mf.VERSION and r["market_key"] == "1X2" and r["known_at"] > AT}
    assert last == {"UNCALIBRATED"}, "its prices were over six hours old"
    ended(match, 0, 0)
    assert read(world.db) == []
