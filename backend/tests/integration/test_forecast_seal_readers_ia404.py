"""IA-404 on the real schema and over HTTP: with ``FBI_FORECAST_SEAL_READERS`` on, a reader gets the stable seal's calibrated set in 1X2 and
total goals at 2.5 when forecast-v1's is not calibrated for want of a fresh price; never in both teams to score, never an uncalibrated number.

The match has champion calibrators (``logit2``) for the three markets and a market price captured 8 hours before the pass: too old for
forecast-v1 (6 hours), inside the seal's window (4 days). The writer is the real one (``match_forecast.write_match_forecasts``)."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import psycopg
import pytest

from fbi.api.services import forecast as service
from tests.integration.test_forecast_api import client, markets_of, url
from tests.integration.test_match_forecast import AT, World, world  # noqa: F401  (the fixture and the data)

pytestmark = pytest.mark.integration


def sealed_world(world: World, monkeypatch: pytest.MonkeyPatch) -> int:  # noqa: F811
    monkeypatch.setenv("FBI_FORECAST_SEAL", "shadow")  # the borrowed world turns the seal off: here it is written, as in production
    fid = world.fixture()
    for model in ("poisson", "dixon_coles"):
        world.predict_all(fid, model)
    for market in ("1X2", "OU", "BTTS"):
        world.champion(market, "dixon_coles", "logit2", {"a": 0.0, "b": 0.5, "c": 0.5})
    old = AT - timedelta(hours=8)
    world.consensus(fid, "1X2", "0", {"Home": 0.45, "Draw": 0.27, "Away": 0.28}, as_of=old)
    world.consensus(fid, "OU", "2.5", {"Over": 0.55, "Under": 0.45}, as_of=old)
    world.consensus(fid, "BTTS", "0", {"Yes": 0.52, "No": 0.48}, as_of=old)
    world.write(fid)
    return fid


def test_the_switch_off_keeps_the_6_hour_rule_and_on_gives_the_seal_in_1x2_and_ou(
        db: psycopg.Connection[Any], world: World, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    fid = sealed_world(world, monkeypatch)
    stored = {(r["version"], r["market_key"], r["calibration"]) for r in world.stored(fid)}
    assert ("forecast-v1", "1X2", "UNCALIBRATED") in stored and ("forecast-v1-seal", "1X2", "CALIBRATED") in stored

    monkeypatch.delenv(service.SEAL_SWITCH, raising=False)
    off = client(db, "USER", monkeypatch, users=True).get(url(fid)).json()["data"]["forecast"]
    assert (off["status"], off["code"]) == ("not_available", "not_calibrated"), "off: the 6-hour rule, as before"
    assert service.result_forecasts(db, [fid], at=AT + timedelta(minutes=1)) == {}

    monkeypatch.setenv(service.SEAL_SWITCH, "1")
    on = client(db, "USER", monkeypatch, users=True).get(url(fid)).json()
    markets = markets_of(on)
    assert list(markets) == ["1X2", "OU"], "both teams to score did not pass AD-B03 v2: hidden"
    assert {m["calibration"] for m in markets.values()} == {"CALIBRATED"} and {m["basis"] for m in markets.values()} == {"champion"}
    listed = service.result_forecasts(db, [fid], at=AT + timedelta(minutes=1))
    assert set(listed) == {fid} and listed[fid].calibration == "CALIBRATED"
    assert service.likely_results(db, [fid], at=AT + timedelta(minutes=1))[fid][2] == "CALIBRATED"
