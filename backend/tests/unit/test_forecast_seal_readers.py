"""IA-404: the stable seal for a reader (``fbi.api.services.forecast.with_seal``, pure): in 1X2 and total goals at 2.5, a forecast-v1 set
that is not calibrated gives way, whole, to the seal's set when that one is calibrated; nothing else changes."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest

from fbi.api.services import forecast as service
from fbi.forecasting import seal


def market(name: str, calibrated: bool, *, line: str = "0", fixture: int = 1, tag: str = "v1") -> list[dict[str, Any]]:
    sels = {"1X2": ("Home", "Draw", "Away"), "OU": ("Over", "Under"), "BTTS": ("Yes", "No")}[name]
    return [{"fixture_id": fixture, "market_key": name, "line": Decimal(line), "selection": s, "tag": tag,
             "calibration": "CALIBRATED" if calibrated else "UNCALIBRATED"} for s in sels]


def tags(rows: list[dict[str, Any]]) -> dict[str, str]:
    return {r["market_key"]: r["tag"] for r in rows}


def test_the_names_the_markets_and_the_switch_born_off(monkeypatch: pytest.MonkeyPatch) -> None:
    assert service.SEAL_VERSION == seal.SHADOW_VERSION and {"1X2", "OU"} == service.SEALED
    monkeypatch.delenv(service.SEAL_SWITCH, raising=False)
    assert service.seal_for_readers() is False
    monkeypatch.setenv(service.SEAL_SWITCH, "1")
    assert service.seal_for_readers() is True


def test_an_uncalibrated_set_of_a_sealed_market_gives_way_whole_to_the_calibrated_seal() -> None:
    current = market("1X2", False) + market("OU", False, line="2.5") + market("BTTS", False)
    sealed = market("1X2", True, tag="seal") + market("OU", True, line="2.5", tag="seal") + market("BTTS", True, tag="seal")
    out = service.with_seal(current, sealed)
    assert tags(out) == {"1X2": "seal", "OU": "seal", "BTTS": "v1"}, "both teams to score did not pass AD-B03 v2"
    assert len(out) == 3 + 2 + 2 and all(r["calibration"] == "CALIBRATED" for r in out if r["market_key"] != "BTTS")


def test_a_calibrated_forecast_v1_set_stays_and_an_uncalibrated_seal_changes_nothing() -> None:
    assert tags(service.with_seal(market("1X2", True), market("1X2", True, tag="seal"))) == {"1X2": "v1"}
    assert tags(service.with_seal(market("OU", False, line="2.5"), market("OU", False, line="2.5", tag="seal"))) == {"OU": "v1"}
    assert tags(service.with_seal(market("OU", False, line="2.5"), [])) == {"OU": "v1"}


def test_a_market_only_the_seal_has_comes_in_only_calibrated_and_only_if_sealed() -> None:
    assert tags(service.with_seal([], market("1X2", True, tag="seal"))) == {"1X2": "seal"}
    assert service.with_seal([], market("1X2", False, tag="seal")) == []
    assert service.with_seal([], market("BTTS", True, tag="seal")) == []


def test_a_list_keys_the_sets_by_match() -> None:
    current = market("1X2", False, fixture=1) + market("1X2", True, fixture=2)
    sealed = market("1X2", True, fixture=1, tag="seal") + market("1X2", True, fixture=2, tag="seal")
    out = service.with_seal(current, sealed, key=("fixture_id", "market_key"))
    assert {(r["fixture_id"], r["tag"]) for r in out} == {(1, "seal"), (2, "v1")}
