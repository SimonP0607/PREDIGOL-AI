"""Migration 0217 (UX-603): the owner's bot can write a message again and each side of the system leaves its half for it - a bounded lock wait, every kind of message
the code writes accepted, and a downgrade that never throws away a message of the new kinds. The privileges are proved in ``tests/integration/test_db_roles.py``."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

from fbi.notify import service, side

MIGRATION = Path(__file__).resolve().parents[2] / "migrations" / "versions" / "0217_owner_bot.py"


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("migration_0217", MIGRATION)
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


def test_it_follows_0216_and_knows_every_kind_and_part_of_the_code() -> None:
    m = load()
    assert (m.revision, m.down_revision) == ("0217", "0216")
    assert set(m.KINDS) == set(service.KINDS) and m.PARTS == side.PARTS


def test_upgrade_waits_ten_seconds_at_most_and_reads_the_messages_kept_without_stopping_them() -> None:
    statements = render("upgrade")
    assert statements[0] == "SET LOCAL lock_timeout = '10s'"
    sql = " ".join(" ".join(statements).split())
    assert "NOT VALID" in sql and "VALIDATE CONSTRAINT notifications_kind_check" in sql
    assert "ADD COLUMN message_id BIGINT" in sql and "ADD COLUMN edited_at TIMESTAMPTZ" in sql, "neither has a default: no row is written again"
    assert "DROP COLUMN notices" in sql and "customer.telegram_links" in sql
    for word in ("INSERT", "DELETE", "UPDATE ", "REFERENCES"):
        assert word not in sql, word


def test_downgrade_refuses_while_the_owner_has_a_message_of_the_new_kinds() -> None:
    m, statements = load(), render("downgrade")
    refuse = statements[1]
    assert "RAISE EXCEPTION" in refuse and all(f"'{k}'" in refuse for k in m.KINDS_BEFORE) and not [k for k in ("picks_day", "release", "exa_cut") if f"'{k}'" in refuse]
    sql = " ".join(" ".join(statements).split())
    assert "ADD COLUMN notices BOOLEAN NOT NULL DEFAULT true" in sql and "DROP TABLE audit.owner_side" in sql
