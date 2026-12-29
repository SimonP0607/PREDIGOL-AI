"""IA-639: the hourly step of the scenarios engine runs in a process of its own, never in the worker's - there it took the interpreter from the
matches in play. The worker starts it with its cap and a lean environment, books what it wrote, and writes down whatever goes wrong.

Against fakes: no database, no network, no process started."""

from __future__ import annotations

import json
import subprocess
from datetime import timedelta
from typing import Any

import pytest

from fbi.ai import stakes_facts
from fbi.api.services import match_intelligence_v2
from fbi.chronicle import inputs, review_v2
from fbi.competitions import scenario_store as store
from fbi.ops import job_book
from fbi.ops.run_watchdog import timeout_for


class _Log:
    def __init__(self) -> None:
        self.lines: list[tuple[str, str, dict[str, Any]]] = []

    def info(self, event: str, **kw: Any) -> None:
        self.lines.append(("info", event, kw))

    def warning(self, event: str, **kw: Any) -> None:
        self.lines.append(("warning", event, kw))

    def error(self, event: str, **kw: Any) -> None:
        self.lines.append(("error", event, kw))


class _World:
    """The worker with the process, the room and the book of runs replaced; ``job``: the function that starts the pass."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, job_name: str = "_scenarios_shadow_now") -> None:
        from apps.worker import scheduler

        from fbi.coverage import job

        self.scheduler: Any = scheduler
        self.now: Any = getattr(scheduler, job_name).__wrapped__
        self.log = _Log()
        self.calls: list[tuple[list[str], dict[str, Any]]] = []
        self.counted: list[int] = []
        self.skipped: list[str] = []
        self.room = 900.0
        self.answer: Any = subprocess.CompletedProcess([], 0, "", "")
        monkeypatch.setattr(scheduler, "log", self.log)
        monkeypatch.setattr(subprocess, "run", self._run)
        monkeypatch.setattr(job, "headroom_mib", lambda: self.room)
        monkeypatch.setattr(job_book, "count", self.counted.append)
        monkeypatch.setattr(job_book, "skip", lambda reason=job_book.SKIPPED_SWITCH_OFF: self.skipped.append(reason))

    def _run(self, args: list[str], **kw: Any) -> Any:
        self.calls.append((args, kw))
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer

    def ends(self, stdout: str, *, code: int = 0, stderr: str = "") -> None:
        self.answer = subprocess.CompletedProcess([], code, stdout, stderr)
        self.now()


@pytest.fixture()
def worker(monkeypatch: pytest.MonkeyPatch) -> _World:
    return _World(monkeypatch)


REPORT = {"at": "2026-12-29T15:41:00+00:00", "seasons": 109, "written": 23, "unchanged": 86, "errors": [], "memory_peak_mib": 310.5}


def test_the_step_starts_its_own_process_with_its_cap_and_books_what_it_wrote(worker: _World) -> None:
    worker.ends("a line of a library\n" + json.dumps(REPORT) + "\n")
    [(args, kw)] = worker.calls
    assert args[1:5] == ["-m", "scripts.ia_scenarios", "run", "--json"]
    assert args[args.index("--max-memory-mib") + 1] == str(worker.scheduler.SCENARIOS_MEMORY_MIB)
    assert kw["env"]["MALLOC_ARENA_MAX"] == "2" and kw["env"]["OPENBLAS_NUM_THREADS"] == "1" and kw["timeout"] == worker.scheduler.SCENARIOS_TIMEOUT
    assert worker.counted == [23] and worker.skipped == []
    [(level, event, said)] = worker.log.lines
    assert (level, event, said["seasons"], said["errors"], said["memory_peak_mib"]) == ("info", "scenarios.shadow", 109, [], 310.5)


def test_a_season_that_could_not_be_read_does_not_fail_the_step(worker: _World) -> None:
    """The script's exit code is 1 when a season failed; the others were written, and the line says which one was not."""
    worker.ends(json.dumps({**REPORT, "errors": ["39/2026: ValueError: x", "b", "c", "d"]}), code=1)
    [(level, _event, said)] = worker.log.lines
    assert level == "info" and said["errors"] == ["39/2026: ValueError: x", "b", "c"] and worker.counted == [23]


