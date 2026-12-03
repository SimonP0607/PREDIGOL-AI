"""Migration 0191 (IA-260): two new append-only tables (pre-registered hypotheses, daily reports) - nothing else, no data, a bounded lock wait."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

from fbi.parlaylab import patterns
from fbi.picks import parlay_lab_report

ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "migrations" / "versions" / "0191_parlay_lab_preregistration.py"


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("migration_0191", MIGRATION)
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


def test_revision_chains_on_0190() -> None:
    m = load()
    assert (m.revision, m.down_revision) == ("0191", "0190")


def test_upgrade_creates_two_append_only_tables_and_writes_no_row() -> None:
    statements = render("upgrade")
    assert statements[0] == "SET LOCAL lock_timeout = '10s'"
    sql = "\n".join(statements)
    assert sql.count("CREATE TABLE") == 2
    for table in ("parlay_lab_hypotheses", "parlay_lab_reports"):
        assert f"CREATE TABLE ai.{table}" in sql and f"{table}_append_only BEFORE UPDATE OR DELETE ON ai.{table}" in sql
    assert "key             TEXT         NOT NULL UNIQUE" in sql, "a hypothesis is registered once"
    assert "UNIQUE (rule_version, day)" in sql, "one report per product day"
    for verb in ("INSERT", "UPDATE ai.", "DELETE FROM", "TRUNCATE", "ALTER TABLE"):
        assert verb not in sql


def test_the_tables_words_are_the_codes() -> None:
    m = load()
    assert set(m.METRICS) == set(patterns.METRICS) and set(m.DIRECTIONS) == set(patterns.DIRECTIONS)
    sql = "\n".join(render("upgrade"))
    assert patterns.VERSION.startswith("parlay-lab-patterns-v") and "parlay-lab-patterns-v" in sql
    assert parlay_lab_report.VERSION.startswith("parlay-lab-report-v") and "parlay-lab-report-v" in sql


def test_downgrade_drops_only_those_tables() -> None:
    drops = [s for s in render("downgrade") if s.startswith("DROP TABLE")]
    assert [d.split(".")[1] for d in drops] == ["parlay_lab_reports", "parlay_lab_hypotheses"]
