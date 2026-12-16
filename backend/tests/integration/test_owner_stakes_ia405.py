"""IA-405 on the real schema: the owner's report of the units in shadow reads the selections of the day and the settled outcome of their
decisions (``fbi.ops.owner_stakes.load``), a pick and a parlay. One transaction, rolled back."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest

from fbi.ops import owner_stakes as os_

from .conftest import Seed
from .helpers import scalar

pytestmark = pytest.mark.integration
KICK = datetime(2026, 12, 15, 20, 0, tzinfo=UTC)
AT = datetime(2026, 12, 21, 18, 10, tzinfo=UTC)


def decision(db: psycopg.Connection[Any], seed: Seed, *, odds: str, result: str | None, n: int) -> int:
    did = int(scalar(db.execute(
        "INSERT INTO intel.decisions (decision_version, known_at, checkpoint, fixture_id, kickoff_at, market_key, selection, line, model_name, "
        "odds, p_model, p_cal, p_market, ev_raw, ev_cal, filters, state, context_status, input_hash, calibrator_role) "
        "VALUES ('decision-v1', %s, 'T-3h', %s, %s, 'OU', 'Over', 2.5, 'dixon_coles', %s, 0.6, 0.62, 0.55, 0.1, 0.05, '[]', 'APROBADO', "
        "'PENDING', %s, 'CHAMPION') RETURNING id", (KICK - timedelta(hours=3), seed.fixture_id, KICK, Decimal(odds), f"ia405-{n}"))))
    if result is not None:
        db.execute("INSERT INTO intel.decision_outcomes (decision_id, settled_at, result_status, profit_flat, profit_staked, version, computed_at) "
                   "VALUES (%s, %s, %s, 0, 0, 'outcome-v1', %s)", (did, KICK + timedelta(hours=2), result, AT))
    return did


def selection(db: psycopg.Connection[Any], *, kind: str, rank: int, ids: list[int], odds: str, units: str) -> None:
    db.execute("INSERT INTO intel.day_selections (day, rule_version, kind, rank, decision_ids, selected_at, odds, p_est, ev, stake_units) "
               "VALUES (%s, 'daily-set-v7', %s, %s, %s, %s, %s, 0.6, 0.05, %s)",
               (date(2026, 12, 15), kind, rank, ids, KICK - timedelta(hours=3), Decimal(odds), Decimal(units)))


def test_the_report_reads_the_selections_and_their_settled_legs(db: psycopg.Connection[Any], seed: Seed) -> None:
    a = decision(db, seed, odds="1.80", result="win", n=1)
    b = decision(db, seed, odds="1.50", result="win", n=2)
    c = decision(db, seed, odds="1.60", result="loss", n=3)
    d = decision(db, seed, odds="2.00", result=None, n=4)
    selection(db, kind="pick", rank=1, ids=[a], odds="1.80", units="0.75")
    selection(db, kind="parlay", rank=1, ids=[b, c], odds="2.40", units="0.25")
    selection(db, kind="pick", rank=2, ids=[d], odds="2.00", units="1")
    lines = os_.load(db, until=date(2026, 12, 21))
    assert [(x.kind, x.units, x.settled, x.calibrated) for x in lines] == [
        ("parlay", Decimal("0.25"), True, True), ("pick", Decimal("0.75"), True, True), ("pick", Decimal("1.00"), False, True)]
    t = os_.Totals.of(lines)
    assert (t.lines, t.profit_fixed, t.profit_variable) == (2, Decimal("-0.20"), Decimal("0.3500")), "pick +0,80/+0,60; parlay -1/-0,25"
    _, text, counted = os_.report(lines, at=AT)
    assert counted == 2 and "Semana del 14-12 al 20-12: 2 liquidadas." in text
