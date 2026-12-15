"""IA-231: the result forecast of many matches at once, for the list of matches - what is kept and what is left out, without a database."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import pytest

from fbi.api.contracts.matches import ListForecast, MatchSummary
from fbi.api.services import forecast as fc
from fbi.api.services import match_list

AT = datetime(2034, 3, 1, 12, tzinfo=UTC)


def row(fid: int, selection: str, p: str, calibration: str = "CALIBRATED") -> dict[str, Any]:
    return {"fixture_id": fid, "selection": selection, "p": Decimal(p), "calibration": calibration, "known_at": AT}


@pytest.fixture()
def rows(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    stored: list[dict[str, Any]] = []
    asked: list[dict[str, Any]] = []

    def fake(conn: object, sql: str, params: dict[str, Any]) -> list[dict[str, Any]]:
        asked.append(params)
        assert sql is fc.LIKELY_SQL, "one query for the list and for Home: the same set of the same store"
        return [r for r in stored if r["fixture_id"] in params["ids"]]

    monkeypatch.setattr(fc, "fetch_all", fake)
    monkeypatch.setenv(fc.USERS_SWITCH, "1")
    return stored


def test_the_three_outcomes_come_untouched_with_the_label_of_the_set(rows: list[dict[str, Any]]) -> None:
    rows += [row(7, "Home", "0.512300", "CALIBRATED"), row(7, "Draw", "0.262100", "CALIBRATED"), row(7, "Away", "0.225600", "CALIBRATED")]
    got = fc.result_forecasts(object(), [7, 8], at=AT)  # type: ignore[arg-type]
    assert got == {7: fc.ResultForecast(Decimal("0.512300"), Decimal("0.262100"), Decimal("0.225600"), "CALIBRATED", AT)}


def test_a_set_that_lacks_an_outcome_is_left_out(rows: list[dict[str, Any]]) -> None:
    rows += [row(7, "Home", "0.6"), row(7, "Draw", "0.4"), row(8, "Home", "0.5"), row(8, "Draw", "0.3"), row(8, "Away", "0.2")]
    assert list(fc.result_forecasts(object(), [7, 8], at=AT)) == [8]  # type: ignore[arg-type]


def test_nothing_is_read_for_no_match_nor_while_readers_do_not_see_the_forecast(rows: list[dict[str, Any]],
                                                                             monkeypatch: pytest.MonkeyPatch) -> None:
    rows += [row(7, "Home", "0.5"), row(7, "Draw", "0.3"), row(7, "Away", "0.2")]
    assert fc.result_forecasts(object(), [], at=AT) == {}  # type: ignore[arg-type]
    monkeypatch.setenv(fc.USERS_SWITCH, "0")
    assert fc.result_forecasts(object(), [7], at=AT) == {}  # type: ignore[arg-type]


def test_the_likely_result_of_home_still_reads_the_same_rows(rows: list[dict[str, Any]]) -> None:
    """``LIKELY_SQL`` gained ``known_at``; Home's reader ignores it."""
    rows += [row(7, "Home", "0.5"), row(7, "Draw", "0.3"), row(7, "Away", "0.2")]
    assert fc.likely_results(object(), [7], at=AT) == {7: ("Home", Decimal("0.5"), "CALIBRATED")}  # type: ignore[arg-type]


def test_a_reader_never_gets_a_set_the_calibrator_did_not_touch_ia394(rows: list[dict[str, Any]]) -> None:
    """IA-394 (the owner, 15-dec-2026: «NO PUBLICAR PROBABILIDADES SIN CALIBRAR»): the list and Home leave out an uncalibrated set, whole -
    a set with one uncalibrated outcome too - and never fall back to an older one."""
    rows += [row(7, "Home", "0.5", "UNCALIBRATED"), row(7, "Draw", "0.3", "UNCALIBRATED"), row(7, "Away", "0.2", "UNCALIBRATED"),
             row(8, "Home", "0.4"), row(8, "Draw", "0.3"), row(8, "Away", "0.3"),
             row(9, "Home", "0.5"), row(9, "Draw", "0.3", "UNCALIBRATED"), row(9, "Away", "0.2")]
    assert list(fc.result_forecasts(object(), [7, 8, 9], at=AT)) == [8]  # type: ignore[arg-type]
    assert fc.likely_results(object(), [7, 8, 9], at=AT) == {8: ("Home", Decimal("0.4"), "CALIBRATED")}  # type: ignore[arg-type]


def test_the_contract_keeps_both_fields_optional() -> None:
    fields = MatchSummary.model_fields
    assert fields["forecast"].default is None and fields["has_pick"].default is False, "an answer without them reads as before"
    made = match_list.list_forecast(fc.ResultForecast(Decimal("0.5"), Decimal("0.3"), Decimal("0.2"), "UNCALIBRATED", AT))
    assert made == ListForecast(home=Decimal("0.5"), draw=Decimal("0.3"), away=Decimal("0.2"), calibration="UNCALIBRATED", known_at=AT)
    assert match_list.PICKS_WINDOW_HOURS == 168, "the window the Picks tab of a match asks for (web: productPicks({hours: 168}))"
