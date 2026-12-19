"""Fase 0 del módulo Jugadores (BE-128): the short pass of the statistics documents when matches end, in a process of its own.

Against fakes: no database, no network, no process started."""

from __future__ import annotations

import json
import subprocess
from datetime import UTC, datetime, timedelta
from typing import Any, ClassVar
from zoneinfo import ZoneInfo

import pytest

from fbi.ops.run_watchdog import timeout_for
from fbi.stats import job as stats_job
from fbi.stats import recalc

AT = datetime(2026, 12, 18, 21, 10, tzinfo=UTC)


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
    monkeypatch.setattr(scheduler, "now", lambda: AT)
    monkeypatch.setenv(stats_job.SWITCH, "on")
    monkeypatch.setenv(recalc.SWITCH, "1")
    return scheduler


def _record(monkeypatch: pytest.MonkeyPatch, worker: Any) -> list[tuple[list[str], dict[str, Any]]]:
    calls: list[tuple[list[str], dict[str, Any]]] = []

    def run(args: list[str], **kw: Any) -> subprocess.CompletedProcess[str]:
        calls.append((args, kw))
        return subprocess.CompletedProcess(args, 0, '{"seasons": 2}\n', "")

    monkeypatch.setattr(worker.subprocess, "run", run)
    return calls


def test_the_switch_is_off_unless_said_and_reads_like_the_nightly_one() -> None:
    assert not recalc.on({}) and not recalc.on({recalc.SWITCH: "0"}) and not recalc.on({recalc.SWITCH: "maybe"})
    assert all(recalc.on({recalc.SWITCH: w}) for w in ("1", "on", "ON", " true ", "yes"))
    assert recalc.SWITCH == "FBI_STATS_RECALC" and recalc.JOB == "stats_recalc"


def test_no_short_pass_starts_in_the_nightly_window() -> None:
    day = datetime(2026, 12, 19, tzinfo=UTC)
    assert not recalc.quiet(day.replace(hour=7, minute=4, second=59))
    assert recalc.quiet(day.replace(hour=7, minute=5)) and recalc.quiet(day.replace(hour=stats_job.HOUR, minute=stats_job.MINUTE))
    assert recalc.quiet(day.replace(hour=8, minute=19, second=59)) and not recalc.quiet(day.replace(hour=8, minute=20))
    assert recalc.quiet(datetime(2026, 12, 19, 2, 30, tzinfo=ZoneInfo("America/Bogota"))), "02:30 in Bogotá is 07:30 UTC"
    nightly = timedelta(hours=stats_job.HOUR, minutes=stats_job.MINUTE)
    quiet_from = timedelta(hours=recalc.QUIET_FROM.hour, minutes=recalc.QUIET_FROM.minute)
    quiet_to = timedelta(hours=recalc.QUIET_TO.hour, minutes=recalc.QUIET_TO.minute)
    assert quiet_from + timedelta(seconds=recalc.MAX_SECONDS) <= nightly, "a pass that starts just before the window ends before 07:20"
    assert nightly + timedelta(seconds=stats_job.MAX_SECONDS) <= quiet_to, "the nightly pass has its 35 minutes before the window ends"


def test_a_short_pass_is_marked_and_the_worker_counts_only_whole_passes(worker: Any) -> None:
    assert worker.STATS_RECALC_MARK == recalc.MARK == "+recalc"


