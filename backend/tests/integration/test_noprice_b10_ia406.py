"""IA-406 on the real schema: AD-B10 reads the reading of ``forecast-v1-seal`` in force at 12 to 96 hours before each finished match's
kick-off, keeps it when it had no price (``needs_price``) and a ``platt`` fit of its market and model was known at that moment, and
applies that fit (``fbi.research.noprice_b10``).

Two finished matches, OU 2.5 only (the other markets of the view have no rows, so they have no observation):

    M1  seal needs_price written 100 h before; a calibrated one 30 h before; forecast-v1 calibrated 2 h before the kick-off
        -> at 12 and 24 h the reading in force is calibrated; at 48, 72 and 96 h it is the needs_price one, and only the first platt fit
        (200 h before) was known: the observation is at 48 h with that fit, and with the close
    M2  seal needs_price written 30 h before -> in force at 12 and 24 h; platt fits known 40 h and 14 h before: at 24 h the older fit
        applies (the newer one was not known yet), and 12 h is closer: the observation is at 12 h with the newer fit

One transaction, rolled back.
"""

from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest
from psycopg.types.json import Jsonb

from fbi.research import noprice_b10 as nb
from fbi.research import seal_b03 as sb

from .conftest import Seed
from .helpers import scalar

pytestmark = pytest.mark.integration
KO = datetime(2026, 12, 1, 20, 0, tzinfo=UTC)
UNTIL = datetime(2026, 12, 3, tzinfo=UTC)
FORECAST = ("INSERT INTO models.match_forecasts (version, known_at, fixture_id, family, market_key, selection, line, model_name, model_version_id, "
            "data_cutoff_ts, p_model, p, calibration, basis, input_hash, code_version, calibrator_id, p_market_used, market_as_of) "
            "VALUES (%s, %s, %s, 'TOTAL_GOALS', 'OU', %s, 2.5, 'dixon_coles', %s, %s, %s, %s, %s, %s, 'ia406', 'ia406', %s, %s, %s)")
CALIBRATOR = ("INSERT INTO intel.calibrators (market_key, model_name, method, version, params, known_at, fitted_at, n_train, train_hash, wf, gate) "
              "VALUES ('OU', 'dixon_coles', %s, 'cal-logit2-v1', %s, %s, %s, 500, 'h', '{}'::jsonb, '{}'::jsonb) RETURNING id")


def match(db: psycopg.Connection[Any], seed: Seed, n: int, goals: tuple[int, int]) -> int:
    teams = [scalar(db.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (%s, %s) RETURNING id", (9406000 + 2 * n + k, f"T{n}{k}")))
             for k in range(2)]
    fid = int(scalar(db.execute(
        "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, status_short, status_group) "
        "VALUES (%s, %s, %s, %s, %s, 'FT', 'finished') RETURNING id", (9406100 + n, seed.season_id, teams[0], teams[1], KO))))
    db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away) VALUES (%s, %s, %s)", (fid, *goals))
    return fid


def calibrator(db: psycopg.Connection[Any], method: str, params: dict[str, float], hours: float) -> int:
    known = KO - timedelta(hours=hours)
    return int(scalar(db.execute(CALIBRATOR, (method, Jsonb(params), known, known))))


def reading(db: psycopg.Connection[Any], seed: Seed, fid: int, version: str, *, hours: float, over: float, champion: int | None) -> None:
    known = KO - timedelta(hours=hours)
    for sel, p in (("Over", over), ("Under", 1 - over)):
        cal = champion is not None
        db.execute(FORECAST, (version, known, fid, sel, seed.model_version_id, known - timedelta(hours=1), Decimal(str(round(p, 6))),
                              Decimal(str(round(p, 6))), "CALIBRATED" if cal else "UNCALIBRATED", "champion" if cal else "needs_price",
                              champion, Decimal(str(round(p, 6))) if cal else None, known if cal else None))


