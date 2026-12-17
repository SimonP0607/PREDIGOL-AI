"""IA-475: the daily fit, in shadow, of the two lines AD-B14 passed with the calibrator (``fbi.outcomecal.store``, branch D, pure parts):
the total corners at 9.5 and the away team's yellow cards at 2.5, settled by the match's count."""

from __future__ import annotations

import math
import random
import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any, cast

import pytest
from scripts import ia_outcome_cal_fit as fit_script

from fbi.outcomecal import store
from fbi.research import outcome_cal as oc
from fbi.research import protocol

ROOT = Path(__file__).resolve().parents[2]
KNOWN_AT = datetime(2026, 12, 18, 5, 0, tzinfo=UTC)


def test_branch_d_is_the_two_lines_ad_b14_passed_with_the_calibrator_and_carries_its_stamp() -> None:
    d = [t for t in store.TARGETS if t.counted]
    assert [(t.market, t.line) for t in d] == [("CORNERS_OU", 9.5), ("YELLOW_OU_AWAY", 2.5)]
    for t in d:
        assert t.spec is oc.BRANCH_D[t.market] and t.spec.binary and t.method == "platt"
        assert t.stamp == {**protocol.stamp(oc.PROTOCOL_COUNTS), "verdict": "PASA (calibrada)", "measured_at": "2026-12-16T05:04:06+00:00"}
        assert t.stamp["protocol"] == "AD-B14"
    for t in store.TARGETS:
        if not t.counted:
            assert t.stamp == {**protocol.stamp(oc.PROTOCOL), "verdict": "PASA", "measured_at": store.MEASURED_AT}, "AD-B11 unchanged"
    assert store.target("YELLOW_OU_AWAY", 2.5).counted and not store.target("HSH", 0.0).counted
    with pytest.raises(KeyError):
        store.target("CORNERS_OU", 12.5)  # «PASA (sin ajuste)»: no calibrator to fit
    with pytest.raises(KeyError):
        store.target("CORNERS_OU", 10.5)  # NO PASA


def test_the_counts_branch_d_needs_and_their_window() -> None:
    assert store.count_measures() == ("corners_ft", "yellow_ft")
    assert store.counts_since(KNOWN_AT) == KNOWN_AT - timedelta(days=28)
    early = datetime(2026, 11, 1, 5, tzinfo=UTC)
    assert store.counts_since(early) == oc.FROM_FAMILY, "never before the first pass of family-v1"


def test_a_target_of_branch_d_is_never_fitted_without_its_counts() -> None:
    with pytest.raises(ValueError, match="corners_ft"):
        store.training(cast(Any, None), store.target("CORNERS_OU", 9.5), known_at=KNOWN_AT)


def counted_obs(n_days: int, per_day: int, *, start: date, truth: float = 0.45, raw: float = 0.6, seed: int = 4) -> list[oc.Obs]:
    rng = random.Random(seed)
    out = []
    for d in range(n_days):
        day = start + timedelta(days=d)
        kickoff = datetime(day.year, day.month, day.day, 19, tzinfo=UTC)
        for k in range(per_day):
            out.append(oc.Obs(d * 1000 + k, "CORNERS_OU", 9.5, kickoff, day, day, 12, "family-corners_ft", False,
                              "Over" if rng.random() < truth else "Under", {"Over": raw, "Under": 1 - raw}))
    return out


def test_a_fit_of_branch_d_calibrates_exactly_as_the_protocol_does() -> None:
    t = store.target("CORNERS_OU", 9.5)
    f = store.fit_one(t, counted_obs(12, 60, start=date(2026, 11, 25)), known_at=KNOWN_AT)
    assert f.fit is not None and (f.fit.n, f.fit.days) == (720, 12) and set(f.params()) == {"Over"}
    stored = store.Stored(1, "CORNERS_OU", 9.5, {s: (v["a"], v["b"]) for s, v in f.params().items()}, f.known_at)
    p = stored.apply({"Over": 0.6, "Under": 0.4})
    want = oc.apply(f.fit, t.spec, {"Over": 0.6, "Under": 0.4})
    assert all(math.isclose(p[s], want[s], abs_tol=1e-5) for s in want) and abs(p["Over"] - 0.45) < 0.05
    assert store.fit_one(t, counted_obs(2, 60, start=date(2026, 11, 25)), known_at=KNOWN_AT).fit is None, "below the minimum"


def test_the_day_counts_are_read_through_the_families_door_for_the_training_window(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, datetime, datetime]] = []

    def read_counts(conn: Any, measure: str, *, since: datetime, until: datetime) -> dict[int, oc.Counts]:
        calls.append((measure, since, until))
        return {7: oc.Counts(6, 5)} if measure == "corners_ft" else {}

    monkeypatch.setattr(fit_script, "read_counts", read_counts)
    at = datetime(2026, 12, 18, 5, 15, tzinfo=UTC)
    got = fit_script.day_counts(cast(Any, None), at=at)
    assert got == {"corners_ft": {7: oc.Counts(6, 5)}, "yellow_ft": {}}
    assert calls == [("corners_ft", KNOWN_AT - timedelta(days=28), KNOWN_AT), ("yellow_ft", KNOWN_AT - timedelta(days=28), KNOWN_AT)], (
        "as known when the fit knows: the start of its Bogotá day")


def test_the_worker_and_the_script_hand_in_the_counts() -> None:
    worker = (ROOT / "apps" / "worker" / "scheduler.py").read_text(encoding="utf-8")
    assert re.search(r"from scripts\.ia_outcome_cal_fit import day_counts\n", worker)
    job = worker[worker.index("def _outcome_cal_fit_now"):worker.index("async def _outcome_cal_fit")]
    assert "counts = day_counts(conn, at=at)" in job and "store.fit_day(conn, at=at, counts=counts)" in job
    assert job.index("counts = day_counts(conn, at=at)") < job.index("except Exception") < job.index("counts = {}"), (
        "a failure reading the counts leaves branch D for the next day and still fits AD-B11's targets")
    script = (ROOT / "scripts" / "ia_outcome_cal_fit.py").read_text(encoding="utf-8")
    assert "store.fit_day(conn, at=at, counts=day_counts(conn, at=at))" in script


def test_the_store_still_imports_nothing_of_the_families() -> None:
    source = (ROOT / "src" / "fbi" / "outcomecal" / "store.py").read_text(encoding="utf-8")
    assert not re.search(r"^\s*(from|import) fbi\.families", source, re.M), "the API imports the store: no families here"


def test_migration_0195_lets_branch_d_in_and_nothing_else() -> None:
    source = (ROOT / "migrations" / "versions" / "0195_outcome_calibrators_branch_d.py").read_text(encoding="utf-8")
    assert 'revision = "0195"' in source and 'down_revision = "0194"' in source
    assert "_branches('A', 'B', 'D')" in source and "_branches('A', 'B')" in source
    assert "CREATE TABLE" not in source and "GRANT" not in source and "INSERT" not in source
