"""«¿Quién gana?» (UX-527), its rules and its migration (0203): the result at ninety minutes, PrediGol's call, a share, and one new table and
nothing else. The privileges are proved in ``tests/integration/test_db_roles.py``."""

from __future__ import annotations

import importlib.util
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from types import ModuleType

import pytest

from fbi.api.services.forecast import ResultForecast
from fbi.api.services.votes import _split, call_of
from fbi.customer.votes import outcome

ROOT = Path(__file__).resolve().parents[2]


def test_the_result_at_ninety_minutes() -> None:
    assert (outcome(2, 1), outcome(0, 0), outcome(1, 3)) == ("home", "draw", "away")


@pytest.mark.parametrize(("home", "draw", "away", "call"), [
    ("0.46", "0.28", "0.26", "home"), ("0.20", "0.30", "0.50", "away"), ("0.30", "0.40", "0.30", "draw"),
    ("0.34", "0.34", "0.32", "home"), ("0.20", "0.40", "0.40", "draw")])
def test_predigols_call_is_the_likeliest_and_the_first_of_two_equal_ones(home: str, draw: str, away: str, call: str) -> None:
    said = ResultForecast(home=Decimal(home), draw=Decimal(draw), away=Decimal(away), calibration="CALIBRATED", known_at=datetime(2026, 12, 28, tzinfo=UTC))
    assert call_of(said) == call


def test_a_share_needs_the_three_results() -> None:
    shares = _split({"home": 11, "draw": 4, "away": 5})
    assert shares is not None and (shares.home, shares.draw, shares.away) == (0.55, 0.2, 0.25)
    assert _split({"home": 0, "draw": 0, "away": 0}) is None and _split({"home": 0.6, "away": 0.4}) is None


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("migration_0203", ROOT / "migrations" / "versions" / "0203_match_votes.py")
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


def test_the_migration_creates_one_table_and_changes_none() -> None:
    m = load()
    assert (m.revision, m.down_revision) == ("0203", "0202")
    statements = render("upgrade")
    assert statements[0] == "SET LOCAL lock_timeout = '10s'"
    sql = " ".join(statements)
    assert sql.count("CREATE TABLE") == 1 and sql.count("CREATE INDEX") == 1
    assert "REFERENCES auth.users(id) ON DELETE RESTRICT" in sql and "REFERENCES core.fixtures(id) ON DELETE CASCADE" in sql
    for word in ("INSERT", "UPDATE ", "ALTER TABLE", "DROP", "email"):
        assert word not in sql, word


def test_the_downgrade_never_deletes_a_vote() -> None:
    statements = render("downgrade")
    assert "IF EXISTS (SELECT 1 FROM customer.match_votes) THEN" in statements[1] and "RAISE EXCEPTION" in statements[1]
    assert statements[2:] == ["DROP TABLE IF EXISTS customer.match_votes"]


def test_grants_sql_names_the_table() -> None:
    grants = (ROOT / "deploy" / "vps" / "db" / "grants.sql").read_text(encoding="utf-8")
    assert "'customer.match_votes:INSERT, UPDATE, DELETE'," in grants
