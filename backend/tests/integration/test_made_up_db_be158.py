"""BE-158 against a real PostgreSQL and a real scheduler: what one worker leaves planned, the next one makes up, once."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest
from apps.worker import scheduler
from apscheduler.events import (
    EVENT_JOB_ERROR,
    EVENT_JOB_EXECUTED,
    EVENT_JOB_MISSED,
    EVENT_JOB_SUBMITTED,
)
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from fbi.core.clock import now
from fbi.ops.heartbeat import HeartbeatWriter, latest_heartbeat
from fbi.ops.made_up import APART, FIRST

ID = "be158:worker"


@pytest.fixture
async def world(migrated_database: str, monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[psycopg.Connection]:
    with psycopg.connect(migrated_database, autocommit=True) as c:
        kept = c.execute("SELECT count(*) FROM raw.worker_heartbeats").fetchone()
        monkeypatch.setattr(scheduler, "_connect", lambda: psycopg.connect(migrated_database))
        monkeypatch.setattr(scheduler, "_owed", {})
        monkeypatch.setattr(scheduler, "_scheduler", None)
        yield c
        c.execute("DELETE FROM raw.worker_heartbeats WHERE worker_id = %s", (ID,))
        c.execute("DELETE FROM raw.ingestion_runs WHERE job_type = 'exa_day_report'")
        assert c.execute("SELECT count(*) FROM raw.worker_heartbeats").fetchone() == kept


class Worker:
    """A start of the worker with three of its daily jobs, planned for the same hour of tomorrow."""

    def __init__(self, conn: psycopg.Connection, monkeypatch: pytest.MonkeyPatch, *, at: datetime) -> None:
        self.ran: list[str] = []
        self.conn = conn
        self.at = at
        self.clock = AsyncIOScheduler(timezone="UTC")
        hour = at - timedelta(hours=1)
        for job_id in ("player_history_sweep", "match_knowledge_sweep", "exa_day_report", "ai_day_close"):
            self.clock.add_job(self._run, "cron", args=[job_id], hour=hour.hour, minute=hour.minute, id=job_id, misfire_grace_time=6 * 3600, timezone="UTC")
        self.clock.add_listener(scheduler._on_begun, EVENT_JOB_SUBMITTED)
        self.clock.add_listener(scheduler._on_ended, EVENT_JOB_EXECUTED | EVENT_JOB_ERROR | EVENT_JOB_MISSED)
        monkeypatch.setattr(scheduler, "_scheduler", self.clock)
        monkeypatch.setattr(scheduler, "_owed", {})
        self.clock.start()
        scheduler._make_up(at=at)
        self.writer = HeartbeatWriter(conn, worker_id=ID, tick_interval_s=300, code_version="t")
        self.writer.started(jobs=scheduler._jobs())

    async def _run(self, job_id: str) -> None:
        self.ran.append(job_id)

    def next_run(self, job_id: str) -> datetime:
        return self.clock.get_job(job_id).next_run_time  # type: ignore[no-any-return]

    def stop(self) -> None:
        left = scheduler._jobs()
        self.clock.shutdown(wait=False)
        self.writer.stopped(jobs=left)


def plan(conn: psycopg.Connection) -> dict[str, Any]:
    beat = latest_heartbeat(conn)
    assert beat is not None and beat.worker_id == ID
    return beat.jobs


def leave(conn: psycopg.Connection, due: dict[str, datetime]) -> None:
    """The last worker's plan."""
    HeartbeatWriter(conn, worker_id=ID, tick_interval_s=300, code_version="t").started(jobs={k: v.isoformat() for k, v in due.items()})


async def test_what_was_due_while_nobody_ran_is_done_once(world: psycopg.Connection, monkeypatch: pytest.MonkeyPatch) -> None:
    at = now()
    due = at - timedelta(hours=1)
    leave(world, {"player_history_sweep": due, "match_knowledge_sweep": due + timedelta(minutes=30), "exa_day_report": at + timedelta(hours=20), "ai_day_close": due})
    first = Worker(world, monkeypatch, at=at)
    assert first.next_run("player_history_sweep") == at + FIRST and first.next_run("match_knowledge_sweep") == at + FIRST + APART
    assert first.next_run("exa_day_report") > at + timedelta(hours=20) and first.next_run("ai_day_close") > at + timedelta(hours=20)
    assert plan(world)["player_history_sweep"] == due.isoformat(), "until it runs, the plan says the hour it was due at"

    # another release before its turn: it is owed still, and from the same hour
    first.stop()
    second = Worker(world, monkeypatch, at=at + timedelta(minutes=10))
    assert second.next_run("player_history_sweep") == at + timedelta(minutes=10) + FIRST and plan(world)["player_history_sweep"] == due.isoformat()

    # its turn comes: it runs, and the next one is tomorrow's
    second.clock.modify_job("player_history_sweep", next_run_time=now())
    for _ in range(100):
        await asyncio.sleep(0.02)
        if second.ran:
            break
    await asyncio.sleep(0.05)
    assert second.ran == ["player_history_sweep"] and second.next_run("player_history_sweep") > at + timedelta(hours=20)
    tomorrow = second.next_run("player_history_sweep")
    second.stop()
    assert datetime.fromisoformat(plan(world)["player_history_sweep"]) == tomorrow, "a worker that stops leaves its plan as it is at that moment"
    third = Worker(world, monkeypatch, at=at + timedelta(minutes=15))
    assert third.next_run("player_history_sweep") > at + timedelta(hours=20) and third.next_run("match_knowledge_sweep") == at + timedelta(minutes=15) + FIRST
    third.stop()


async def test_a_report_the_book_says_was_sent_is_not_sent_again(world: psycopg.Connection, monkeypatch: pytest.MonkeyPatch) -> None:
    """The server went down between two ticks: the plan was of before the report."""
    at = now()
    due = at - timedelta(minutes=3)
    for status, runs_again in (("interrupted", True), ("completed", False)):
        world.execute("DELETE FROM raw.ingestion_runs WHERE job_type = 'exa_day_report'")
        world.execute("INSERT INTO raw.ingestion_runs (job_type, job_name, status, started_at, finished_at) "
                      "VALUES ('exa_day_report', 'exa_day_report', %s, %s, %s)", (status, due, due + timedelta(seconds=9)))
        leave(world, {"exa_day_report": due})
        worker = Worker(world, monkeypatch, at=at)
        assert (worker.next_run("exa_day_report") == at + FIRST) is runs_again, status
        worker.stop()


async def test_the_first_start_of_all_owes_nothing(world: psycopg.Connection, monkeypatch: pytest.MonkeyPatch) -> None:
    at = datetime.now(UTC)
    worker = Worker(world, monkeypatch, at=at)
    assert all(worker.next_run(j) > at + timedelta(hours=20) for j in ("player_history_sweep", "exa_day_report"))
    worker.stop()
