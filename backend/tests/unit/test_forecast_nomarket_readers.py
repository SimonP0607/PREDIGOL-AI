"""IA-409: total goals at 2.5 and both teams to score with no price at all, calibrated by the signed CHAMPION of outcome-cal-v1, for a reader
(``fbi.api.services.forecast.with_outcome_cal``, pure)."""

from __future__ import annotations

import math
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import pytest

from fbi.api.services import forecast as service
from fbi.outcomecal import store

KNOWN = datetime(2026, 12, 16, 5, 0, tzinfo=UTC)
OU_FIT = store.Stored(1, "OU", 2.5, {"Over": (0.02, 0.46)}, KNOWN)


def market(key: str = "OU", line: str = "2.5", *, basis: str = "needs_price", calibration: str = "UNCALIBRATED",
           p: dict[str, float] | None = None) -> list[dict[str, Any]]:
    sels = {"OU": ("Over", "Under"), "BTTS": ("Yes", "No"), "1X2": ("Home", "Draw", "Away")}[key]
    p = p or dict(zip(sels, [0.62, 0.38] if len(sels) == 2 else [0.5, 0.3, 0.2], strict=True))
    return [{"market_key": key, "line": Decimal(line), "family": "X", "selection": s, "model_name": "poisson", "calibration": calibration,
             "basis": basis, "known_at": KNOWN, "data_cutoff_ts": KNOWN, "p": Decimal(str(p[s])), "p_lo": Decimal("0.1"),
             "p_hi": Decimal("0.9"), "p_model": Decimal(str(p[s]))} for s in sels]


def test_the_markets_are_the_ones_ad_b11_passed_among_what_a_reader_sees() -> None:
    assert {(t.market, Decimal(str(t.line))) for t in store.TARGETS if t.branch == "A"} == set(service.NOMARKET)


def test_a_set_with_no_price_gives_way_to_its_calibrated_numbers_without_an_interval() -> None:
    out = service.with_outcome_cal(market(), {("OU", Decimal("2.5")): OU_FIT})
    assert {r["calibration"] for r in out} == {"CALIBRATED"} and {r["basis"] for r in out} == {"champion"}
    assert {r["p_lo"] for r in out} == {None} and {r["p_hi"] for r in out} == {None}
    p = {r["selection"]: float(r["p"]) for r in out}
    want = OU_FIT.apply({"Over": 0.62, "Under": 0.38})
    assert all(math.isclose(p[s], want[s], abs_tol=1e-6) for s in want) and math.isclose(sum(p.values()), 1.0, abs_tol=1e-6)
    assert p["Over"] < 0.62, "a slope below one pulls the model's figure towards the middle"
    assert [r["p_model"] for r in out] == [Decimal("0.62"), Decimal("0.38")], "the model's number stays for the preview"


@pytest.mark.parametrize("rows", [
    market(basis="no_champion"),
    market(basis="champion", calibration="CALIBRATED"),
    market("1X2", "0"),
    market("OU", "3.5"),
], ids=["no champion", "already calibrated", "1X2 not a market of AD-B11", "another line"])
def test_nothing_else_changes(rows: list[dict[str, Any]]) -> None:
    champions = {("OU", Decimal("2.5")): OU_FIT, ("OU", Decimal("3.5")): OU_FIT}
    assert service.with_outcome_cal(rows, champions) == rows


def test_without_a_signed_champion_the_set_stays_uncalibrated() -> None:
    rows = market("BTTS", "0")
    assert service.with_outcome_cal(rows, {("OU", Decimal("2.5")): OU_FIT}) == rows
    assert {r["calibration"] for r in service.with_outcome_cal(rows, {})} == {"UNCALIBRATED"}


def test_the_switch_is_off_unless_it_says_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(service.NOMARKET_SWITCH, raising=False)
    assert service.nomarket_for_readers() is False
    monkeypatch.setenv(service.NOMARKET_SWITCH, "1")
    assert service.nomarket_for_readers() is True
