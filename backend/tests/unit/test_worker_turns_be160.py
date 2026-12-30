"""BE-160: a job that computes does not hold the ones that wait for the database: the worker's jobs take shorter turns."""

from __future__ import annotations

import asyncio
import contextlib
import sys
from collections.abc import Iterator

import pytest
from apps.worker import scheduler

PYTHONS_OWN = 0.005


@pytest.fixture(autouse=True)
def the_turns_of_the_other_tests_stay() -> Iterator[None]:
    before = sys.getswitchinterval()
    sys.setswitchinterval(PYTHONS_OWN)
    yield
    sys.setswitchinterval(before)


def test_the_worker_shortens_the_turns_before_anything_else_starts(monkeypatch: pytest.MonkeyPatch) -> None:
    turns_at_the_lock: list[float] = []

    class AnotherWorkerHasIt:
        @staticmethod
        def acquire(_url: str) -> None:
            turns_at_the_lock.append(sys.getswitchinterval())

    monkeypatch.setattr(scheduler, "WorkerLock", AnotherWorkerHasIt)
    monkeypatch.setattr(scheduler, "_connect", lambda: contextlib.nullcontext(object()))
    monkeypatch.setattr(scheduler, "holder", lambda _conn: None)
    with pytest.raises(SystemExit) as left:
        asyncio.run(scheduler.main())
    assert left.value.code == scheduler.EXIT_ANOTHER_WORKER
    assert turns_at_the_lock == [pytest.approx(scheduler.TURN_SECONDS)]
    assert scheduler.TURN_SECONDS < PYTHONS_OWN
