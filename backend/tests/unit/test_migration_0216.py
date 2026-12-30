"""Migration 0216 (UX-594): the goals among the notices and in the bell of a match - a bounded lock wait, no row changed, and a downgrade that never
takes away what a reader chose. The privileges are proved in ``tests/integration/test_db_roles.py``."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

from fbi.customer import push

MIGRATION = Path(__file__).resolve().parents[2] / "migrations" / "versions" / "0216_goals_of_your_teams.py"


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("migration_0216", MIGRATION)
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


def test_it_follows_0215_and_knows_every_category_of_the_code() -> None:
    m = load()
    assert (m.revision, m.down_revision) == ("0216", "0215")
    assert {*m.LEFT_BEFORE, "goals"} == set(push.CATEGORIES)
    assert {*m.CATEGORIES_BEFORE, "goals"} == {*push.CATEGORIES, "reminder", "test"}


def test_upgrade_waits_ten_seconds_at_most_and_touches_no_row() -> None:
    statements = render("upgrade")
    assert statements[0] == "SET LOCAL lock_timeout = '10s'"
    sql = " ".join(statements)
    assert sql.count("'goals'") == 2 and "CHECK (goals OR minutes_before IS NOT NULL)" in sql
    for word in ("INSERT", "UPDATE ", "DELETE", "DROP COLUMN", "CREATE TABLE"):
        assert word not in sql, word


def test_downgrade_refuses_while_a_reader_has_something_of_it() -> None:
    refuse = render("downgrade")[1]
    assert "RAISE EXCEPTION" in refuse and "category = 'goals'" in refuse and "'goals' = ANY(push_off)" in refuse and "minutes_before IS NULL" in refuse
