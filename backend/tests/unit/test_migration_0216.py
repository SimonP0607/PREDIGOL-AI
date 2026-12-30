"""Migration 0216 (UX-594): how much a reader is told, of which team, of which match and at what hours - a bounded lock wait, the choices of who had left
something kept as they were, and a downgrade that never takes away what a reader chose. The privileges are proved in ``tests/integration/test_db_roles.py``."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType
from typing import get_args

from fbi.customer import push

MIGRATION = Path(__file__).resolve().parents[2] / "migrations" / "versions" / "0216_reader_notices.py"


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
    assert set(m.LEFT) == set(push.CATEGORIES) and set(m.CATEGORIES) == set(get_args(push.Category))
    assert m.OF_A_TEAM == push.OF_A_TEAM


def test_who_had_left_something_keeps_what_they_had_and_gets_nothing_they_did_not_ask_for() -> None:
    m = load()
    asked = {c for c in push.CATEGORIES if c not in push.IMPORTANT and c not in m.LEFT_BEFORE}
    assert set(m.ONLY_IF_ASKED) == asked, "the new kinds that «Lo importante» does not bring either"
    sql = " ".join(render("upgrade"))
    assert sql.count("UPDATE ") == 1 and "SET notice_level = 'mine'" in sql and "WHERE push_off <> '{}'" in sql


def test_upgrade_waits_ten_seconds_at_most_and_declares_nothing_on_the_matches() -> None:
    statements = render("upgrade")
    assert statements[0] == "SET LOCAL lock_timeout = '10s'"
    sql = " ".join(statements)
    assert "REFERENCES" not in sql, "a foreign key would lock core.fixtures, which is written all day"
    assert "CHECK (muted <> (goals OR more OR minutes_before IS NOT NULL))" in sql and "ADD COLUMN quiet_" not in sql
    for word in ("INSERT", "DELETE", "DROP COLUMN", "CREATE TABLE"):
        assert word not in sql, word


def test_downgrade_refuses_while_a_reader_has_something_of_it() -> None:
    refuse = render("downgrade")[1]
    assert "RAISE EXCEPTION" in refuse and "notice_level <> 'important'" in refuse and "quiet_from IS NOT NULL" in refuse
    assert "notices IS NOT NULL" in refuse and "minutes_before IS NULL OR goals OR more" in refuse
