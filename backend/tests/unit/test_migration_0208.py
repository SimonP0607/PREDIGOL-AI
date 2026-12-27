"""Migration 0208 (IA-604): the tier check of ``raw.backfill_tasks`` becomes wide enough for every expansion batch to come (1 to 99), under the
same name, validated, with a bounded lock wait and no row read or written; the downgrade restores the range of 0178 and never hides history."""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "migrations" / "versions" / "0208_backfill_tier_range_wide.py"
CONFIG = ROOT / "config" / "expansion.yaml"


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("migration_0208", MIGRATION)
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


def test_revision_chains_on_0207() -> None:
    m = load()
    assert (m.revision, m.down_revision) == ("0208", "0207")


def test_upgrade_widens_the_check_under_its_own_name_and_validates_it() -> None:
    statements = render("upgrade")
    assert statements == [
        "SET LOCAL lock_timeout = '10s'",
        "ALTER TABLE raw.backfill_tasks DROP CONSTRAINT IF EXISTS backfill_tasks_tier_check",
        "ALTER TABLE raw.backfill_tasks ADD CONSTRAINT backfill_tasks_tier_check CHECK (tier BETWEEN 1 AND 99) NOT VALID",
        "ALTER TABLE raw.backfill_tasks VALIDATE CONSTRAINT backfill_tasks_tier_check",
    ]


def test_downgrade_puts_back_the_range_of_0178() -> None:
    sql = " ".join(render("downgrade"))
    assert "CHECK (tier BETWEEN 1 AND 13) NOT VALID" in sql and "VALIDATE CONSTRAINT backfill_tasks_tier_check" in sql
    assert "DELETE" not in sql


def test_the_range_covers_every_expansion_tier() -> None:
    tiers = [int(t) for t in re.findall(r"^\s*tier:\s*(\d+)", CONFIG.read_text(encoding="utf-8"), re.M)]
    assert max(tiers) == 17 and min(tiers) >= 1
