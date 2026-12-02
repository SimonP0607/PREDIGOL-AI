"""The job that keeps the explanation of a parlay before its first match (``parlay-explanation-job-v1``, IA-259): born off, no model, no money, one
row per parlay, registered everywhere a job must be."""

from __future__ import annotations

import importlib.util
import inspect
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType

import pytest
from apps.worker import scheduler as worker

from fbi.chronicle import parlay_explanation
from fbi.chronicle import parlay_explanation_job as job
from fbi.ops import flow, run_watchdog

ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "migrations" / "versions" / "0190_parlay_explanations_shadow.py"


def migration() -> ModuleType:
    spec = importlib.util.spec_from_file_location("migration_0190", MIGRATION)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def render(direction: str) -> str:
    statements: list[str] = []

    class Recorder:
        @staticmethod
        def execute(sql: str) -> None:
            statements.append(sql)

    module = migration()
    vars(module)["op"] = Recorder
    getattr(module, direction)()
    return "\n".join(statements)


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
    assert 'parlay_explanation_job.mode() == "shadow"' in scheduler and f'"{job.JOB}"' in scheduler
    web = (ROOT.parent / "web" / "src" / "live" / "flowStages.ts").read_text()
    assert f'"{job.JOB}"' in web


def test_the_job_calls_no_model_spends_nothing_and_decides_nothing() -> None:
    source = inspect.getsource(job)
    for word in ("call_json", "UsageLedger", "capability_budget", "llm", "ai.usage"):
        assert word not in source, word
    for table in ("UPDATE ", "DELETE FROM", "intel.decisions", "ai.decision", "ai.match_packets (", "INSERT INTO picks"):
        assert table not in source.replace("UPDATE OR", ""), table
    assert job.INSERT_SQL.count("INSERT INTO") == 1 and "ai.parlay_explanations" in job.INSERT_SQL
    assert "ON CONFLICT (parlay_id) DO NOTHING" in job.INSERT_SQL, "the first copy is the original: a second one is never written"


def test_the_candidates_are_ready_parlays_with_no_match_started_and_not_kept() -> None:
    sql = job.CANDIDATES_SQL
    assert "p.status = 'READY'" in sql and "p.ready_at IS NOT NULL" in sql
    assert "f.kickoff_at <= %(at)s" in sql, "a parlay with a match already started is never taken"
    assert "ai.parlay_explanations" in sql and "NOT EXISTS" in sql
    assert job.MAX_PER_RUN == 20


def test_with_the_switch_off_a_pass_reads_and_writes_nothing() -> None:
    class Boom:
        def cursor(self, *a: object, **k: object) -> None:
            raise AssertionError("the pass touched the database with the switch off")

    r = job.run(Boom(), at=datetime.now(UTC), mode_word="off")  # type: ignore[arg-type]
    assert r.mode == "off" and r.seen == 0 and r.kept == 0


def test_the_migration_creates_one_append_only_table_and_writes_no_row() -> None:
    m = migration()
    assert (m.revision, m.down_revision) == ("0190", "0189")
    sql = render("upgrade")
    assert sql.startswith("SET LOCAL lock_timeout = '10s'")
    assert sql.count("CREATE TABLE") == 1 and "CREATE TABLE ai.parlay_explanations" in sql
    assert "BEFORE UPDATE OR DELETE ON ai.parlay_explanations" in sql and "ai.refuse_change()" in sql
    assert "parlay_id        BIGINT       NOT NULL UNIQUE" in sql, "one row per parlay: the first copy is the original"
    assert "CHECK (built_at < first_kickoff_at)" in sql and "CHECK (ready_at <= built_at)" in sql
    for verb in ("INSERT", "UPDATE ai.", "DELETE FROM", "TRUNCATE", "ALTER TABLE"):
        assert verb not in sql


def test_the_tables_words_are_the_codes() -> None:
    assert set(migration().VERDICTS) == {parlay_explanation.COMBINABLE, parlay_explanation.NO_COMBINABLE}
    assert parlay_explanation.VERSION.startswith("parlay-explanation-v") and "parlay-explanation-v" in render("upgrade")


def test_downgrade_drops_only_that_table() -> None:
    sql = render("downgrade")
    assert sql.count("DROP TABLE") == 1 and "ai.parlay_explanations" in sql
