"""IA-479 on the real schema and over HTTP: with ``FBI_FAMILY_READERS`` on, a reader gets the section ``families`` with only the signed lines,
calibrated, and without the model's name, a fair price or an interval; off, the section is null as it always was."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest

from fbi.api.services import forecast as service
from fbi.countcal import calibrator as cc
from fbi.countcal import store as count_store
from fbi.countcal.walkforward import VALIDATED
from fbi.research import protocol
from tests.integration.conftest import Seed
from tests.integration.test_forecast_api import client, url
from tests.integration.test_match_forecast import AT, World, world  # noqa: F401  (the fixture and the data)

pytestmark = pytest.mark.integration
ROW = ("INSERT INTO models.match_forecasts (version, known_at, fixture_id, family, market_key, selection, line, model_name, model_version_id, "
       "data_cutoff_ts, p_model, p, calibration, basis, input_hash, code_version) "
       "VALUES ('family-v1', %s, %s, %s, %s, %s, %s, 'family_counts', %s, %s, %s, %s, 'UNCALIBRATED', 'no_champion', 'ia479', 'ia479')")


def state(db: psycopg.Connection[Any], seed: Seed, fid: int, family: str, key: str, line: str, **p: str) -> None:
    known = AT - timedelta(hours=2)
    db.execute("INSERT INTO market.markets (key, name, n_outcomes, has_line, is_exclusive) VALUES (%s, %s, 2, true, true) "
               "ON CONFLICT (key) DO NOTHING", (key, key))
    for selection, value in p.items():
        db.execute(ROW, (known, fid, family, key, selection.capitalize(), Decimal(line), seed.model_version_id, known - timedelta(hours=1),
                         Decimal(value), Decimal(value)))


def test_a_reader_gets_only_the_signed_lines_calibrated_and_nothing_of_the_model(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    fid = world.fixture()
    state(db, seed, fid, "CORNERS", "CORNERS_OU", "12.5", over="0.2", under="0.8")       # verified (AD-B14, no adjustment)
    state(db, seed, fid, "CORNERS", "CORNERS_OU", "10.5", over="0.45", under="0.55")     # did not pass: never a reader's
    state(db, seed, fid, "CORNERS", "CORNERS_OU_HOME", "4.5", over="0.6", under="0.4")   # count-cal, once signed
    state(db, seed, fid, "GOALS_HALF", "OU_1H", "1.5", over="0.3", under="0.7")          # judged later (AD-B12)

    monkeypatch.delenv(service.FAMILY_SWITCH, raising=False)
    assert client(db, "USER", monkeypatch, users=True).get(url(fid)).json()["data"]["families"] is None, "off: as it always was"

    monkeypatch.setenv(service.FAMILY_SWITCH, "1")
    got = client(db, "USER", monkeypatch, users=True).get(url(fid)).json()["data"]["families"]["data"]
    assert [(m["market"], [Decimal(str(ln["line"])) for ln in m["lines"]]) for m in got] == [("CORNERS_OU", [Decimal("12.5")])]
    market = got[0]
    line = market["lines"][0]
    assert (market["model"], market["side"], market["calibration"], line["basis"], line["calibration"]) == (
        None, None, "CALIBRATED", "verified", "CALIBRATED")
    assert all(o["fair_odds"] is None and o["low"] is None and o["high"] is None and o.get("model_probability") is None
               for o in line["outcomes"])

    cal = count_store.save(db, family="corners_side", params=cc.Params(a=0.8, b=-0.1, n_matches=900, n_events=3000), known_at=AT - timedelta(days=2),
                           fitted_at=AT - timedelta(days=2), verdict=VALIDATED, protocol=protocol.stamp("AD-B07"), report={}, code_version="ia479",
                           train_from=(AT - timedelta(days=400)).date(), train_to=(AT - timedelta(days=3)).date())
    count_store.sign(db, calibrator_id=cal, role=count_store.CHAMPION, signed_by="Simon", signature="firmo los calibradores de conteos",
                     at=AT - timedelta(days=1))
    got = client(db, "USER", monkeypatch, users=True).get(url(fid)).json()["data"]["families"]["data"]
    by = {m["market"]: m for m in got}
    assert set(by) == {"CORNERS_OU", "CORNERS_OU_HOME"}
    home = by["CORNERS_OU_HOME"]
    assert (home["side"], home["lines"][0]["basis"]) == ("home", "champion")
    over = next(o for o in home["lines"][0]["outcomes"] if o["selection"] == "Over")
    assert abs(float(over["probability"]) - 0.5559) < 1e-3, "the champion maps the model's 0.60"

    preview = client(db, "SUPER_ADMIN", monkeypatch, users=True).get(url(fid, preview=True)).json()["data"]["families"]["data"]
    assert len(preview) == 3 and all(m["model"] == "family_counts" and m["calibration"] == "UNCALIBRATED" for m in preview), \
        "the preview keeps every line as the family stated it"
    assert all(o["fair_odds"] is not None for m in preview for ln in m["lines"] for o in ln["outcomes"])
