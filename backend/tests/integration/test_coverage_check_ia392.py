"""IA-392 against a real database: the worker's daily ``coverage_check`` books one run; a day short of the plan leaves the alarm in it.

The day's figures are the coverage's own (``chronicle_coverage.of_days``), replaced here by a day of each kind; the book of runs is
real."""

from __future__ import annotations

from typing import Any

import psycopg
import pytest

from fbi.api.services import chronicle_coverage

pytestmark = pytest.mark.integration

CAUSES = ("no_packet", "taken_back", "refused", "invalid", "no_story", "never_tried")


def days(eligible: int, told: int, never: int = 0) -> dict[str, Any]:
    """Eight days as ``of_days`` gives them: six before, the closed day, and today (being played)."""
    def one(d: str, e: int, t: int, n: int = 0) -> dict[str, Any]:
        not_told = dict.fromkeys(CAUSES, 0) | {"refused": e - t - n, "never_tried": n}
        return {"day": d, "eligible": e, "told": t, "share": t / e if e else None, "told_basic": 0, "share_with_basic": None,
                "with_facts": e, "not_told": not_told, "cost_usd": 0.6, "cost_per_told": 0.0063, "worst": []}
    before = [one(f"2026-12-{8 + i:02d}", 100, 97) for i in range(6)]
    return {"days": [*before, one("2026-12-14", eligible, told, never), one("2026-12-15", 10, 2)]}


def test_the_daily_check_books_a_run_with_the_alarm_of_a_short_day_and_a_clean_one_otherwise(
        migrated_database: str, monkeypatch: pytest.MonkeyPatch) -> None:
    from apps.worker import scheduler

    from fbi.core.logging import configure

    configure("INFO")
    monkeypatch.setattr(scheduler, "_connect", lambda: psycopg.connect(migrated_database))
    ledger = psycopg.connect(migrated_database, autocommit=True)

    def last() -> tuple[Any, ...]:
        row = ledger.execute("SELECT status, errors, last_error, rows_written FROM raw.ingestion_runs WHERE job_type = 'coverage_check' "
                             "ORDER BY id DESC LIMIT 1").fetchone()
        assert row is not None
        return tuple(row)

    ledger.execute("DELETE FROM raw.ingestion_runs WHERE job_type = 'coverage_check'")
    try:
        monkeypatch.setattr(chronicle_coverage, "of_days", lambda conn, *, at, days_=None, **kw: days(155, 140, never=2))
        scheduler._coverage_check_now()
        status, errors, last_error, written = last()
        assert (status, errors, written) == ("partial", 2, 155)
        assert "ops.coverage_alarm" in last_error and "never_tried" in last_error
        monkeypatch.setattr(chronicle_coverage, "of_days", lambda conn, *, at, days_=None, **kw: days(155, 153))
        scheduler._coverage_check_now()
        assert last()[:2] == ("completed", 0) and last()[3] == 155, "the closed day, not today's ten matches"
    finally:
        ledger.execute("DELETE FROM raw.ingestion_runs WHERE job_type = 'coverage_check'")
        ledger.close()
