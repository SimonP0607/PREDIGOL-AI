"""IA-479: the lines of the families a reader may see - only the ones the owner signed, each with its calibrated number.

The owner's order of 16-dec-2026: «TODO DEBE ESTAR CALIBRADO». A reader is never given the model's own number of a line nobody calibrated,
nor the model's name, a fair price or an interval.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, cast

import numpy as np
import pytest

from fbi.api.contracts.forecast import Basis
from fbi.api.services import forecast as fs
from fbi.countcal import calibrator as cc
from fbi.countcal import store as count_store
from fbi.countcal.walkforward import VALIDATED
from fbi.outcomecal import store as outcome_store

AT = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)


class Halved:
    """A stand-in for a signed champion of outcome-cal-v1: it moves every outcome halfway to an even split."""

    def __init__(self, *selections: str) -> None:
        self._selections = selections

    def selections(self) -> tuple[str, ...]:
        return self._selections

    def apply(self, p_model: Mapping[str, float]) -> dict[str, float]:
        even = 1.0 / len(p_model)
        return {k: (v + even) / 2 for k, v in p_model.items()}


def rows(key: str, line: str, **p: str) -> list[dict[str, Any]]:
    names = {"over": "Over", "under": "Under", "home": "Home", "draw": "Draw", "away": "Away"}
    return [{"market_key": key, "line": Decimal(line), "family": "X", "selection": names[k], "model_name": "family_model", "p": Decimal(v),
             "p_lo": Decimal("0.1"), "p_hi": Decimal("0.9"), "p_model": Decimal(v), "calibration": "UNCALIBRATED", "basis": "no_champion",
             "known_at": AT, "data_cutoff_ts": AT} for k, v in p.items()]


def signed(found: list[dict[str, Any]], *, counts: Mapping[str, tuple[float, float]] | None = None,
           outcomes: Mapping[tuple[str, Decimal], Any] | None = None) -> dict[tuple[str, str, str], dict[str, Any]]:
    out = fs.signed_family_sets(found, counts=counts or {},
                                outcomes=cast(Mapping[tuple[str, Decimal], outcome_store.Stored], outcomes or {}))
    return {(str(r["market_key"]), str(r["line"]), str(r["selection"])): r for r in out}


def test_a_line_nobody_calibrated_never_reaches_a_reader() -> None:
    found = [*rows("CORNERS_OU", "10.5", over="0.45", under="0.55"), *rows("OU_1H", "1.5", over="0.3", under="0.7"),
             *rows("CORNERS_OU_HOME", "4.5", over="0.6", under="0.4"), *rows("YELLOW_OU", "3.5", over="0.5", under="0.5")]
    assert signed(found) == {}, "no signed champion and not a verified line: nothing"


def test_a_verified_line_is_the_models_own_number_said_calibrated_with_no_interval() -> None:
    got = signed([*rows("CORNERS_OU", "12.5", over="0.2", under="0.8"), *rows("CORNERS_1X2", "0", home="0.5", draw="0.1", away="0.4")])
    assert len(got) == 5
    over = got[("CORNERS_OU", "12.5", "Over")]
    assert (over["p"], over["calibration"], over["basis"], over["p_lo"], over["p_hi"]) == (Decimal("0.2"), "CALIBRATED", "verified", None, None)
    assert got[("CORNERS_1X2", "0", "Away")]["basis"] == "verified"
    assert "verified" in Basis.__args__  # type: ignore[attr-defined]


def test_a_line_of_a_signed_count_calibrator_is_mapped_and_its_two_outcomes_add_up() -> None:
    found = [*rows("CORNERS_OU_HOME", "4.5", over="0.6", under="0.4"), *rows("CORNERS_OU_HOME", "7.5", over="0.1", under="0.9"),
             *rows("CARDS_OU", "4.5", over="0.5", under="0.5")]
    got = signed(found, counts={"corners_side": (0.8, -0.1)})
    assert set(got) == {("CORNERS_OU_HOME", "4.5", "Over"), ("CORNERS_OU_HOME", "4.5", "Under")}, "7.5 is not a signed line; cards have no champion"
    over, under = got[("CORNERS_OU_HOME", "4.5", "Over")], got[("CORNERS_OU_HOME", "4.5", "Under")]
    assert over["basis"] == under["basis"] == "champion" and over["calibration"] == "CALIBRATED"
    assert float(over["p"]) == pytest.approx(0.5559, abs=1e-3) and over["p"] + under["p"] == Decimal(1)


def test_the_champion_of_that_very_line_comes_before_everything_else() -> None:
    found = [*rows("CORNERS_OU", "9.5", over="0.7", under="0.3"), *rows("YELLOW_OU_AWAY", "2.5", over="0.2", under="0.8"),
             *rows("YELLOW_OU_AWAY", "1.5", over="0.6", under="0.4")]
    got = signed(found, outcomes={("CORNERS_OU", Decimal("9.5")): Halved("Over", "Under")})
    assert got[("CORNERS_OU", "9.5", "Over")]["p"] == Decimal("0.6") and got[("CORNERS_OU", "9.5", "Over")]["basis"] == "champion"
    assert ("YELLOW_OU_AWAY", "2.5", "Over") not in got, "its calibrator is not signed yet: the line waits"
    assert got[("YELLOW_OU_AWAY", "1.5", "Over")]["basis"] == "verified"


def test_a_set_whose_outcomes_are_not_the_calibrators_is_left_out() -> None:
    found = rows("CORNERS_OU", "9.5", over="0.7")
    assert signed(found, outcomes={("CORNERS_OU", Decimal("9.5")): Halved("Over", "Under")}) == {}


def test_the_switch_is_born_off_and_whose_count_a_market_reads(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(fs.FAMILY_SWITCH, raising=False)
    assert fs.families_for_readers() is False
    assert (fs.side_of("CORNERS_OU_HOME"), fs.side_of("YELLOW_OU_AWAY"), fs.side_of("CORNERS_OU"), fs.side_of("HSH")) == ("home", "away", None, None)


def test_the_lines_of_the_count_calibrators_are_on_their_preregistered_ladder() -> None:
    for family, lines in fs.FAMILY_COUNT_LINES.items():
        assert {float(x) for x in lines} <= set(cc.LADDERS[family]), family
    assert {k: f for k, (f, _) in cc.FAMILY_OF_KEY.items() if f in fs.FAMILY_COUNT_LINES} == fs.FAMILY_OF_COUNT_KEY
    assert set(fs.FAMILY_COUNT_LINES) == {f for f, _ in cc.FAMILY_OF_KEY.values()} - {"corners_total"}
    for p in (0.02, 0.3, 0.6, 0.97):
        want = float(cc.transform(np.asarray([p], dtype=np.float64), cc.Params(a=0.8, b=-0.1))[0])
        assert fs.count_calibrated(p, 0.8, -0.1) == pytest.approx(want, abs=1e-9)
    assert (count_store.CHAMPION, VALIDATED) == ("CHAMPION", "VALIDADO"), "the two words COUNT_CHAMPIONS_SQL's reader compares"
    assert not {k for k, _ in fs.FAMILY_VERIFIED} & {t.market for t in outcome_store.TARGETS if (t.market, Decimal(str(t.line))) in fs.FAMILY_VERIFIED}
