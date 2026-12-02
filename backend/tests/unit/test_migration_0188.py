"""Migration 0188 (IA-254): one new append-only table, ``ai.pick_explanations`` - nothing else, no data, a bounded lock wait. Its versions and
verdicts are the code's."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

from fbi.chronicle import basic_chronicle, pick_explanation

ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "migrations" / "versions" / "0188_pick_explanations_shadow.py"


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("migration_0188", MIGRATION)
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


def test_revision_chains_on_0187() -> None:
    m = load()
    assert (m.revision, m.down_revision) == ("0188", "0187")


def test_upgrade_creates_one_append_only_table_and_writes_no_row() -> None:
    statements = render("upgrade")
    assert statements[0] == "SET LOCAL lock_timeout = '10s'"
    sql = "\n".join(statements)
    assert sql.count("CREATE TABLE") == 1 and "CREATE TABLE ai.pick_explanations" in sql
    assert "BEFORE UPDATE OR DELETE ON ai.pick_explanations" in sql and "ai.refuse_change()" in sql
    assert "pick_id        BIGINT       NOT NULL UNIQUE" in sql, "one row per pick: the first copy is the original"
    assert "CHECK (built_at < kickoff_at)" in sql, "what is kept was built before kick-off"
    for verb in ("INSERT", "UPDATE ai.", "DELETE FROM", "TRUNCATE", "ALTER TABLE"):
        assert verb not in sql


def test_the_tables_words_are_the_codes() -> None:
    m = load()
    assert set(m.VERDICTS) == set(pick_explanation.VERDICTS)
    sql = "\n".join(render("upgrade"))
    assert "pick-explanation-v" in sql and pick_explanation.VERSION.startswith("pick-explanation-v")
    assert "basic-chronicle-v" in sql and basic_chronicle.VERSION.startswith("basic-chronicle-v")


def test_downgrade_drops_only_that_table() -> None:
    sql = "\n".join(render("downgrade"))
    assert sql.count("DROP TABLE") == 1 and "ai.pick_explanations" in sql
