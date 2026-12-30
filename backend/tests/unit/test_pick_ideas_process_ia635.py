"""IA-635: a pass of the picks that are born from the reading of their match runs in a process of its own (PM-13-05), as the scenarios engine does (IA-639).

Against fakes: no database, no network, no process started."""

from __future__ import annotations

import json
import subprocess
from collections import Counter
from datetime import timedelta
from typing import Any

import pytest

from fbi.ops.run_watchdog import timeout_for
from fbi.picks.ideas import job
from tests.unit.test_scenarios_process_ia639 import _World

REPORT = {"due": 41, "looked": 40, "readings": 9, "given": 5, "studied": 1, "settled": 2, "graded": 2, "failed": 0, "events": {"confirmado": 3}, "why_not": {},
          "unbacked": [], "errors": [], "rows": 22, "seconds": 18.4, "memory_peak_mib": 260.0}


@pytest.fixture()
def worker(monkeypatch: pytest.MonkeyPatch) -> _World:
    monkeypatch.setenv(job.SWITCH, "shadow")
    return _World(monkeypatch, "_pick_ideas_now")


def test_a_pass_starts_its_own_process_and_books_what_it_kept(worker: _World) -> None:
    worker.ends(json.dumps(REPORT) + "\n")
    [(args, kw)] = worker.calls
    assert args[1:4] == ["-m", "scripts.pick_ideas", "run"] and args[args.index("--max-memory-mib") + 1] == str(worker.scheduler.PICK_IDEAS_MEMORY_MIB)
    assert kw["env"]["OPENBLAS_NUM_THREADS"] == "1" and kw["timeout"] == worker.scheduler.PICK_IDEAS_TIMEOUT
    assert worker.counted == [22] and worker.skipped == []
    [(level, event, said)] = worker.log.lines
    assert (level, event, said["given"], said["seconds"]) == ("info", "pick_ideas.pass", 5, 18.4) and "rows" not in said


@pytest.mark.parametrize("more", [{"failed": 1, "errors": ["7: LookupError: x"]}, {"unbacked": ["7:abierto:77"]}, {"pages": {"error": "OSError: x"}}])
def test_a_match_that_failed_or_a_number_nobody_backs_makes_the_row_a_failed_one(worker: _World, more: dict[str, Any]) -> None:
    worker.ends(json.dumps({**REPORT, **more}), code=1)
    [(level, event, said)] = worker.log.lines
    assert (level, event) == ("error", "pick_ideas.incomplete") and worker.counted == [22] and all(said[k] == v for k, v in more.items())


def test_a_second_pass_leaves_it_to_the_first_and_one_with_the_switch_off_starts_nothing(worker: _World, monkeypatch: pytest.MonkeyPatch) -> None:
    worker.ends(json.dumps({**REPORT, "rows": 0, "skipped": "another pass is running"}))
    assert worker.skipped == ["ya hay una pasada en marcha"] and worker.log.lines == []
    monkeypatch.setenv(job.SWITCH, "off")
    worker.ends(json.dumps(REPORT))
    assert len(worker.calls) == 1 and worker.skipped[1:] == ["interruptor_apagado"]


def test_a_pass_that_never_ends_is_cut_before_its_deadline_and_the_next_start(worker: _World) -> None:
    worker.answer = subprocess.TimeoutExpired("x", 1)
    worker.now()
    assert worker.log.lines == [("error", "pick_ideas.timeout", {"seconds": worker.scheduler.PICK_IDEAS_TIMEOUT})]
    assert timedelta(seconds=worker.scheduler.PICK_IDEAS_TIMEOUT) < timeout_for("pick_ideas") < timedelta(minutes=job.EVERY_MINUTES)


def test_the_script_says_its_pass_in_one_line(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    from scripts import capture_odds
    from scripts import pick_ideas as script

    from fbi.ai import last_minute

    class Conn:
        def __enter__(self) -> Conn:
            return self

        def __exit__(self, *exc: object) -> None:
            return None

    caps: list[int] = []
    done = job.Report(due=2, looked=2, given=1, readings=1)
    monkeypatch.setattr(capture_odds, "_connect", Conn)
    monkeypatch.setattr(script, "cap_memory", caps.append)
    monkeypatch.setattr(job, "run_pass", lambda *_a, **_k: done)
    pages: list[dict[str, Any] | None] = [None, {"matches": 40, "differences": 0}, {"error": "OSError: x"}, None]
    monkeypatch.setattr(script, "review", lambda _conn: pages.pop(0))
    monkeypatch.setattr(last_minute, "follow", lambda *_a, **_k: Counter({"packets_brought_up": 2}))

    def told() -> dict[str, Any]:
        out = capsys.readouterr().out.strip().splitlines()
        assert len(out) == 1
        said: dict[str, Any] = json.loads(out[0])
        return said

    monkeypatch.setenv(job.SWITCH, "off")
    assert script.main(["run"]) == 2 and "error" in told()
    monkeypatch.setenv(job.SWITCH, "shadow")
    assert script.main(["run", "--max-memory-mib", "1536"]) == 0 and caps == [1536]
    said = told()
    assert (said["given"], said["rows"]) == (1, 2) and said["memory_peak_mib"] > 0 and said["seconds"] >= 0 and "pages" not in said, "it looked a moment ago"
    assert said["packets_brought_up"] == 2, "IA-653: first the packets of the matches whose line-ups have just come in"
    assert script.main(["run"]) == 0 and told()["pages"] == {"matches": 40, "differences": 0}, "IA-650: every other pass, what the pages do not say alike"
    assert script.main(["run"]) == 1 and told()["pages"] == {"error": "OSError: x"}
    done.failed = 1
    assert script.main(["run"]) == 1 and told()["failed"] == 1

    def broken(*_a: Any, **_k: Any) -> None:
        raise OSError("no database")

    monkeypatch.setattr(job, "run_pass", broken)
    assert script.main(["run"]) == 1 and told()["error"] == "OSError: no database"


def test_a_review_that_fails_takes_nothing_of_the_pass_with_it(monkeypatch: pytest.MonkeyPatch) -> None:
    from scripts import pick_ideas as script

    from fbi.api.audits import one_account

    class Conn:
        undone = 0

        def rollback(self) -> None:
            self.undone += 1

    def broken(*_a: Any, **_k: Any) -> None:
        raise ValueError("a page nobody can read")

    conn = Conn()
    monkeypatch.setattr(one_account, "run", broken)
    assert script.review(conn) == {"error": "ValueError: a page nobody can read"} and conn.undone == 1
    monkeypatch.setattr(one_account, "run", lambda *_a, **_k: {"matches": 1})
    assert script.review(conn) == {"matches": 1} and conn.undone == 1
