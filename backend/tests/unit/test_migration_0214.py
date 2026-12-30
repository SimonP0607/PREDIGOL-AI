"""Migration 0214 (UX-564): who is out of the group, by their account, and up to where a question is in the owner's chat - one table and one empty column, a bounded lock
wait and a downgrade that never lets anybody back in by itself. The privileges are proved in ``tests/integration/test_db_roles.py``."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "migrations" / "versions" / "0214_telegram_put_out.py"
GRANTS = ROOT / "deploy" / "vps" / "db" / "grants.sql"


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("migration_0214", MIGRATION)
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


def test_it_follows_0213_and_touches_no_row() -> None:
    m = load()
    assert (m.revision, m.down_revision) == ("0214", "0213")
    statements = render("upgrade")
    assert statements[0] == "SET LOCAL lock_timeout = '10s'"
    sql = " ".join(statements)
    assert sql.count("CREATE TABLE") == 1 and "user_id BIGINT      PRIMARY KEY REFERENCES auth.users(id)" in sql
    assert sql.count("ALTER TABLE") == 1 and "customer.support_tickets ADD COLUMN owner_has BIGINT CHECK (owner_has > 0);" in sql
    for word in ("INSERT", "UPDATE ", "DROP TABLE", "DEFAULT", "NOT NULL REFERENCES", "first_name", "username"):
        assert word not in sql, word


def test_downgrade_refuses_while_somebody_is_out() -> None:
    statements = render("downgrade")
    assert "RAISE EXCEPTION" in statements[1] and "FROM customer.telegram_group_put_out)" in statements[1]
    assert statements[-2:] == ["ALTER TABLE customer.support_tickets DROP COLUMN IF EXISTS owner_has", "DROP TABLE IF EXISTS customer.telegram_group_put_out"]


def test_the_messenger_reads_whose_account_is_out_and_nothing_else_of_it() -> None:
    grants = GRANTS.read_text(encoding="utf-8")
    messenger = grants.split("-- messenger:begin")[1].split("-- messenger:end")[0]
    assert "'customer.telegram_group_put_out: SELECT (user_id)'," in messenger and messenger.count("telegram_group_put_out") == 1
    assert "'customer.telegram_group_put_out:INSERT, UPDATE, DELETE'," in grants
