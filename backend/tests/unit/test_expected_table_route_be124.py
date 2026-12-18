"""BE-124 (PM-09-06): what the readers' route does with a competition's expected table - the same switch word as the module, 404 while it
is off, the rows only when the gate says ``visible``, and the formula, the label and the sentence that it is not a forecast."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from fbi.api import switches
from fbi.api.contracts.auth import Me
from fbi.api.contracts.expected_table import NOTE_ES, ExpectedTableOut
from fbi.api.problem import ApiError
from fbi.api.services import expected_table as svc
from fbi.competitions import expected_table as xt

AT = datetime(2026, 12, 18, 9, 0, tzinfo=UTC)
PLAYED = [xt.Played(1, 10, 20, 2, 0, 1.8, 0.6), xt.Played(2, 20, 30, 1, 1, 1.1, 1.2), xt.Played(3, 30, 10, 0, 3, 0.4, 2.2)]


def table(visibility: str) -> xt.ExpectedTable:
    return xt.ExpectedTable(competition_season_id=5, competition_id=39, league=39, name="Premier League", season=2026, at=AT,
                            xg_level="A" if visibility == "visible" else "C", visibility=visibility, matches=3, without_xg=1,
                            lines=xt.table(PLAYED, {10: "Alfa", 20: "Beta", 30: "Gamma"}))


def test_the_route_and_the_module_read_the_same_word() -> None:
    assert switches.EXPECTED_TABLE == xt.SWITCH == "FBI_EXPECTED_TABLE"


@pytest.mark.parametrize("value", ["", "0", "off", "maybe"])
def test_off_the_route_answers_404_before_reading_anything(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    monkeypatch.setenv("FBI_EXPECTED_TABLE", value)
    with pytest.raises(ApiError) as refused:
        svc.competition(None, 39)  # type: ignore[arg-type]  # the connection is never touched
    assert refused.value.status == 404


def test_on_and_born_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_EXPECTED_TABLE", "1")
    assert switches.expected_table_on() and xt.mode() == "on"
    monkeypatch.delenv("FBI_EXPECTED_TABLE", raising=False)
    assert not switches.expected_table_on() and xt.mode() == "off"
    assert Me.model_fields["expected_table"].default is False


def test_a_visible_table_is_served_with_its_rows_in_order() -> None:
    out = svc.served(table("visible"))
    assert isinstance(out, ExpectedTableOut) and out.version == "expected-table-v1" and out.visibility == "visible"
    assert [r.team.name for r in out.rows] == [x.name for x in xt.table(PLAYED, {10: "Alfa", 20: "Beta", 30: "Gamma"})]
    alfa = next(r for r in out.rows if r.team.id == 10)
    assert alfa.matches == 2 and alfa.points == 6 and alfa.goals_for == 5 and alfa.points_minus_xpts == pytest.approx(round(6 - alfa.xpts, 2), abs=0.011)
    assert out.label == "xG de API-Football" and out.formula == xt.FORMULA
    assert out.note == NOTE_ES and "no un pronóstico ni una señal de valor" in out.note
    assert out.matches == 3 and out.without_xg == 1


@pytest.mark.parametrize("visibility", ["sin_cobertura", "sin_medir", "no_es_liga"])
def test_a_table_the_gate_does_not_let_through_has_no_rows(visibility: str) -> None:
    out = svc.served(table(visibility))
    assert out.rows == [] and out.visibility == visibility


def test_the_owners_command_still_says_not_exposed() -> None:
    assert table("visible").as_json()["exposed"] is False and table("visible").as_json(exposed=True)["exposed"] is True