def test_the_short_pass_starts_its_own_process_with_its_cap_and_the_lean_environment(worker: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    from fbi.coverage import job

    calls = _record(monkeypatch, worker)
    monkeypatch.setattr(job, "headroom_mib", lambda: 900.0)
    worker._stats_recalc_now()
    assert len(calls) == 1
    args, kw = calls[0]
    assert args[1:4] == ["-m", "scripts.stats_recalc", "run"]
    assert args[args.index("--max-memory-mib") + 1] == str(worker.STATS_RECALC_MEMORY_MIB)
    assert kw["env"]["MALLOC_ARENA_MAX"] == "2" and kw["env"]["OMP_NUM_THREADS"] == "1" and kw["timeout"] == worker.STATS_RECALC_TIMEOUT
    assert _Ledger.opened == [], "the process writes its own ledger row"


def test_nothing_starts_with_a_switch_off_in_the_window_or_without_room(worker: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    from fbi.coverage import job

    calls = _record(monkeypatch, worker)
    monkeypatch.setattr(job, "headroom_mib", lambda: 900.0)
    monkeypatch.setenv(recalc.SWITCH, "0")
    worker._stats_recalc_now()
    monkeypatch.setenv(recalc.SWITCH, "1")
    monkeypatch.setenv(stats_job.SWITCH, "off")
    worker._stats_recalc_now()
    monkeypatch.setenv(stats_job.SWITCH, "on")
    monkeypatch.setattr(worker, "now", lambda: AT.replace(hour=7, minute=40))
    worker._stats_recalc_now()
    assert calls == [] and _Ledger.opened == []
    monkeypatch.setattr(worker, "now", lambda: AT)
    monkeypatch.setattr(job, "headroom_mib", lambda: 100.0)
    worker._stats_recalc_now()
    assert calls == []
    assert _Ledger.opened == [{"job": "stats_recalc", "skipped": "sin_margen_de_memoria", "headroom_mib": 100.0,
                               "needed_mib": worker.STATS_RECALC_HEADROOM_MIB, "retry": False}]


def test_a_process_that_overruns_is_logged_and_never_breaks_the_worker(worker: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    from fbi.coverage import job

    def run(args: list[str], **kw: Any) -> subprocess.CompletedProcess[str]:
        raise subprocess.TimeoutExpired(args, kw["timeout"])

    monkeypatch.setattr(worker.subprocess, "run", run)
    monkeypatch.setattr(job, "headroom_mib", lambda: 900.0)
    worker._stats_recalc_now()  # no exception


def test_the_process_ends_before_the_jobs_deadline_and_before_the_next_start(worker: Any) -> None:
    gap = min(b - a for a, b in zip(recalc.MINUTES, (*recalc.MINUTES[1:], recalc.MINUTES[0] + 60), strict=True))
    assert recalc.MAX_SECONDS < worker.STATS_RECALC_TIMEOUT < timeout_for("stats_recalc").total_seconds() <= gap * 60
    assert "stats_recalc" in worker.WORKER_JOB_TYPES
    assert recalc.AFTER_START * 60 > 12 * 60 + stats_job.MAX_SECONDS, "after the catch-up pass (12 min after a start, 35 at most)"
    assert set(recalc.MINUTES).isdisjoint({17, 47}), "away from period_stats"


def test_the_script_says_why_it_did_nothing(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    from scripts import stats_recalc

    monkeypatch.delenv(recalc.SWITCH, raising=False)
    monkeypatch.setenv(stats_job.SWITCH, "on")
    assert stats_recalc.run_once(AT) == 2
    assert json.loads(capsys.readouterr().out)["skipped"] == "interruptor_apagado"
    monkeypatch.setenv(recalc.SWITCH, "1")
    assert stats_recalc.run_once(AT.replace(hour=7, minute=30)) == 0
    assert json.loads(capsys.readouterr().out) == {"skipped": "pasada_nocturna"}


def test_the_script_runs_the_nightly_function_with_only_the_new_seasons(monkeypatch: pytest.MonkeyPatch,
                                                                         capsys: pytest.CaptureFixture[str]) -> None:
    from scripts import capture_odds, stats_recalc

    from fbi.ingestion import ledger

    monkeypatch.setenv(stats_job.SWITCH, "on")
    monkeypatch.setenv(recalc.SWITCH, "1")

    class Conn:
        def __enter__(self) -> Conn:
            return self

        def __exit__(self, *exc: object) -> None:
            return None

        def commit(self) -> None:
            return None

    since = AT - timedelta(minutes=30)
    seen: dict[str, Any] = {}

    def run_pass(conn: object, **kw: Any) -> stats_job.PassReport:
        seen.update(kw)
        return stats_job.PassReport(seasons=2, documents=40, seconds=3.0)

    _Ledger.opened = []
    monkeypatch.setattr(capture_odds, "_connect", lambda: Conn())
    monkeypatch.setattr(ledger, "RunLedger", _Ledger)
    monkeypatch.setattr(recalc, "last_pass_start", lambda conn: since)
    monkeypatch.setattr(recalc, "seasons_since", lambda conn, s, n: {11, 7, 1537})
    monkeypatch.setattr(recalc, "split_large", lambda conn, seasons: (seasons - {1537}, {1537}))
    monkeypatch.setattr(stats_job, "run_pass", run_pass)
    assert stats_recalc.run_once(AT) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["seasons"] == 2 and out["documents"] == 40 and out["wanted"] == 2 and out["left_for_the_night"] == [1537]
    assert seen["only"] == {7, 11} and seen["now"] == AT and seen["max_seconds"] == recalc.MAX_SECONDS
    assert seen["code_version"].endswith(recalc.MARK)
    assert _Ledger.opened == [{"job": "stats_recalc", "since": since.isoformat(), "seasons": [7, 11], "left_for_the_night": [1537]}]


def test_the_script_computes_nothing_without_new_seasons_or_a_previous_pass(monkeypatch: pytest.MonkeyPatch,
                                                                             capsys: pytest.CaptureFixture[str]) -> None:
    from scripts import capture_odds, stats_recalc

    monkeypatch.setenv(stats_job.SWITCH, "on")
    monkeypatch.setenv(recalc.SWITCH, "1")

    class Conn:
        def __enter__(self) -> Conn:
            return self

        def __exit__(self, *exc: object) -> None:
            return None

        def commit(self) -> None:
            return None

    def boom(*a: object, **k: object) -> None:
        raise AssertionError("no pass without new seasons")

    monkeypatch.setattr(capture_odds, "_connect", lambda: Conn())
    monkeypatch.setattr(stats_job, "run_pass", boom)
    monkeypatch.setattr(recalc, "last_pass_start", lambda conn: None)
    assert stats_recalc.run_once(AT) == 0
    assert json.loads(capsys.readouterr().out) == {"skipped": "sin_pasada_previa"}
    monkeypatch.setattr(recalc, "last_pass_start", lambda conn: AT - timedelta(hours=1))
    monkeypatch.setattr(recalc, "seasons_since", lambda conn, s, n: set())
    assert stats_recalc.run_once(AT) == 0
    assert json.loads(capsys.readouterr().out)["seasons"] == 0
    monkeypatch.setattr(recalc, "seasons_since", lambda conn, s, n: {1537})
    monkeypatch.setattr(recalc, "split_large", lambda conn, seasons: (set(), {1537}))
    assert stats_recalc.run_once(AT) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["seasons"] == 0 and out["left_for_the_night"] == [1537], "a season too big for a short pass waits for the night"


def test_the_caps_follow_what_was_measured(worker: Any) -> None:
    from scripts import stats_recalc

    assert stats_recalc.DEFAULT_CAP_MIB == worker.STATS_RECALC_MEMORY_MIB == 768, "twice the 360 MiB measured for the biggest season"
    assert worker.STATS_RECALC_HEADROOM_MIB >= 227 + 59, "the resident peak measured plus the process's own start"
    assert recalc.MAX_MATCHES == 1000
