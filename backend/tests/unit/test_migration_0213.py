"""Migration 0213 (UX-563): four new tables and one more category of the notices - a bounded lock wait and a downgrade that never deletes a reader's
group nor what they said. The privileges are proved in ``tests/integration/test_db_roles.py``."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

from fbi.customer import pools, push
from fbi.statmath.score_game import MOST_GOALS

ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "migrations" / "versions" / "0213_score_pools.py"
GRANTS = ROOT / "deploy" / "vps" / "db" / "grants.sql"
TABLES = ("customer.pools", "customer.pool_members", "customer.score_guesses", "customer.pool_calls")


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("migration_0213", MIGRATION)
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


def test_it_follows_0212_and_keeps_the_limits_of_the_code() -> None:
    m = load()
    assert (m.revision, m.down_revision) == ("0213", "0212") and m.MOST_GOALS == MOST_GOALS
    sql = " ".join(render("upgrade"))
    assert f"char_length(name) BETWEEN {pools.SHORTEST} AND {pools.LONGEST}" in sql and "code ~ '^[a-z0-9]{12}$'" in sql
    assert set(m.LEFT_BEFORE) | {"pools"} == set(push.CATEGORIES) - {"goals"}, "0216 adds the goals"


def test_upgrade_adds_four_tables_and_a_category_and_touches_no_row() -> None:
    statements = render("upgrade")
    assert statements[0] == "SET LOCAL lock_timeout = '10s'"
    sql = " ".join(statements)
    assert sql.count("CREATE TABLE") == 4 and all(f"CREATE TABLE {t} (" in sql for t in TABLES)
    assert sql.count("ALTER TABLE") == 2 and "push_notices_category_check" in sql and "preferences_push_off_check" in sql
    for word in ("INSERT", "UPDATE ", "DROP TABLE", "email"):
        assert word not in sql, word


def test_downgrade_refuses_while_a_reader_has_something_of_it() -> None:
    statements = render("downgrade")
    refuse = statements[1]
    assert "RAISE EXCEPTION" in refuse and "FROM customer.pools)" in refuse and "FROM customer.score_guesses)" in refuse and "'pools' = ANY(push_off)" in refuse
    assert statements[-4:] == [f"DROP TABLE IF EXISTS {t}" for t in reversed(TABLES)]


def test_the_messenger_never_learns_a_score() -> None:
    messenger = GRANTS.read_text(encoding="utf-8").split("-- messenger:begin")[1].split("-- messenger:end")[0]
    assert "'customer.score_guesses: SELECT (user_id, fixture_id)'," in messenger and "pool_calls" not in messenger
    held = next(line for line in messenger.splitlines() if "customer.pools:" in line)
    assert "code" not in held and "owner_id" not in held
