"""IA-265: the press search the eve of the match for priority group 1 - its switch, its window and its choice (pure)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fbi.ai import eve_research as eve
from fbi.ai.day import DayFixture
from fbi.ops import flow, run_watchdog


def fx(i: int, league: int | None, *, market: bool = True, hours: int = 20) -> DayFixture:
    return DayFixture(i, datetime(2031, 6, 16, hours, tzinfo=UTC), 1, "x", None, 1, "A", "B", market, None, 5, 1.0, False, league)


def test_born_off_and_only_on_turns_it_on() -> None:
    assert eve.mode({}) == "off" and eve.mode({eve.SWITCH: "shadow"}) == "off" and eve.mode({eve.SWITCH: "on"}) == "on"


def test_the_window_is_the_eve_afternoon_and_evening_in_bogota() -> None:
    assert not eve.in_window(datetime(2031, 6, 15, 16, 59, tzinfo=UTC))  # 11:59 Bogotá
    assert eve.in_window(datetime(2031, 6, 15, 17, 0, tzinfo=UTC))       # 12:00
    assert eve.in_window(datetime(2031, 6, 16, 4, 30, tzinfo=UTC))       # 23:30
    assert not eve.in_window(datetime(2031, 6, 16, 4, 31, tzinfo=UTC))   # 23:31


def test_only_group_one_with_a_market_not_searched_today_nearest_first_and_bounded() -> None:
    fixtures = [fx(1, 39, hours=21), fx(2, 39, hours=19), fx(3, 39, market=False), fx(4, 71), fx(5, None), fx(6, 2, hours=22)]
    chosen = eve.eligible(fixtures, searched={6})
    assert [f.fixture_id for f in chosen] == [2, 1], "Premier League with a market; Brazil, no market, unknown and searched are out"
    many = [fx(100 + i, 39, hours=10 + i % 10) for i in range(20)]
    assert len(eve.eligible(many, searched=set())) == eve.MAX_PER_RUN


def test_with_the_research_order_on_the_primera_a_of_colombia_is_searched_the_eve_too_ia388() -> None:
    fixtures = [fx(1, 239, hours=23), fx(2, 39, hours=19), fx(3, 239, market=False), fx(4, 71), fx(5, 239, hours=21)]
    assert [f.fixture_id for f in eve.eligible(fixtures, searched=set())] == [2], "with the order off, group 1 only, as it was"
    chosen = eve.eligible(fixtures, searched={5}, extra=eve.EXTRA)
    assert [f.fixture_id for f in chosen] == [2, 1], "Colombia with a market and not searched today; Brazil and no market stay out"
    assert frozenset({239}) == eve.EXTRA, "the owner's additions to level A (D2): the Primera A of Colombia"


def test_the_run_passes_the_additions_only_with_the_research_order_on_ia388() -> None:
    import inspect

    text = inspect.getsource(eve.run)
    assert "extra=EXTRA if settings.research_order else frozenset()" in text


def test_with_the_research_order_on_a_priority_match_is_searched_the_eve_before_it_has_a_price_ia400() -> None:
    fixtures = [fx(1, 239, market=False, hours=23), fx(2, 39, market=False, hours=19), fx(3, 71, market=False), fx(4, 239, hours=21)]
    assert [f.fixture_id for f in eve.eligible(fixtures, searched=set(), extra=eve.EXTRA)] == [4], "with a market only, as IA-388 left it"
    chosen = eve.eligible(fixtures, searched=set(), extra=eve.EXTRA, need_market=False)
    assert [f.fixture_id for f in chosen] == [2, 4, 1], "group 1 and the Primera A without a price; Brazil stays out (not group 1)"
    import inspect

    assert "need_market=not settings.research_order" in inspect.getsource(eve.run), "only with the research order on"


def test_the_job_is_registered_where_a_job_must_be() -> None:
    assert eve.JOB in run_watchdog.JOB_TIMEOUTS and eve.JOB in {j for jobs in flow.STAGE_JOBS.values() for j in jobs}
    assert frozenset({1}) == eve.GROUPS and eve.WINDOW_FROM < eve.WINDOW_UNTIL
    assert timedelta(minutes=eve.EVERY_MINUTES) <= timedelta(hours=1)
