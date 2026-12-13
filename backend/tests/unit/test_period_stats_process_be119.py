"""PM-05-01 and PM-13-05 (BE-119): the closing pass of the statistics by half runs in a process of its own, never in the worker's process.

Against fakes: no database, no network, no process started."""

from __future__ import annotations

import inspect
import json
import subprocess
from contextlib import contextmanager
from typing import Any, ClassVar

import pytest

from fbi.ingestion import period_stats as ps
from fbi.ops.run_watchdog import timeout_for


class _SchedConn:
    def __enter__(self) -> _SchedConn:
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def execute(self, *a: object) -> _SchedConn:
        return self

    def fetchone(self) -> None:
        return None


class _Ledger:
    opened: ClassVar[list[dict[str, Any]]] = []

    def __init__(self, conn: object) -> None:
        pass

    def open(self, job_type: str, *, params: dict[str, Any]) -> int:
        _Ledger.opened.append({"job": job_type, **params})
        return 1

    def close(self, run_id: int, counters: Any) -> None:
        return None


@pytest.fixture()
def worker(monkeypatch: pytest.MonkeyPatch) -> Any:
    from apps.worker import scheduler

    from fbi.ingestion import ledger

    _Ledger.opened = []
    monkeypatch.setattr(ledger, "RunLedger", _Ledger)
    monkeypatch.setattr(scheduler, "_connect", lambda: _SchedConn())
    monkeypatch.setenv(ps.SWITCH, "on")
    return scheduler


def test_the_pass_starts_its_own_process_with_its_cap_and_the_lean_environment(worker: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    from fbi.coverage import job

    calls: list[tuple[list[str], dict[str, Any]]] = []

    def run(args: list[str], **kw: Any) -> subprocess.CompletedProcess[str]:
        calls.append((args, kw))
        return subprocess.CompletedProcess(args, 0, '{"requests": 0}\n', "")

    monkeypatch.setattr(worker.subprocess, "run", run)
    monkeypatch.setattr(job, "headroom_mib", lambda: 900.0)
    worker._period_stats_now()
    assert len(calls) == 1
    args, kw = calls[0]
    assert args[1:4] == ["-m", "scripts.period_stats", "run"]
    assert args[args.index("--max-memory-mib") + 1] == str(worker.PERIOD_STATS_MEMORY_MIB)
    assert kw["env"]["MALLOC_ARENA_MAX"] == "2" and kw["timeout"] == worker.PERIOD_STATS_TIMEOUT
    assert _Ledger.opened == [], "the process writes its own ledger row"


def test_the_process_ends_before_the_jobs_deadline_and_before_the_next_start(worker: Any) -> None:
    assert worker.PERIOD_STATS_TIMEOUT < timeout_for(ps.JOB).total_seconds()
    assert worker.PERIOD_STATS_TIMEOUT < 30 * 60, "two starts are half an hour apart (:17 and :47)"


def test_without_room_nothing_starts_and_a_ledger_row_says_so(worker: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    from fbi.coverage import job

    monkeypatch.setattr(worker.subprocess, "run", lambda *a, **k: pytest.fail("no room: nothing may start"))
    monkeypatch.setattr(job, "headroom_mib", lambda: 90.0)
    worker._period_stats_now()
    assert _Ledger.opened == [{"job": "period_stats", "skipped": "sin_margen_de_memoria", "headroom_mib": 90.0,
                               "needed_mib": ps.FILL_HEADROOM_MIB, "retry": False}]


def test_switched_off_nothing_starts(worker: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(ps.SWITCH, "off")
    monkeypatch.setattr(worker.subprocess, "run", lambda *a, **k: pytest.fail("switched off: nothing may start"))
    worker._period_stats_now()
    assert _Ledger.opened == []


def test_a_process_that_overruns_is_logged_and_never_raises(worker: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    from fbi.coverage import job

    def run(args: list[str], **kw: Any) -> subprocess.CompletedProcess[str]:
        raise subprocess.TimeoutExpired(args, kw["timeout"])

    monkeypatch.setattr(worker.subprocess, "run", run)
    monkeypatch.setattr(job, "headroom_mib", lambda: 900.0)
    worker._period_stats_now()


def test_the_worker_no_longer_computes_the_pass() -> None:
    """PM-13-05: the scheduler starts the process; only the process calls the pass."""
    from apps.worker import scheduler

    source = inspect.getsource(scheduler._period_stats_now) + inspect.getsource(scheduler._period_stats)
    assert "scripts.period_stats" in source and "refresh_period_stats" not in source


def test_the_command_says_switched_off_with_exit_2(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    from scripts import period_stats as cli

    monkeypatch.setenv(ps.SWITCH, "off")
    monkeypatch.setattr(cli, "cap_memory", lambda mib: None)  # never cap the test runner's own address space
    assert cli.main(["run"]) == 2
    assert json.loads(capsys.readouterr().out.strip().splitlines()[-1])["skipped"] == "interruptor_apagado"


class _Report:
    def as_json(self) -> dict[str, Any]:
        return {"requests": 3, "matches": 2, "errors": []}


def test_the_command_runs_the_same_pass_with_the_same_cap_and_prints_its_report(monkeypatch: pytest.MonkeyPatch,
                                                                                 capsys: pytest.CaptureFixture[str]) -> None:
    import scripts.capture_odds as capture

    from fbi.providers import api_football
    from scripts import period_stats as cli

    seen: dict[str, Any] = {}

    @contextmanager
    def connect() -> Any:
        yield "conn"

    class Provider:
        def __init__(self, client: Any) -> None:
            seen["client"] = client

        async def aclose(self) -> None:
            seen["closed"] = True

    async def refresh(conn: Any, provider: Any, **kw: Any) -> _Report:
        seen["conn"] = conn
        return _Report()

    monkeypatch.setenv(ps.SWITCH, "on")
    monkeypatch.setattr(cli, "cap_memory", lambda mib: seen.setdefault("cap", mib))
    monkeypatch.setattr(capture, "_connect", connect)
    monkeypatch.setattr(capture, "_client", lambda max_requests: {"max_requests": max_requests})
    monkeypatch.setattr(api_football, "ApiFootballProvider", Provider)
    monkeypatch.setattr(ps, "refresh_period_stats", refresh)
    assert cli.main(["run", "--max-memory-mib", "384"]) == 0
    out = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert out["requests"] == 3 and "memory_peak_mib" in out
    assert seen == {"cap": 384, "client": {"max_requests": ps.PASS_MAX}, "conn": "conn", "closed": True}


def test_a_failed_pass_exits_1_and_says_why(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    import scripts.capture_odds as capture

    from scripts import period_stats as cli

    def broken() -> Any:
        raise RuntimeError("database down")

    monkeypatch.setenv(ps.SWITCH, "on")
    monkeypatch.setattr(cli, "cap_memory", lambda mib: None)
    monkeypatch.setattr(capture, "_connect", broken)
    assert cli.main(["run"]) == 1
    assert "database down" in json.loads(capsys.readouterr().out.strip().splitlines()[-1])["failed"]
