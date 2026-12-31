"""BE-163: nobody waits for a query of a hundred thousand rows to be read to the end - the worker's jobs and the API take turns while the rows arrive."""

from __future__ import annotations

import gc
import sys
from collections.abc import Iterator
from typing import Any

import psycopg
import pytest
from apps.worker import scheduler
from fastapi.testclient import TestClient

from fbi.api import deps
from fbi.api.app import create_app
from fbi.core.turns import SWEEP_EVERY, TURN_SECONDS, InTurns


@pytest.fixture(autouse=True)
def the_turns_of_the_other_tests_stay() -> Iterator[None]:
    before, sweep = sys.getswitchinterval(), gc.get_threshold()
    sys.setswitchinterval(0.005)
    gc.set_threshold(700, 10, 10)
    yield
    sys.setswitchinterval(before)
    gc.set_threshold(*sweep)


def test_the_connections_of_the_worker_and_of_the_api_read_in_turns(monkeypatch: pytest.MonkeyPatch) -> None:
    asked: list[Any] = []
    monkeypatch.setattr(psycopg, "connect", lambda *_a, **kw: asked.append(kw["cursor_factory"]))
    monkeypatch.setattr(deps, "ConnectionPool", lambda *_a, **kw: asked.append(kw["kwargs"]["cursor_factory"]))
    monkeypatch.setattr(deps, "_POOLS", {})
    monkeypatch.setenv("FBI_API_DB_POOL_MAX", "2")
    scheduler._connect()
    deps.read_only_connection()
    deps.read_pool()
    assert asked == [InTurns, InTurns, InTurns]


def test_the_api_takes_short_turns_from_its_start() -> None:
    with TestClient(create_app()):
        assert sys.getswitchinterval() == pytest.approx(TURN_SECONDS) and gc.get_threshold()[0] == SWEEP_EVERY
