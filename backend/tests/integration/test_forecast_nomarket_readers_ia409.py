"""IA-409 on the real schema and over HTTP: with ``FBI_FORECAST_NOMARKET_READERS`` on, a reader gets total goals at 2.5 calibrated by the
signed CHAMPION of outcome-cal-v1 when the match has no price at all; never both teams to score without its own signature, never an
uncalibrated number.

The match has champion calibrators (``logit2``) for the three markets and no market price: both forecast-v1 and its seal are uncalibrated
(``needs_price``). The writer is the real one (``match_forecast.write_match_forecasts``)."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest

from fbi.api.services import forecast as service
from fbi.outcomecal import store
from fbi.research import outcome_cal as oc
from tests.integration.test_forecast_api import client, markets_of, url
from tests.integration.test_match_forecast import AT, World, world  # noqa: F401  (the fixture and the data)

pytestmark = pytest.mark.integration


def test_the_switch_off_hides_a_figure_with_no_price_and_on_gives_its_signed_calibration(
        db: psycopg.Connection[Any], world: World, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    monkeypatch.setenv("FBI_FORECAST_SEAL", "shadow")
    fid = world.fixture()
    for model in ("poisson", "dixon_coles"):
        world.predict_all(fid, model)
    for market in ("1X2", "OU", "BTTS"):
        world.champion(market, "dixon_coles", "logit2", {"a": 0.0, "b": 0.5, "c": 0.5})
    world.write(fid)
    assert {r["basis"] for r in world.stored(fid)} == {"needs_price"}, "no price at all: every set waits for one"

    known = AT - timedelta(days=1)
    fit = store.Fitted(store.target("OU", 2.5), known, oc.Fit({"Over": (0.02, 0.46)}, 900, 20), known.date() - timedelta(days=28),
                       known.date() - timedelta(days=1), "h" * 64)
    assert store.save(db, [fit], fitted_at=known, code_version="ia409") == 1
    store.sign(db, market="OU", line=2.5, role=store.CHAMPION, signed_by="Simon", signature="firmo AD-B11 para más/menos 2,5", at=AT)

    monkeypatch.delenv(service.NOMARKET_SWITCH, raising=False)
    off = client(db, "USER", monkeypatch, users=True).get(url(fid)).json()["data"]["forecast"]
    assert (off["status"], off["code"]) == ("not_available", "not_calibrated"), "off: as before"

    monkeypatch.setenv(service.NOMARKET_SWITCH, "1")
    on = client(db, "USER", monkeypatch, users=True).get(url(fid)).json()
    markets = markets_of(on)
    assert list(markets) == ["OU"], "both teams to score has no signed champion: hidden; 1X2 is not a market of AD-B11"
    ou = markets["OU"]
    assert (ou["calibration"], ou["basis"]) == ("CALIBRATED", "champion")
    assert {o["low"] for o in ou["outcomes"]} == {None} and {o["high"] for o in ou["outcomes"]} == {None}
    got = {o["selection"]: Decimal(str(o["probability"])) for o in ou["outcomes"]}
    model = {r["selection"]: float(r["p_model"]) for r in world.stored(fid, "OU") if r["version"] == "forecast-v1"}
    total = sum(model.values())
    want = store.Stored(0, "OU", 2.5, {"Over": (0.02, 0.46)}, known).apply({k: v / total for k, v in model.items()})
    assert all(abs(float(got[s]) - want[s]) < 1e-5 for s in want)

    preview = client(db, "SUPER_ADMIN", monkeypatch, users=True).get(url(fid, preview=True)).json()
    assert {m["calibration"] for m in markets_of(preview).values()} >= {"UNCALIBRATED"}, "the preview still sees the model's own numbers"
