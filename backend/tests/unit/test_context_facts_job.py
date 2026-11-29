"""IA-228: the one scheduled pass of the three calculated context facts turns nothing on, reads no module whose switch is off, and a module that fails
does not stop the others."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any, cast

import pytest

from fbi.ai import calendar_facts, people_facts, stakes_facts
from fbi.ai import context_facts_job as job

NOW = datetime(2026, 11, 29, 15, 37, tzinfo=UTC)


class Conn:
    """What ``run_pass`` asks of a connection: a transaction per module and a commit after each."""

    def __init__(self) -> None:
        self.commits = 0
        self.entered = 0
        self.failed = 0

    @contextmanager
    def transaction(self) -> Any:
        self.entered += 1
        try:
            yield
        except Exception:
            self.failed += 1
            raise

    def commit(self) -> None:
        self.commits += 1


def module(mode: str, *, created: int = 0, refused: tuple[str, ...] = (), boom: bool = False) -> Any:
    calls: list[datetime] = []

    def run(conn: Any, *, at: datetime, write: bool | None = None) -> Any:
        calls.append(at)
        assert write is True, "the pass writes: the switch was already read"
        if boom:
            raise RuntimeError("a query failed")
        return SimpleNamespace(matches=3, facts=created + len(refused), created=created, errors=list(refused))

    return SimpleNamespace(SWITCH="X", mode=lambda env=None: mode, run=run, calls=calls)


def test_the_switches_are_the_three_modules_own_and_all_are_born_off() -> None:
    assert job.SWITCHES == (stakes_facts.SWITCH, calendar_facts.SWITCH, people_facts.SWITCH) == ("FBI_STAKES_FACTS", "FBI_CALENDAR_FACTS", "FBI_PEOPLE_FACTS")
    assert job.modes({}) == {"stakes": "off", "calendar": "off", "people": "off"} and not job.any_on({})
    assert job.modes({"FBI_CALENDAR_FACTS": "on"}) == {"stakes": "off", "calendar": "on", "people": "off"} and job.any_on({"FBI_CALENDAR_FACTS": "on"})
    assert not job.any_on({"FBI_CALENDAR_FACTS": "shadow"}), "anything that is not an explicit on is off"


def test_no_fixed_pass_of_the_planner_starts_at_the_minute_of_this_one() -> None:
    hours = [int(h) for h in job.HOURS.split(",")]
    assert hours == sorted(set(hours)) and len(hours) == 8 and 0 <= job.MINUTE < 60
    taken = {(5, 44), (7, 20), (8, 0), (8, 30), (4, 58), (10, 58), (16, 58), (22, 58)}
    assert not taken & {(h, job.MINUTE) for h in hours}


def test_a_module_that_is_off_is_not_read_and_each_one_that_ran_commits_on_its_own(monkeypatch: pytest.MonkeyPatch) -> None:
    off, on, other = module("off"), module("on", created=4, refused=("7:home:IncompleteFactError",)), module("on", created=1)
    monkeypatch.setattr(job, "MODULES", (("stakes", off), ("calendar", on), ("people", other)))
    conn = Conn()
    report = job.run_pass(cast(Any, conn), now=NOW)
    assert off.calls == [] and on.calls == [NOW] and other.calls == [NOW]
    assert report.skipped == ["stakes"] and conn.commits == 2 and conn.entered == 2
    assert report.ran == {"calendar": {"matches": 3, "facts": 5, "created": 4, "refused": 1}, "people": {"matches": 3, "facts": 1, "created": 1, "refused": 0}}
    assert report.errors == ["calendar:7:home:IncompleteFactError"], "a fact the store refused is named, not hidden"
    assert report.as_json()["version"] == job.VERSION


def test_a_module_that_fails_is_reported_and_the_next_one_still_runs(monkeypatch: pytest.MonkeyPatch) -> None:
    broken, fine = module("on", boom=True), module("on", created=2)
    monkeypatch.setattr(job, "MODULES", (("stakes", broken), ("people", fine)))
    conn = Conn()
    report = job.run_pass(cast(Any, conn), now=NOW)
    assert report.errors == ["stakes:RuntimeError"] and "stakes" not in report.ran and conn.failed == 1
    assert report.ran["people"]["created"] == 2 and conn.commits == 1, "only the module that finished is committed"


def test_with_every_switch_off_nothing_is_read_or_committed(monkeypatch: pytest.MonkeyPatch) -> None:
    a, b = module("off"), module("off")
    monkeypatch.setattr(job, "MODULES", (("stakes", a), ("calendar", b)))
    conn = Conn()
    report = job.run_pass(cast(Any, conn), now=NOW, commit=False)
    assert report.ran == {} and report.skipped == ["stakes", "calendar"] and conn.commits == 0 and conn.entered == 0
