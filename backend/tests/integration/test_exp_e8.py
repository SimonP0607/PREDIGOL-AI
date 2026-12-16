"""EXP-E8's counter on a real database (RP-9.8): the launcher's gate finds it, reports the sample out of 300 and never starts it (no runner)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

import psycopg
import pytest
from scripts import exp_run

from fbi.ai import exp_e8
from fbi.research import exp_conditions

pytestmark = pytest.mark.integration

NOW = datetime(2026, 12, 1, 12, tzinfo=UTC)


def test_on_an_empty_database_it_counts_zero_of_300_and_is_never_due_or_launched(db: psycopg.Connection[Any]) -> None:
    exp_conditions.unregister("EXP-E8")
    try:
        exp_run.load_plugins()
        assert exp_e8.count(db, date(2026, 11, 26)) == 0
        state = exp_conditions.check(db, "EXP-E8", at=NOW, model_code="code")
        assert (state.due, state.code, state.sample, state.required) == (False, "sample", 0, 300)
        assert "EXP-E8" not in [d.experiment for d in exp_conditions.due_now(db, at=NOW, model_code="code")]
    finally:
        for key in ("EXP-E1", "EXP-E2", "EXP-E3", "EXP-E4", "EXP-E6", "EXP-E7", "EXP-E8", "EXP-E9", "EXP-E10", "EXP-E11"):
            exp_conditions.unregister(key)
