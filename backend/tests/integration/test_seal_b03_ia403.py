"""IA-403 on the real schema: AD-B03 v2 reads the reading of ``forecast-v1-seal`` in force at 12, 24 and 48 hours before each finished
match's kick-off, with ``forecast-v1``'s beside it, and keeps one observation per match and market (``fbi.research.seal_b03``).

Two finished matches, OU 2.5 only (the other markets of the view have no rows, so they have no observation):

    M1  seal written 30 h before (price 40 h before); forecast-v1 fresh 13 h before  ->  at 12 h: price 28 h old, forecast-v1 fresh beside it
    M2  seal written 40 h before (price 41 h before) and 14 h before (price 15 h before) -> at 12 h the price is 3 h old (today's rule);
        at 24 h the reading in force is the first one, price 17 h old: the observation is at 24 h

One transaction, rolled back.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest
from psycopg.types.json import Jsonb

from fbi.research import seal_b03 as sb

from .conftest import Seed
from .helpers import scalar

pytestmark = pytest.mark.integration
KO = datetime(2026, 12, 1, 20, 0, tzinfo=UTC)
UNTIL = datetime(2026, 12, 3, tzinfo=UTC)
FORECAST = ("INSERT INTO models.match_forecasts (version, known_at, fixture_id, family, market_key, selection, line, model_name, model_version_id, "
            "data_cutoff_ts, p_model, p, calibration, basis, input_hash, code_version, calibrator_id, p_market_used, market_as_of) "
            "VALUES (%s, %s, %s, 'TOTAL_GOALS', 'OU', %s, 2.5, 'dixon_coles', %s, %s, %s, %s, %s, %s, 'ia403', 'ia403', %s, %s, %s)")


def match(db: psycopg.Connection[Any], seed: Seed, n: int, goals: tuple[int, int]) -> int:
    teams = [scalar(db.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (%s, %s) RETURNING id", (9403000 + 2 * n + k, f"T{n}{k}")))
             for k in range(2)]
    fid = int(scalar(db.execute(
        "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, status_short, status_group) "
        "VALUES (%s, %s, %s, %s, %s, 'FT', 'finished') RETURNING id", (9403100 + n, seed.season_id, teams[0], teams[1], KO))))
    db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away) VALUES (%s, %s, %s)", (fid, *goals))
    return fid


def reading(db: psycopg.Connection[Any], seed: Seed, fid: int, version: str, *, hours: float, price_hours: float | None, over: float,
            calibrator: int | None) -> None:
    known = KO - timedelta(hours=hours)
    for sel, p in (("Over", over), ("Under", 1 - over)):
        cal = calibrator is not None
        db.execute(FORECAST, (version, known, fid, sel, seed.model_version_id, known - timedelta(hours=1), Decimal("0.5"), Decimal(str(round(p, 6))),
                              "CALIBRATED" if cal else "UNCALIBRATED", "champion" if cal else "needs_price", calibrator,
                              Decimal(str(round(p, 6))) if cal else None, None if price_hours is None else KO - timedelta(hours=price_hours)))


def test_the_reading_in_force_at_each_moment_and_one_observation_per_match(db: psycopg.Connection[Any], seed: Seed) -> None:
    calibrator = int(scalar(db.execute(
        "INSERT INTO intel.calibrators (market_key, model_name, method, version, params, known_at, fitted_at, n_train, train_hash, wf, gate) "
        "VALUES ('OU', 'dixon_coles', 'logit2', 'test', %s, %s, %s, 500, 'h', %s, '{}'::jsonb) RETURNING id",
        (Jsonb({"a": 0.0, "b": 1.0, "c": 0.0}), KO - timedelta(days=9), KO - timedelta(days=9), Jsonb({"logloss_cal": 0.66})))))
    m1, m2 = match(db, seed, 1, (2, 1)), match(db, seed, 2, (0, 0))
    reading(db, seed, m1, sb.SEAL, hours=30, price_hours=40, over=0.58, calibrator=calibrator)
    reading(db, seed, m1, sb.CURRENT, hours=30, price_hours=None, over=0.5, calibrator=None)
    reading(db, seed, m1, sb.CURRENT, hours=13, price_hours=14, over=0.59, calibrator=calibrator)
    reading(db, seed, m2, sb.SEAL, hours=40, price_hours=41, over=0.55, calibrator=calibrator)
    reading(db, seed, m2, sb.SEAL, hours=14, price_hours=15, over=0.47, calibrator=calibrator)

    rows = sb.read(db, until=UNTIL)
    assert {(r["fixture_id"], r["h"]) for r in rows} == {(m1, 12), (m1, 24), (m2, 12), (m2, 24)}, "M1 has no reading 48 h before; M2 neither"
    obs = sb.observations(rows, priority={39})
    by = {o.fixture_id: o for o in obs}
    assert set(by) == {m1, m2}
    assert (by[m1].hours_before, round(by[m1].age.total_seconds() / 3600), by[m1].outcome) == (12, 28, "Over")
    assert by[m1].p_current == {"Over": 0.59, "Under": 0.41}, "forecast-v1 was calibrated with a fresh price at that moment"
    assert (by[m2].hours_before, round(by[m2].age.total_seconds() / 3600), by[m2].outcome) == (24, 17, "Under")
    assert by[m2].p == {"Over": 0.55, "Under": 0.45} and by[m2].p_current is None
    assert by[m1].priority is True, "the seed's competition is the Premier League (39)"
    out = sb.report(rows, measured_at=UNTIL, priority={39})
    assert out["observations"] == 2 and out["verdicts"] == {"1X2": sb.PENDIENTE, "OU": sb.PENDIENTE, "BTTS": sb.PENDIENTE}
