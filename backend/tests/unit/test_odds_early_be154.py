"""BE-154: the prices of a match from T-14 d (``FBI_ODDS_EARLY``), through the refreshes that only feed the book."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from itertools import pairwise

import pytest

from fbi.core.config.odds import OddsCaptureSettings
from fbi.odds import freshness
from fbi.odds.book_refresh import Candidate, plan, refresh_only_points
from fbi.odds.freshness import early_points, price_state, refresh_points, schedule
from fbi.odds.quote_current import BOOK_LOOKBACK, LOOKBACK

KO = datetime(2027, 1, 16, 20, 0, tzinfo=UTC)
WINDOWS = (4320, 2880, 1440, 720, 360, 180)
TOL = 45


def test_the_early_points_run_from_t_14_days_to_t_72_hours_and_never_ask_a_model_window() -> None:
    points = early_points()
    assert points[0] == 14 * 1440 and points[-1] == 4320 + 360
    assert len(points) == 14 + 16 and list(points) == sorted(points, reverse=True)
    steps = [a - b for a, b in pairwise(points)]
    assert steps == [720] * 14 + [360] * 15, "every 12 hours down to T-7 d, and every 6 from there"
    assert not set(points) & set(WINDOWS)


def test_without_the_switch_nothing_changes() -> None:
    assert refresh_points() == refresh_points(early=False) and refresh_points()[0] == 4320
    assert schedule(WINDOWS, refreshes=True) == refresh_points()
    assert refresh_only_points(WINDOWS)[0] == 4140
    assert refresh_only_points(WINDOWS, early=True) == (*early_points(), *refresh_only_points(WINDOWS))
    assert schedule(WINDOWS, refreshes=False, early=True) == WINDOWS, "the early points are the refreshes': without them there are none"


@pytest.mark.parametrize(("book", "refresh", "early", "on"), [
    ("1", "1", "1", True), ("1", "1", "on", True), ("1", "1", "0", False), ("1", "0", "1", False), ("0", "1", "1", False), ("1", "1", "maybe", False)])
def test_it_runs_only_while_the_refreshes_do(book: str, refresh: str, early: str, on: bool) -> None:
    assert OddsCaptureSettings(odds_book=book, odds_book_refresh=refresh, odds_early=early).early_enabled is on


def test_it_is_off_by_default() -> None:
    cfg = OddsCaptureSettings(_env_file=None)  # type: ignore[call-arg]
    assert cfg.odds_early == "0" and cfg.early_enabled is False


def test_a_match_ten_days_away_is_asked_twice_a_day_and_after_the_near_ones() -> None:
    points = refresh_only_points(WINDOWS, early=True)
    at = KO - timedelta(days=10, minutes=-5)
    far = Candidate(1, 9001, KO, "NS", None, True)
    near = Candidate(2, 9002, at + timedelta(minutes=235), "NS", at - timedelta(hours=1), True)
    assert [(t.fixture_id, t.point) for t in plan([far, near], at=at, points=points, tolerance=TOL)] == [(2, 240), (1, 14_400)]
    asked = Candidate(1, 9001, KO, "NS", KO - timedelta(days=10), True)
    assert plan([asked], at=at, points=points, tolerance=TOL) == [], "asked at the point: done until the next one, 12 hours later"
    assert [t.point for t in plan([asked], at=at + timedelta(hours=12), points=points, tolerance=TOL)] == [13_680]


def test_a_price_of_this_morning_is_current_ten_days_before_and_one_of_two_days_ago_is_not() -> None:
    points = schedule(WINDOWS, refreshes=True, early=True)
    now = KO - timedelta(days=10)

    def state(hours_ago: float) -> str:
        return price_state(checked_at=now - timedelta(hours=hours_ago), kickoff_at=KO, now=now, points=points, tolerance=TOL)

    assert state(11) == "current" and state(48) == "stale"


def test_the_book_looks_back_as_far_as_the_first_early_point() -> None:
    assert timedelta(minutes=freshness.EARLY_FROM) < BOOK_LOOKBACK
    assert timedelta(minutes=max(WINDOWS)) < LOOKBACK < BOOK_LOOKBACK, "the capture's reading keeps its own"
