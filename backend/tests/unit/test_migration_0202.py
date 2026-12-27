"""Migration 0202 (UX-526): two new tables and nothing else - the hidden player of each day and what each reader tried -, a bounded lock wait
and a downgrade that never deletes what a reader played. The privileges are proved in ``tests/integration/test_db_roles.py``."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

from fbi.statmath.player_path import TRIES

ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "migrations" / "versions" / "0202_daily_challenge.py"
GRANTS = ROOT / "deploy" / "vps" / "db" / "grants.sql"


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("migration_0202", MIGRATION)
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


def columns(sql: str, table: str) -> list[str]:
    block = sql[sql.index(f"CREATE TABLE {table}"):]
    block = block[:block.index(");")]
    return [line.split()[0] for line in block.splitlines()[1:] if line.strip() and line.strip().split()[0] not in ("PRIMARY", "CONSTRAINT", ")")]


def test_revision_chains_on_0201() -> None:
    m = load()
    assert (m.revision, m.down_revision) == ("0202", "0201") and m.TRIES == TRIES


def test_upgrade_creates_two_tables_and_changes_none() -> None:
    statements = render("upgrade")
    assert statements[0] == "SET LOCAL lock_timeout = '10s'"
    sql = " ".join(statements)
    assert sql.count("CREATE TABLE") == 2 and sql.count("CREATE INDEX") == 2
    assert "REFERENCES auth.users(id) ON DELETE RESTRICT" in sql and "REFERENCES core.players(id) ON DELETE CASCADE" in sql
    for word in ("INSERT", "UPDATE ", "ALTER TABLE", "DROP", "email", "device"):
        assert word not in sql, word


def test_what_is_kept_of_a_day_and_of_a_reader() -> None:
    sql = " ".join(render("upgrade"))
    assert columns(sql, "customer.daily_challenges") == ["day", "player_id", "clues", "created_at"]
    assert columns(sql, "customer.challenge_plays") == ["user_id", "day", "tried", "solved", "finished_at", "created_at"]


def test_downgrade_refuses_while_somebody_played() -> None:
    statements = render("downgrade")
    assert "IF EXISTS (SELECT 1 FROM customer.challenge_plays) THEN" in statements[1] and "RAISE EXCEPTION" in statements[1]
    assert statements[2:] == ["DROP TABLE IF EXISTS customer.challenge_plays", "DROP TABLE IF EXISTS customer.daily_challenges"]


def test_grants_sql_names_both() -> None:
    grants = GRANTS.read_text(encoding="utf-8")
    assert "'customer.daily_challenges:INSERT', 'customer.challenge_plays:INSERT, UPDATE, DELETE'," in grants
