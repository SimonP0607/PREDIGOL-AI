"""IA-228 on a real database: with every switch off the scheduled pass writes nothing; with one switch on only that module's facts are stored, as complete
context facts, and a second pass stores nothing twice. The transaction is rolled back afterwards (``commit=False``)."""

from __future__ import annotations

from typing import Any

import psycopg
import pytest

from fbi.ai import context_facts_job as job

from .conftest import Seed
from .test_calendar_facts import AT, played, start

pytestmark = pytest.mark.integration


def stored(db: psycopg.Connection[Any], seed: Seed) -> list[tuple[Any, ...]]:
    return db.execute("SELECT kind, origin, fact_schema, side FROM ai.evidence WHERE fixture_id = %s ORDER BY kind, side", (seed.fixture_id,)).fetchall()


def test_with_the_three_switches_off_the_pass_reads_no_module_and_writes_nothing(db: psycopg.Connection[Any], seed: Seed) -> None:
    start(db, seed)
    played(db, seed, pfid=9001, days_before=3.0)
    report = job.run_pass(db, now=AT, env={}, commit=False)
    assert report.ran == {} and report.skipped == ["stakes", "calendar", "people"] and report.errors == []
    assert stored(db, seed) == []


def test_with_one_switch_on_only_that_module_writes_and_a_second_pass_does_not_duplicate(db: psycopg.Connection[Any], seed: Seed) -> None:
    start(db, seed)
    played(db, seed, pfid=9001, days_before=3.0)
    played(db, seed, pfid=9002, days_before=8.0)
    env = {"FBI_CALENDAR_FACTS": "on"}
    first = job.run_pass(db, now=AT, env=env, commit=False)
    assert first.skipped == ["stakes", "people"] and first.errors == []
    assert first.ran["calendar"]["created"] == 1 and first.ran["calendar"]["refused"] == 0
    assert stored(db, seed) == [("schedule", "own_calc", "context-fact-v1", "home")]
    again = job.run_pass(db, now=AT, env=env, commit=False)
    assert again.ran["calendar"]["created"] == 0 and len(stored(db, seed)) == 1
