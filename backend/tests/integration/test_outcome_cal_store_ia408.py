"""IA-408 on the real schema (revision 0194): the fits of the calibrators fitted on every outcome, the owner's signature and the champion
of a market and line (``fbi.outcomecal.store``). One transaction, rolled back."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest

from fbi.outcomecal import store
from fbi.research import outcome_cal as oc

from .conftest import Seed
from .helpers import scalar

pytestmark = pytest.mark.integration
DAY = datetime(2026, 12, 10, 5, 0, tzinfo=UTC)


def fitted(known_at: datetime, a: float = 0.05, b: float = 0.5) -> store.Fitted:
    return store.Fitted(store.target("OU", 2.5), known_at, oc.Fit({"Over": (a, b)}, 900, 20), DAY.date() - timedelta(days=28),
                        DAY.date() - timedelta(days=1), "h" * 64)


def test_a_day_is_written_once_and_the_rows_are_append_only(db: psycopg.Connection[Any]) -> None:
    assert store.save(db, [fitted(DAY)], fitted_at=DAY + timedelta(minutes=15), code_version="ia408") == 1
    assert store.save(db, [fitted(DAY, a=0.9)], fitted_at=DAY + timedelta(minutes=30), code_version="ia408") == 0, "one row per day"
    row = db.execute("SELECT method, params, verdict, protocol->>'protocol', n_train, days_train FROM intel.outcome_calibrators").fetchone()
    assert row is not None and row[0] == "platt" and row[1] == {"Over": {"a": 0.05, "b": 0.5}} and row[2] == "PASA"
    assert (row[3], row[4], row[5]) == ("AD-B11", 900, 20)
    below = store.Fitted(store.target("OU", 2.5), DAY + timedelta(days=1), None, None, None, "x")
    assert store.save(db, [below], fitted_at=DAY + timedelta(days=1), code_version="ia408") == 0, "below the minimum writes nothing"
    with pytest.raises(psycopg.Error), db.transaction():
        db.execute("UPDATE intel.outcome_calibrators SET verdict = 'NO PASA'")


def test_only_a_signed_champion_with_a_pass_calibrates_and_a_retirement_ends_it(db: psycopg.Connection[Any]) -> None:
    with pytest.raises(store.NotPassedError):
        store.sign(db, market="OU", line=2.5, role=store.CHAMPION, signed_by="Simon", signature="firmo AD-B11 para más/menos 2,5",
                   at=DAY)
    with pytest.raises(psycopg.Error), db.transaction():
        db.execute("INSERT INTO intel.outcome_calibrator_signatures (version, market_key, line, role, protocol, signed_by, signature, at) "
                   "VALUES ('outcome-cal-v1', 'OU', 2.5, 'CHAMPION', '{\"fingerprint\": \"x\"}', 'Simon', 'sin ningún ajuste aún', %s)",
                   (DAY,))
    store.save(db, [fitted(DAY), fitted(DAY + timedelta(days=1), a=0.07)], fitted_at=DAY + timedelta(days=1, minutes=15), code_version="t")
    assert store.champion(db, market="OU", line=2.5, at=DAY + timedelta(days=2)) is None, "no signature yet"
    store.sign(db, market="OU", line=2.5, role=store.CHAMPION, signed_by="Simon", signature="firmo AD-B11 para más/menos 2,5",
               at=DAY + timedelta(hours=12))
    first = store.champion(db, market="OU", line=2.5, at=DAY + timedelta(hours=13))
    assert first is not None and first.known_at == DAY and first.params == {"Over": (0.05, 0.5)}
    newest = store.champion(db, market="OU", line=2.5, at=DAY + timedelta(days=1, hours=1))
    assert newest is not None and newest.known_at == DAY + timedelta(days=1)
    store.sign(db, market="OU", line=2.5, role=store.RETIRED, signed_by="Simon", signature="retiro el calibrador de más/menos",
               at=DAY + timedelta(days=1, hours=2))
    assert store.champion(db, market="OU", line=2.5, at=DAY + timedelta(days=1, hours=3)) is None
    status = {s["target"]: s for s in store.status(db)}
    assert status["A:OU@2.5"]["role"] == store.RETIRED and status["A:BTTS@0"]["last_fit"] is None


def test_the_training_window_of_a_fit(db: psycopg.Connection[Any], seed: Seed) -> None:
    teams = [scalar(db.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (%s, %s) RETURNING id", (9408000 + k, f"T{k}")))
             for k in range(2)]
    insert = ("INSERT INTO models.match_forecasts (version, known_at, fixture_id, family, market_key, selection, line, model_name, "
              "model_version_id, data_cutoff_ts, p_model, p, calibration, basis, input_hash, code_version) VALUES "
              "('forecast-v1', %s, %s, 'TOTAL_GOALS', 'OU', %s, 2.5, 'poisson', %s, %s, %s, %s, 'UNCALIBRATED', 'needs_price', 'x', 'x')")
    kickoffs = {"inside": DAY - timedelta(days=2), "too_late": DAY - timedelta(hours=2), "too_old": DAY - timedelta(days=29)}
    ids = {}
    for n, (name, ko) in enumerate(kickoffs.items()):
        fid = int(scalar(db.execute(
            "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, status_short, "
            "status_group) VALUES (%s, %s, %s, %s, %s, 'FT', 'finished') RETURNING id", (9408100 + n, seed.season_id, *teams, ko))))
        db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away) VALUES (%s, 2, 1)", (fid,))
        for sel, p in (("Over", "0.6"), ("Under", "0.4")):
            known = ko - timedelta(hours=50)
            db.execute(insert, (known, fid, sel, seed.model_version_id, known - timedelta(hours=1), Decimal(p), Decimal(p)))
        ids[name] = fid
    got = store.training(db, store.target("OU", 2.5), known_at=DAY)
    assert [o.fixture_id for o in got] == [ids["inside"]], "kicked off at least 3 hours before the day began and within 28 days"
    assert got[0].outcome == "Over" and got[0].hours_before == 48
