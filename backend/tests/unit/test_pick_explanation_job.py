"""The job that keeps the explanation of a pick before kick-off (``pick-explanation-job-v1``, IA-254): born off, no model, no money, one row per
pick, registered everywhere a job must be."""

from __future__ import annotations

import inspect
from datetime import UTC, datetime
from pathlib import Path

import pytest
from apps.worker import scheduler as worker

from fbi.chronicle import pick_explanation_job as job
from fbi.ops import flow, run_watchdog

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("word", [None, "", "off", "on", "true", "1", "SHADOWS", "live"])
def test_the_switch_is_born_off_and_only_the_word_shadow_turns_it_on(word: str | None) -> None:
    env = {} if word is None else {job.SWITCH: word}
    assert job.mode(env) == "off"
    assert job.mode({job.SWITCH: " Shadow "}) == "shadow"


def test_the_interval_is_fifteen_minutes_and_never_under_five() -> None:
    assert job.every_minutes({}) == 15
    assert job.every_minutes({job.MINUTES_SWITCH: "1"}) == 5
    assert job.every_minutes({job.MINUTES_SWITCH: "40"}) == 40
    assert job.every_minutes({job.MINUTES_SWITCH: "no"}) == 15


def test_the_job_is_registered_everywhere_a_job_must_be() -> None:
    assert job.JOB in run_watchdog.JOB_TIMEOUTS and job.JOB in {j for jobs in flow.STAGE_JOBS.values() for j in jobs}
    assert job.JOB in worker.WORKER_JOB_TYPES
    scheduler = (ROOT / "apps" / "worker" / "scheduler.py").read_text()
    assert 'pick_explanation_job.mode() == "shadow"' in scheduler and f'"{job.JOB}"' in scheduler
    web = (ROOT.parent / "web" / "src" / "live" / "flowStages.ts").read_text()
    assert f'"{job.JOB}"' in web


def test_the_job_calls_no_model_spends_nothing_and_decides_nothing() -> None:
    source = inspect.getsource(job)
    for word in ("call_json", "UsageLedger", "capability_budget", "llm", "ai.usage"):
        assert word not in source, word
    for table in ("UPDATE ", "DELETE FROM", "intel.decisions", "ai.decision", "ai.match_packets (", "INSERT INTO picks"):
        assert table not in source.replace("UPDATE OR", ""), table
    assert job.INSERT_SQL.count("INSERT INTO") == 1 and "ai.pick_explanations" in job.INSERT_SQL
    assert "ON CONFLICT (pick_id) DO NOTHING" in job.INSERT_SQL, "the first copy is the original: a second one is never written"


def test_the_candidates_are_parlay_or_qualified_picks_of_matches_not_yet_played_and_not_kept() -> None:
    sql = job.CANDIDATES_SQL
    assert "f.kickoff_at > %(at)s" in sql and "NOT EXISTS" in sql and "ai.pick_explanations" in sql
    assert "picks.parlay_legs" in sql and "p.status = 'qualified'" in sql
    assert job.MAX_PER_RUN == 80 and job.AHEAD.total_seconds() == 36 * 3600
    assert "q.selection = p.selection" in sql, "IA-277: one explanation per selection the board may show"


def test_with_the_switch_off_a_pass_reads_and_writes_nothing() -> None:
    class Boom:
        def cursor(self, *a: object, **k: object) -> None:
            raise AssertionError("the pass touched the database with the switch off")

    r = job.run(Boom(), at=datetime.now(UTC), mode_word="off")  # type: ignore[arg-type]
    assert r.mode == "off" and r.seen == 0 and r.kept == 0
