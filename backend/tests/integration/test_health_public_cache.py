"""SEG-009 (H-API-01 / H-REN-01 of the audit of 18 Nov 2026): the public /health costs the database at most one reading
per process and period, whatever the traffic.

Every request used to open a connection of its own and run the health queries (about 340 ms of database each in
production), on a public path: anybody could spend PostgreSQL's connections and time at will. The answer keeps its shape
- the monitors (bin/healthcheck.sh, the deploy's smoke step, the container's healthcheck) read `status` and each
part's `status` - and comes from the process's reading of the last FBI_API_HEALTH_CACHE_S seconds.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pytest
from fastapi.testclient import TestClient

from fbi.api.routers import system
from fbi.core.config import reset_cache


@pytest.fixture()
def client(migrated_database: str, monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[TestClient, list[int]]]:
    monkeypatch.setenv("FBI_DATABASE_URL", migrated_database.replace("postgresql://", "postgresql+psycopg://"))
    reset_cache()
    system.forget_health()
    opened: list[int] = []
    real = system.read_only_connection  # type: ignore[attr-defined]  # the name the router imported, patched below

    def counting() -> Any:
        opened.append(1)
        return real()

    monkeypatch.setattr(system, "read_only_connection", counting)
    from fbi.api.app import create_app

    with TestClient(create_app()) as c:
        yield c, opened
    system.forget_health()
    monkeypatch.undo()
    reset_cache()


def test_many_requests_at_once_read_the_database_once(client: tuple[TestClient, list[int]]) -> None:
    c, opened = client
    with ThreadPoolExecutor(max_workers=16) as pool:
        answers = list(pool.map(lambda _: c.get("/health"), range(48)))
    assert {a.status_code for a in answers} <= {200, 503}
    assert len({a.json()["status"] for a in answers}) == 1
    assert len(opened) == 1, f"{len(opened)} connections for 48 requests"
    # the versioned path is the same route
    assert c.get("/api/v1/health").json()["database"]["status"] == "ok"
    assert len(opened) == 1


def test_a_reading_older_than_the_period_is_made_again(client: tuple[TestClient, list[int]],
                                                       monkeypatch: pytest.MonkeyPatch) -> None:
    c, opened = client
    monkeypatch.setenv("FBI_API_HEALTH_CACHE_S", "0.2")
    c.get("/health")
    c.get("/health")
    assert len(opened) == 1
    time.sleep(0.3)
    assert c.get("/health").json()["database"]["status"] == "ok"
    assert len(opened) == 2


def test_a_slow_reading_is_not_waited_for_when_an_older_one_exists(client: tuple[TestClient, list[int]],
                                                                    monkeypatch: pytest.MonkeyPatch) -> None:
    """A slow database must not pile requests up behind the one thread that is reading it again."""
    c, opened = client
    monkeypatch.setenv("FBI_API_HEALTH_CACHE_S", "0.1")
    first = c.get("/health").json()
    time.sleep(0.2)
    release = threading.Event()
    real = system._read_health

    def slow() -> Any:
        release.wait(5)
        return real()

    monkeypatch.setattr(system, "_read_health", slow)
    reader = threading.Thread(target=lambda: c.get("/health"))
    reader.start()
    try:
        time.sleep(0.2)
        started = time.monotonic()
        stale = [c.get("/health").json() for _ in range(5)]
        assert time.monotonic() - started < 2, "answered from the last reading"
        assert all(s["checked_at"] == first["checked_at"] for s in stale)
    finally:
        release.set()
        reader.join()
    assert len(opened) == 2, "one first reading, one made again by a single thread"


def test_zero_turns_the_cache_off(client: tuple[TestClient, list[int]], monkeypatch: pytest.MonkeyPatch) -> None:
    c, opened = client
    monkeypatch.setenv("FBI_API_HEALTH_CACHE_S", "0")
    for _ in range(3):
        c.get("/health")
    assert len(opened) == 3