@pytest.mark.parametrize(("stdout", "stderr", "code", "told"), [
    ("", "Traceback\nMemoryError", 1, "MemoryError"),
    ("no line of its own", "", 137, "no line of its own"),
    (json.dumps({"error": "database: OperationalError"}), "", 2, "database: OperationalError"),
])
def test_a_process_that_ends_without_its_report_is_a_failed_pass(worker: _World, stdout: str, stderr: str, code: int, told: str) -> None:
    worker.ends(stdout, code=code, stderr=stderr)
    [(level, event, said)] = worker.log.lines
    assert (level, event, said["exit"]) == ("error", "scenarios.failed", code) and told in said["error"] and worker.counted == []


def test_a_step_that_never_ends_is_cut_before_the_jobs_deadline_and_the_next_start(worker: _World) -> None:
    worker.answer = subprocess.TimeoutExpired("x", 1)
    worker.now()
    assert worker.log.lines == [("error", "scenarios.timeout", {"seconds": worker.scheduler.SCENARIOS_TIMEOUT})]
    assert timedelta(seconds=worker.scheduler.SCENARIOS_TIMEOUT) < timeout_for("scenarios_shadow") < timedelta(minutes=store.EVERY_MINUTES)


def test_without_room_in_the_container_nothing_starts_and_the_row_says_why(worker: _World) -> None:
    worker.room = worker.scheduler.SCENARIOS_HEADROOM_MIB - 1.0
    worker.ends(json.dumps(REPORT))
    assert worker.calls == [] and worker.counted == [] and worker.skipped == ["sin_margen_de_memoria"]


def test_the_script_caps_itself_keeps_each_season_as_it_reads_it_and_says_its_memory(monkeypatch: pytest.MonkeyPatch,
                                                                                    capsys: pytest.CaptureFixture[str]) -> None:
    from scripts import ia_scenarios as script

    class Conn:
        autocommit = False

        def __enter__(self) -> Conn:
            return self

        def __exit__(self, *exc: object) -> None:
            return None

    conn = Conn()
    caps: list[int] = []
    seen: list[bool] = []

    def step(c: Conn, **_: Any) -> dict[str, Any]:
        seen.append(c.autocommit)
        return {"seasons": 1, "written": 1, "unchanged": 0, "errors": []}

    monkeypatch.setattr(script, "_connect", lambda *_a, **_k: conn)
    monkeypatch.setattr(script, "cap_memory", caps.append)
    monkeypatch.setattr(store, "run_shadow", step)
    monkeypatch.setenv(store.SWITCH, "off")
    assert script.main(["run", "--json", "--max-memory-mib", "1536"]) == 0 and "skipped" in json.loads(capsys.readouterr().out)
    assert caps == [] and seen == [], "with the engine off there is nothing to cap"
    monkeypatch.setenv(store.SWITCH, "shadow")
    assert script.main(["run", "--json", "--max-memory-mib", "1536"]) == 0
    out = capsys.readouterr().out.strip().splitlines()
    assert len(out) == 1 and json.loads(out[0])["written"] == 1 and json.loads(out[0])["memory_peak_mib"] > 0, "one line, the worker's"
    assert caps == [1536] and seen == [True], "each season is a transaction of its own"
    assert script.main(["run", "--json"]) == 0 and caps == [1536], "by hand, without a cap"


@pytest.mark.parametrize("sql", [stakes_facts.READING_SQL, match_intelligence_v2.SCENARIOS_SQL, inputs.SCENARIOS_SQL, review_v2.AFTER_SQL])
def test_the_readers_of_the_probabilities_leave_out_the_proofs_read_between_two_steps(sql: str) -> None:
    assert f"NOT reading ? '{store.PROOFS_ONLY}'" in sql
