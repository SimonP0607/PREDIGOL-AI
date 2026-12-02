"""Migration 0189 (IA-257): four new append-only tables of the parlay laboratory - nothing else, no data, a bounded lock wait. Its words are the code's."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

from fbi.parlaylab import generator
from fbi.picks import parlay_lab_store as store

ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "migrations" / "versions" / "0189_parlay_lab.py"


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("migration_0189", MIGRATION)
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


def test_revision_chains_on_0188() -> None:
    m = load()
    assert (m.revision, m.down_revision) == ("0189", "0188")


def test_upgrade_creates_four_append_only_tables_and_writes_no_row() -> None:
    statements = render("upgrade")
    assert statements[0] == "SET LOCAL lock_timeout = '10s'"
    sql = "\n".join(statements)
    assert sql.count("CREATE TABLE") == 4
    for table in ("parlay_lab_waves", "parlay_lab_combos", "parlay_lab_legs", "parlay_lab_settlements"):
        assert f"CREATE TABLE ai.{table}" in sql and f"BEFORE UPDATE OR DELETE ON ai.{table}" in sql
    assert sql.count("ai.refuse_change()") == 4
    assert "UNIQUE (rule_version, combo_key)" in sql, "a combination is never registered twice"
    assert "CHECK (known_at < kickoff_at)" in sql, "a leg drawn after its match began cannot exist"
    assert "CHECK (NOT eligible OR (structure = 'distinct' AND p_joint IS NOT NULL))" in sql
    for verb in ("INSERT", "UPDATE ai.", "DELETE FROM", "TRUNCATE", "ALTER TABLE"):
        assert verb not in sql


def test_the_tables_words_are_the_codes() -> None:
    m = load()
    assert set(m.STRUCTURES) == {"distinct", "same_match"} and set(m.SCOPES) == {"same_day", "multiday"}
    assert set(m.METHODS) == {"product_independent", "not_computed"}
    assert set(m.RESULTS) == set(store.OUTCOME.values())
    sql = "\n".join(render("upgrade"))
    assert generator.VERSION.startswith("parlay-lab-v") and "parlay-lab-v" in sql and "parlay-lab-settle-v" in sql
    assert store.SETTLE_VERSION.startswith("parlay-lab-settle-v")
    assert set(range(2, 6)) == set(generator.N_LEGS) and "BETWEEN 2 AND 5" in sql


def test_downgrade_drops_only_those_tables_children_first() -> None:
    sql = render("downgrade")
    drops = [s for s in sql if s.startswith("DROP TABLE")]
    assert [d.split(".")[1] for d in drops] == ["parlay_lab_settlements", "parlay_lab_legs", "parlay_lab_combos", "parlay_lab_waves"]
