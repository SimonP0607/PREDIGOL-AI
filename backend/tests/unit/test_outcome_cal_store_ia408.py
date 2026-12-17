"""IA-408: the calibrators fitted on every outcome that AD-B11 passed, in production and in shadow (``fbi.outcomecal.store``, pure parts)."""

from __future__ import annotations

import math
import random
import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from fbi.outcomecal import store
from fbi.research import outcome_cal as oc

SCHEDULER = Path(__file__).resolve().parents[2] / "apps" / "worker" / "scheduler.py"


def test_the_targets_are_the_markets_and_lines_ad_b11_and_ad_b14_passed_with_the_calibrator() -> None:
    assert [(t.branch, t.source, t.market, t.line, t.hours) for t in store.TARGETS] == [
        ("A", "forecast-v1", "OU", 2.5, 48), ("A", "forecast-v1", "BTTS", 0.0, 48),
        ("B", "family-v1", "HSH", 0.0, 12), ("B", "family-v1", "HSH_AWAY", 0.0, 12),
        ("D", "family-v1", "CORNERS_OU", 9.5, 12), ("D", "family-v1", "YELLOW_OU_AWAY", 2.5, 12)]
    assert [t.method for t in store.TARGETS] == ["platt", "platt", "platt-ovr", "platt-ovr", "platt", "platt"]
    with pytest.raises(KeyError):
        store.target("1X2", 0.0)
    assert store.VERSION == oc.VERSION == "outcome-cal-v1" and store.MEASURED_AT.startswith("2026-12-16T03:15")


def test_the_switch_is_on_in_shadow_unless_it_says_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(store.SWITCH, raising=False)
    assert store.mode() == "shadow"
    monkeypatch.setenv(store.SWITCH, " OFF ")
    assert store.mode() == "off"
    monkeypatch.setenv(store.SWITCH, "whatever")
    assert store.mode() == "shadow"


def test_a_fit_knows_the_start_of_its_bogota_day() -> None:
    assert store.known_at_of(datetime(2026, 12, 16, 5, 15, tzinfo=UTC)) == datetime(2026, 12, 16, 5, 0, tzinfo=UTC)
    assert store.known_at_of(datetime(2026, 12, 16, 3, 0, tzinfo=UTC)) == datetime(2026, 12, 15, 5, 0, tzinfo=UTC)


def obs(n_days: int, per_day: int, *, start: date, truth: float = 0.5, raw: float = 0.62, seed: int = 2) -> list[oc.Obs]:
    rng = random.Random(seed)
    out = []
    for d in range(n_days):
        day = start + timedelta(days=d)
        kickoff = datetime(day.year, day.month, day.day, 20, tzinfo=UTC)
        for k in range(per_day):
            out.append(oc.Obs(d * 1000 + k, "OU", 2.5, kickoff, day, day, 48, "poisson", False,
                              "Over" if rng.random() < truth else "Under", {"Over": raw, "Under": 1 - raw}))
    return out


def test_a_fit_carries_its_window_its_sample_and_its_parameters() -> None:
    t = store.target("OU", 2.5)
    f = store.fit_one(t, obs(10, 60, start=date(2026, 11, 20)), known_at=datetime(2026, 12, 1, 5, tzinfo=UTC))
    assert f.fit is not None and (f.fit.n, f.fit.days, f.train_from, f.train_to) == (600, 10, date(2026, 11, 20), date(2026, 11, 29))
    assert set(f.params()) == {"Over"} and set(f.params()["Over"]) == {"a", "b"} and len(f.train_hash) == 64
    below = store.fit_one(t, obs(2, 60, start=date(2026, 11, 20)), known_at=datetime(2026, 12, 1, 5, tzinfo=UTC))
    assert below.fit is None and below.params() == {}


def test_a_stored_fit_calibrates_exactly_as_the_protocol_did() -> None:
    t = store.target("OU", 2.5)
    f = store.fit_one(t, obs(10, 60, start=date(2026, 11, 20)), known_at=datetime(2026, 12, 1, 5, tzinfo=UTC))
    assert f.fit is not None
    stored = store.Stored(1, "OU", 2.5, {s: (v["a"], v["b"]) for s, v in f.params().items()}, f.known_at)
    p = stored.apply({"Over": 0.62, "Under": 0.38})
    want = oc.apply(f.fit, t.spec, {"Over": 0.62, "Under": 0.38})
    assert all(math.isclose(p[s], want[s], abs_tol=1e-5) for s in want) and abs(p["Over"] - 0.5) < 0.05


def test_the_worker_fits_every_day_at_a_quarter_past_the_start_of_the_bogota_day() -> None:
    source = SCHEDULER.read_text(encoding="utf-8")
    assert re.search(r'^@_booked\("outcome_cal_fit"\)\ndef _outcome_cal_fit_now\(', source, re.M)
    assert "OUTCOME_CAL_HOUR, OUTCOME_CAL_MINUTE = 5, 15" in source
    assert 'id="outcome_cal_fit"' in source
