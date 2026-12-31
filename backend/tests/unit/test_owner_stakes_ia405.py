"""IA-405: the units in shadow (``stake-v1``) told to the owner beside one fixed unit (``fbi.ops.owner_stakes``, pure) and the worker job."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any, cast

import pytest

from fbi.api.contracts.intelligence.stakes import PARLAY_MAX_UNITS, STAKE_UNITS
from fbi.ops import owner_stakes as os_
from fbi.parlays.settlement_states import STATES

AT = datetime(2026, 12, 21, 18, 10, tzinfo=UTC)  # Monday 21-dec, 13:10 in Bogotá


def row(i: int, day: date, kind: str, units: str, legs: list[tuple[str, str | None]], role: str = "CHAMPION") -> dict[str, Any]:
    odds = Decimal(1)
    for o, _ in legs:
        odds *= Decimal(o)
    return {"id": i, "day": day, "kind": kind, "odds": odds, "stake_units": Decimal(units),
            "legs": [{"decision": 100 + k, "odds": o, "result": r, "calibrator_role": role, "state": "APROBADO"} for k, (o, r) in enumerate(legs)]}


def test_the_steps_and_the_leg_factors_are_the_contracts_and_the_parlays() -> None:
    assert tuple(float(x) for x in os_.STEPS) == STAKE_UNITS and float(os_.PARLAY_MAX) == PARLAY_MAX_UNITS
    assert set(os_.FACTORS) == set(STATES)


def test_a_pick_and_a_parlay_return_by_their_legs() -> None:
    win, loss, push = os_.lines_of([row(1, date(2026, 12, 15), "pick", "0.75", [("1.80", "win")]),
                                    row(2, date(2026, 12, 15), "pick", "1", [("2.00", "loss")]),
                                    row(3, date(2026, 12, 15), "parlay", "0.25", [("1.50", "win"), ("2.00", "push")])])
    assert win.profit(Decimal(1)) == Decimal("0.80") and win.profit(win.units) == Decimal("0.6000")
    assert loss.profit(Decimal(1)) == Decimal(-1)
    assert push.profit(Decimal("0.25")) == Decimal("0.1250"), "a pushed leg gives its stake back: 1,50 on 0,25"
    half = os_.lines_of([row(4, date(2026, 12, 15), "pick", "1", [("1.90", "half_win")])])[0]
    assert half.profit(Decimal(1)) == Decimal("0.45")


def test_the_totals_compare_one_fixed_unit_with_the_units_in_shadow() -> None:
    lines = os_.lines_of([row(1, date(2026, 12, 15), "pick", "0.5", [("2.00", "win")]),
                          row(2, date(2026, 12, 16), "pick", "1", [("2.00", "loss")]),
                          row(3, date(2026, 12, 17), "pick", "1", [("2.00", None)])])
    t = os_.Totals.of(lines)
    assert (t.lines, t.staked_fixed, t.profit_fixed) == (2, Decimal(2), Decimal(0)), "an unsettled line is not counted"
    assert (t.staked_variable, t.profit_variable) == (Decimal("1.5"), Decimal("-0.50"))


def test_the_report_names_the_week_says_the_rule_and_flags_what_c17_does_not_allow() -> None:
    lines = os_.lines_of([row(1, date(2026, 12, 15), "pick", "1.5", [("1.60", "win")]),
                          row(2, date(2026, 12, 9), "parlay", "0.25", [("1.50", "win"), ("1.60", "loss")], role="INVESTIGACION")])
    title, text, counted = os_.report(lines, at=AT)
    assert title == "Unidades en sombra" and counted == 2
    assert "Semana del 14-12 al 20-12: 1 liquidadas." in text and "solo para ti" in text and "D8 sigue aplazada" in text
    assert "Fuera de los escalones de C-17" in text and "1 de 2" in text, "1,5 u is a PICK_PREMIUM cap, not a C-17 step"
    assert "Con algún calibrador que no es campeón" in text and "Muestra pequeña: 2" in text


def test_the_week_before_is_the_bogota_monday_to_sunday() -> None:
    assert os_.week_before(AT) == (date(2026, 12, 14), date(2026, 12, 20))


def test_the_owner_opens_it_with_a_button_and_no_job_sends_it(monkeypatch: pytest.MonkeyPatch) -> None:
    """UX-603: what is counted is this module's; how it is told him, ``fbi.ownerbot.reports``."""
    from apps.worker import scheduler

    from fbi.ownerbot import menu

    monkeypatch.setattr(os_, "load", lambda conn, until: os_.lines_of([row(1, date(2026, 12, 15), "pick", "1", [("1.60", "win")])]))
    said = menu._stakes(cast(Any, None), AT)
    assert said.title == "Unidades de prueba" and "• 1 terminado\n• Siempre una unidad: +0,6" in said.body
    assert not hasattr(scheduler, "_owner_stakes_now")
