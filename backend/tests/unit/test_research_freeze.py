"""While the data truth audit runs, research trains and stores nothing: the freeze switch."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import pytest

from fbi.research import loop


def test_no_switch_no_freeze(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv("FBI_RESEARCH_FROZEN", raising=False)
    monkeypatch.setattr(loop, "FREEZE_FILE", tmp_path / "research.frozen")
    assert loop.frozen() is None


@pytest.mark.parametrize("value", ["0", "false", "no", "off", ""])
def test_a_false_environment_value_does_not_freeze(monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
                                                   value: str) -> None:
    monkeypatch.setenv("FBI_RESEARCH_FROZEN", value)
    monkeypatch.setattr(loop, "FREEZE_FILE", tmp_path / "research.frozen")
    assert loop.frozen() is None


def test_the_file_freezes_and_says_why(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv("FBI_RESEARCH_FROZEN", raising=False)
    flag = tmp_path / "research.frozen"
    flag.write_text("data truth audit V2 in progress\n")
    monkeypatch.setattr(loop, "FREEZE_FILE", flag)
    assert loop.frozen() == "data truth audit V2 in progress"
    flag.write_text("")
    assert loop.frozen() == str(flag)


def test_the_environment_freezes(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("FBI_RESEARCH_FROZEN", "audit")
    monkeypatch.setattr(loop, "FREEZE_FILE", tmp_path / "absent")
    assert loop.frozen() == "FBI_RESEARCH_FROZEN=audit"


def test_the_launcher_of_the_experiments_starts_none_when_frozen(monkeypatch: pytest.MonkeyPatch) -> None:
    """The gate answers before it asks the database anything: a frozen research starts no experiment of the plan."""
    from fbi.research import launcher

    class NoDatabase:
        def __getattr__(self, name: str) -> object:
            raise AssertionError("must not ask the database")

    monkeypatch.setenv("FBI_RESEARCH_FROZEN", "audit")
    why = launcher.experiments_gate(cast(Any, NoDatabase()), datetime(2027, 1, 5, 12, tzinfo=UTC), launcher.JOBS["experiments_due"])
    assert why == "research is frozen: FBI_RESEARCH_FROZEN=audit"
