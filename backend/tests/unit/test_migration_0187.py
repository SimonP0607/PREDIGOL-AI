"""Migration 0187 (IA-249): one new append-only table, ``ai.analyses`` - nothing else, no data, a bounded lock wait. Its versions, statuses and
levels are the code's. Read back from a database in ``tests/integration/test_analysis_job_db.py``."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

from fbi.chronicle import analysis, analysis_job, plan_v2, verify

ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "migrations" / "versions" / "0187_analyses_shadow.py"


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("migration_0187", MIGRATION)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Recorder:
    def __init__(self) -> None:
        self.statements: list[str] = []

    def execute(self, sql: str) -> None:
        self.statements.append(sql)


def render(direction: str) -> list[str]:
    module = load()
    recorder = Recorder()
    vars(module)["op"] = recorder
    getattr(module, direction)()
    return recorder.statements


def test_revision_chains_on_0186() -> None:
    m = load()
    assert (m.revision, m.down_revision) == ("0187", "0186")


def test_upgrade_creates_one_append_only_table_and_writes_no_row() -> None:
    statements = render("upgrade")
    assert statements[0] == "SET LOCAL lock_timeout = '10s'"
    sql = "\n".join(statements)
    assert sql.count("CREATE TABLE") == 1 and "CREATE TABLE ai.analyses" in sql
    assert "BEFORE UPDATE OR DELETE ON ai.analyses" in sql and "ai.refuse_change()" in sql
    for verb in ("INSERT", "UPDATE ai.", "DELETE FROM", "TRUNCATE", "ALTER TABLE"):
        assert verb not in sql


def test_the_tables_words_are_the_codes() -> None:
    m = load()
    assert set(m.LEVELS) == set(analysis_job.LEVELS) == {"A", "B"}
    assert set(m.STATUSES) == {"complete", "incomplete", "failed"}
    sql = "\n".join(render("upgrade"))
    for version, pattern in ((analysis.VERSION, "analysis-v"), (plan_v2.VERSION, "content-plan-v"), (verify.VERSION, "chronicle-verify-v")):
        assert version.startswith(pattern) and f"'^{pattern}[0-9]+$'" in sql


def test_downgrade_drops_only_what_it_created() -> None:
    assert render("downgrade") == ["SET LOCAL lock_timeout = '10s'", "DROP TABLE IF EXISTS ai.analyses"]