def test_the_needs_price_reading_in_force_with_the_platt_fit_known_at_that_moment(db: psycopg.Connection[Any], seed: Seed) -> None:
    champion = calibrator(db, "logit2", {"a": 0.0, "b": 1.0, "c": 0.0}, 200)
    first = calibrator(db, "platt", {"a": 0.0, "b": 0.6}, 200)
    old = calibrator(db, "platt", {"a": 0.1, "b": 0.5}, 40)
    new = calibrator(db, "platt", {"a": -0.1, "b": 0.7}, 14)
    m1, m2 = match(db, seed, 1, (2, 1)), match(db, seed, 2, (0, 0))
    reading(db, seed, m1, sb.SEAL, hours=100, over=0.66, champion=None)
    reading(db, seed, m1, sb.SEAL, hours=30, over=0.6, champion=champion)
    reading(db, seed, m1, sb.CURRENT, hours=2, over=0.57, champion=champion)
    reading(db, seed, m2, sb.SEAL, hours=30, over=0.7, champion=None)

    rows = nb.read(db, until=UNTIL)
    assert {(r["fixture_id"], r["h"]) for r in rows} == {(m1, 12), (m1, 24), (m1, 48), (m1, 72), (m1, 96), (m2, 12), (m2, 24)}
    assert {r["platt_id"] for r in rows if r["fixture_id"] == m2 and r["h"] == 24} == {old}
    assert {r["platt_id"] for r in rows if r["fixture_id"] == m2 and r["h"] == 12} == {new}
    obs = {o.fixture_id: o for o in nb.observations(rows, priority={39})}
    assert set(obs) == {m1, m2}
    assert {r["platt_id"] for r in rows if r["fixture_id"] == m1 and r["h"] in (48, 72, 96)} == {first}
    assert (obs[m1].hours_before, obs[m1].outcome, obs[m1].platt_id) == (48, "Over", first)
    assert obs[m1].p_close == {"Over": 0.57, "Under": 0.43}, "forecast-v1 was calibrated at the kick-off"
    assert (obs[m2].hours_before, obs[m2].outcome, obs[m2].platt_id, obs[m2].p_close) == (12, "Under", new, None)
    expected = nb.calibrate(-0.1, 0.7, {"Over": 0.7, "Under": 0.3})
    assert expected is not None and all(math.isclose(obs[m2].p_platt[s], expected[s]) for s in expected)
    assert obs[m1].priority is True, "the seed's competition is the Premier League (39)"
    out = nb.report(rows, measured_at=UNTIL, priority={39})
    assert out["observations"] == 2 and out["verdicts"] == {"1X2": sb.PENDIENTE, "OU": sb.PENDIENTE, "BTTS": sb.PENDIENTE}


def test_the_coverage_of_the_next_hours(db: psycopg.Connection[Any], seed: Seed) -> None:
    calibrator(db, "platt", {"a": 0.0, "b": 0.8}, 30)
    teams = [scalar(db.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (%s, %s) RETURNING id", (9406900 + k, f"U{k}")))
             for k in range(2)]
    fid = int(scalar(db.execute(
        "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, status_short, status_group) "
        "VALUES (9406999, %s, %s, %s, %s, 'NS', 'scheduled') RETURNING id", (seed.season_id, teams[0], teams[1], KO))))
    reading(db, seed, fid, sb.SEAL, hours=50, over=0.6, champion=None)
    at = KO - timedelta(hours=48)
    cov = nb.coverage(nb.read_coverage(db, at=at))
    assert cov["OU"] == {"partidos": 1, "calibrados_hoy": 0, "sin_precio": 1, "sin_precio_con_platt": 0}, "the platt fit is not known yet"
    cov = nb.coverage(nb.read_coverage(db, at=KO - timedelta(hours=20)))
    assert cov["OU"] == {"partidos": 1, "calibrados_hoy": 0, "sin_precio": 1, "sin_precio_con_platt": 1}
    assert nb.coverage(nb.read_coverage(db, at=KO - timedelta(hours=100)))["OU"]["partidos"] == 0, "the match is beyond 96 hours"
