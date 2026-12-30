"""BE-158: the daily jobs whose hour came while no worker was running are done by the one that starts (``fbi.ops.made_up``), without a database."""

from __future__ import annotations

import re
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from apps.worker import scheduler
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from fbi.ops import made_up
from fbi.ops.job_book import BOOKED_JOB_TYPES, job_type_of
from fbi.ops.made_up import APART, FIRST, JOBS, Owed, owed, when

AT = datetime(2026, 12, 28, 10, 22, tzinfo=UTC)
DUE = datetime(2026, 12, 28, 10, 0, tzinfo=UTC)
TOMORROW = DUE + timedelta(days=1)
SIX = timedelta(hours=6)
SWEEP = {"player_history_sweep": SIX}
SOURCE = Path(scheduler.__file__).read_text(encoding="utf-8")


def left(**plan: Any) -> dict[str, Any]:
    return {k: v.isoformat() if isinstance(v, datetime) else v for k, v in plan.items()}


def test_the_review_of_the_players_of_28_december_is_owed() -> None:
    """The worker was away from 10:18 to 10:22, and before that from 10:11; the last one had it for 10:00 and this one plans it for tomorrow."""
    assert owed(left(player_history_sweep=DUE), SWEEP, at=AT) == [Owed("player_history_sweep", DUE)]


@pytest.mark.parametrize(("said", "why"), [
    (left(player_history_sweep=TOMORROW), "it ran, and both plan tomorrow's"),
    (left(player_history_sweep=AT + timedelta(minutes=5)), "its hour has not come"),
    (left(player_history_sweep=DUE - timedelta(hours=6)), "six hours is as late as its own clock lets it be"),
    (left(player_history_sweep=None), "the last worker had no hour for it"), ({}, "nor did it have the job"), (left(player_history_sweep="mañana"), "nor a time"),
    (left(player_history_sweep="2026-12-28T10:00:00"), "nor a time of anywhere"), (left(player_history_sweep=7), "nor even a word"),
])
def test_nothing_is_owed(said: dict[str, Any], why: str) -> None:
    assert owed(said, SWEEP, at=AT) == [], why


def test_only_the_jobs_that_are_right_at_any_hour_of_the_day() -> None:
    plan = left(ai_day_close=DUE, pick_pipeline=DUE, ai_learn=DUE, coverage_check=DUE)
    jobs = dict.fromkeys(plan, SIX)
    assert [o.job_id for o in owed(plan, jobs, at=AT)] == ["ai_learn", "coverage_check"]
    assert [o.job_id for o in owed(plan, jobs | {"ai_learn_catch_up": SIX}, at=AT)] == ["coverage_check"], "it has its own catch-up in this start"
    assert owed(plan, {}, at=AT) == [], "its switch is off in this one"


def test_the_oldest_first_and_one_at_a_time_after_the_first_passes() -> None:
    plan = left(match_knowledge_sweep=DUE + timedelta(minutes=15), referee_identity_sweep=DUE - timedelta(minutes=10), player_history_sweep=DUE)
    assert [o.job_id for o in owed(plan, dict.fromkeys(plan, SIX), at=AT)] == ["referee_identity_sweep", "player_history_sweep", "match_knowledge_sweep"]
    assert [when(n, at=AT) - AT for n in range(3)] == [FIRST, FIRST + APART, FIRST + 2 * APART]


def test_every_one_of_them_is_a_job_of_the_worker_with_an_hour_of_its_own() -> None:
    """A renamed job would be lost in silence."""
    for job_id in JOBS:
        found = re.search(rf'id="{job_id}"', SOURCE)
        assert found is not None, job_id
        call = SOURCE[SOURCE.rfind("scheduler.add_job(", 0, found.start()):SOURCE.index("\n    ", found.end())]
        assert '"cron"' in call and "misfire_grace_time" in SOURCE[found.start():found.start() + 200], job_id
    assert {j for j in JOBS if job_type_of(j) != j} == {j for j in JOBS if j.endswith("_sweep")}
    assert {j for j in JOBS if job_type_of(j) == j} - set(BOOKED_JOB_TYPES) == {"research_monitor"}, "which opens its own run"


@pytest.fixture
async def clock(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[AsyncIOScheduler]:
    made = AsyncIOScheduler(timezone="UTC")
    monkeypatch.setattr(scheduler, "_scheduler", made)
    monkeypatch.setattr(scheduler, "_owed", {})
    yield made
    if made.running:
        made.shutdown(wait=False)


async def nothing() -> None: ...


class Events:
    def __init__(self, job_id: str, *times: datetime) -> None:
        self.job_id, self.scheduled_run_times = job_id, list(times)


async def test_a_run_in_progress_says_the_hour_it_was_due_at(clock: AsyncIOScheduler) -> None:
    clock.add_job(nothing, "cron", hour=10, minute=0, id="player_history_sweep", misfire_grace_time=6 * 3600)
    clock.add_job(nothing, "interval", minutes=5, id="notifier")
    clock.start(paused=True)
    before = scheduler._jobs()
    scheduler._on_begun(Events("player_history_sweep", DUE))  # type: ignore[arg-type]
    scheduler._on_begun(Events("notifier", DUE))  # type: ignore[arg-type]
    assert scheduler._jobs() == before | {"player_history_sweep": DUE.isoformat()}, "only a daily one: the next worker would do it again"
    scheduler._on_ended(Events("player_history_sweep"))  # type: ignore[arg-type]
    assert scheduler._jobs() == before


async def test_a_start_never_fails_for_it(clock: AsyncIOScheduler, monkeypatch: pytest.MonkeyPatch) -> None:
    clock.add_job(nothing, "cron", hour=10, minute=0, id="player_history_sweep")
    clock.start(paused=True)
    before = scheduler._jobs()

    def away() -> Any:
        raise OSError("no database")

    monkeypatch.setattr(scheduler, "_connect", away)
    scheduler._make_up(at=AT)
    assert scheduler._jobs() == before


def test_the_plan_is_read_before_it_is_written_over() -> None:
    main = SOURCE[SOURCE.index("async def main()"):]
    assert main.index("scheduler.start()") < main.index("_make_up(at=now())") < main.index(".started(jobs=_jobs())")
    assert main.index("left = _jobs()") < main.index("scheduler.shutdown(wait=True)") < main.index(".stopped(jobs=left)"), "a scheduler that stops forgets its jobs"
    assert made_up.JOBS == JOBS
