"""Migration 0192 (IA-272): only the two checks on the number of legs of the laboratory change, to 1-20, validated without a rewrite."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "migrations" / "versions" / "0192_parlay_lab_long_legs.py"


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("migration_0192", MIGRATION)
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


def test_revision_chains_on_0191() -> None:
    m = load()
    assert (m.revision, m.down_revision) == ("0192", "0191")


def test_only_the_leg_checks_change_with_a_bounded_lock_and_no_rewrite() -> None:
    up = render("upgrade")
    assert up[0] == "SET LOCAL lock_timeout = '10s'"
    body = " ".join(up[1:])
    assert "BETWEEN 1 AND 20) NOT VALID" in body and body.count("VALIDATE CONSTRAINT") == 2
    assert "parlay_lab_combos_n_legs_check" in body and "parlay_lab_legs_leg_no_check" in body
    assert not any(word in body.upper() for word in ("INSERT", "UPDATE ", "DELETE", "ALTER COLUMN", "DROP TABLE"))
    down = " ".join(render("downgrade"))
    assert "BETWEEN 2 AND 5" in down and "BETWEEN 1 AND 5" in down
