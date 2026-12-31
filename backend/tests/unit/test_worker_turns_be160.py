"""BE-160: a job that computes does not hold the ones that wait for the database: the worker's jobs take shorter turns."""

from __future__ import annotations

import asyncio
import contextlib
import gc
import sys
from collections.abc import Iterator

import pytest
from apps.worker import scheduler

from fbi.core import turns

PYTHONS_OWN = 0.005


@pytest.fixture(autouse=True)
def the_turns_of_the_other_tests_stay() -> Iterator[None]:
    before, sweep = sys.getswitchinterval(), gc.get_threshold()
    sys.setswitchinterval(PYTHONS_OWN)
    gc.set_threshold(700, 10, 10)
    yield
    sys.setswitchinterval(before)
    gc.set_threshold(*sweep)


def test_the_worker_shortens_the_turns_before_anything_else_starts(monkeypatch: pytest.MonkeyPatch) -> None:
    turns_at_the_lock: list[float] = []
    sweep_at_the_lock: list[int] = []

    class AnotherWorkerHasIt:
        @staticmethod
        def acquire(_url: str) -> None:
            turns_at_the_lock.append(sys.getswitchinterval())
            sweep_at_the_lock.append(gc.get_threshold()[0])

    monkeypatch.setattr(scheduler, "WorkerLock", AnotherWorkerHasIt)
    monkeypatch.setattr(scheduler, "_connect", lambda: contextlib.nullcontext(object()))
    monkeypatch.setattr(scheduler, "holder", lambda _conn: None)
    with pytest.raises(SystemExit) as left:
        asyncio.run(scheduler.main())
    assert left.value.code == scheduler.EXIT_ANOTHER_WORKER
    assert turns_at_the_lock == [pytest.approx(turns.TURN_SECONDS)]
    assert turns.TURN_SECONDS < PYTHONS_OWN
    assert sweep_at_the_lock == [turns.SWEEP_EVERY] and gc.isenabled(), "it sweeps less often, and goes on sweeping"
