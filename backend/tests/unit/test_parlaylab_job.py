"""The parlay laboratory job (``parlay-lab-job-v1``, IA-257): born off, no model, no money, writes only its own tables, registered everywhere a job must be."""

from __future__ import annotations

import inspect
from datetime import UTC, datetime
from pathlib import Path

import pytest
from apps.worker import scheduler as worker

from fbi.ops import flow, run_watchdog
from fbi.parlaylab import generator
from fbi.picks import parlay_lab_job as job
from fbi.picks import parlay_lab_report as report
from fbi.picks import parlay_lab_store as store

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("word", [None, "", "off", "on", "true", "1", "SHADOWS", "live"])
def test_the_switch_is_born_off_and_only_the_word_shadow_turns_it_on(word: str | None) -> None:
    env = {} if word is None else {job.SWITCH: word}
    assert job.mode(env) == "off"
    assert job.mode({job.SWITCH: " Shadow "}) == "shadow"


def test_the_interval_is_thirty_minutes_and_never_under_ten() -> None:
    assert job.every_minutes({}) == 30
    assert job.every_minutes({job.MINUTES_SWITCH: "1"}) == 10
    assert job.every_minutes({job.MINUTES_SWITCH: "45"}) == 45
    assert job.every_minutes({job.MINUTES_SWITCH: "no"}) == 30


def test_the_job_is_registered_everywhere_a_job_must_be() -> None:
    assert job.JOB in run_watchdog.JOB_TIMEOUTS and job.JOB in {j for jobs in flow.STAGE_JOBS.values() for j in jobs}
    assert job.JOB in worker.WORKER_JOB_TYPES
    scheduler = (ROOT / "apps" / "worker" / "scheduler.py").read_text()
    assert 'parlay_lab_job.mode() == "shadow"' in scheduler and f'"{job.JOB}"' in scheduler
    assert f'"{job.JOB}"' in (ROOT.parent / "web" / "src" / "live" / "flowStages.ts").read_text()


def test_the_laboratory_calls_no_model_spends_nothing_and_writes_only_its_tables() -> None:
    source = inspect.getsource(job) + inspect.getsource(store) + inspect.getsource(generator) + inspect.getsource(report)
    for word in ("call_json", "UsageLedger", "capability_budget", "llm", "ai.usage"):
        assert word not in source, word
    for table in ("UPDATE ", "DELETE FROM", "intel.decisions", "INSERT INTO picks", "INSERT INTO intel", "picks.parlays"):
        assert table not in source.replace("UPDATE OR", ""), table
    inserts = {line.split("INSERT INTO")[1].split("(")[0].strip() for line in source.splitlines() if "INSERT INTO" in line}
    assert inserts == {"ai.parlay_lab_waves", "ai.parlay_lab_combos", "ai.parlay_lab_legs", "ai.parlay_lab_settlements", "ai.parlay_lab_hypotheses",
                       "ai.parlay_lab_reports"}


def test_the_laboratory_never_publishes_or_stakes() -> None:
    source = inspect.getsource(job) + inspect.getsource(store) + inspect.getsource(report)
    for word in ("publish", "can_publish", "stake", "STAKE"):
        assert word not in source.replace("Nothing here is published", "").replace("published", "p"), word


def test_with_the_switch_off_a_pass_reads_and_writes_nothing() -> None:
    class Boom:
        def cursor(self, *a: object, **k: object) -> None:
            raise AssertionError("the pass touched the database with the switch off")

    r = job.run(Boom(), at=datetime.now(UTC), mode_word="off")  # type: ignore[arg-type]
    assert r.mode == "off" and r.combos == 0 and r.settled == 0


def test_the_slots_are_the_six_hour_blocks_of_the_product_day() -> None:
    assert job.slot_of(datetime(2026, 12, 3, 5, 0, tzinfo=UTC)) == 0, "00:00 Bogota"
    assert job.slot_of(datetime(2026, 12, 3, 11, 59, tzinfo=UTC)) == 6
    assert job.slot_of(datetime(2026, 12, 3, 17, 0, tzinfo=UTC)) == 12
    assert job.slot_of(datetime(2026, 12, 3, 23, 30, tzinfo=UTC)) == 18
