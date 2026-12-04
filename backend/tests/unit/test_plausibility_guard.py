"""IA-270 (second audit, C-19): a model 20 points or more from the market is a symptom, not value. Pure."""

from __future__ import annotations

from decimal import Decimal

from fbi.parlays.engine import GateConfig, Leg, Reject, assess
from fbi.picks import plausibility as pl
from tests.unit.test_parlay_engine import NOW, cand


def test_the_switch_is_born_off_and_only_on_sets_the_gate() -> None:
    assert pl.mode({}) == "off" and pl.mode({"FBI_PICK_DISPLAY_PROB": "shadow"}) == "shadow" and pl.mode({"FBI_PICK_DISPLAY_PROB": "ON"}) == "on"
    assert pl.gap_limit({}) is None and pl.gap_limit({"FBI_PICK_DISPLAY_PROB": "shadow"}) is None
    assert pl.gap_limit({"FBI_PICK_DISPLAY_PROB": "on"}) == Decimal("0.20")


def test_the_judge_marks_a_gap_of_twenty_points_either_way() -> None:
    assert pl.judge(Decimal("0.54"), Decimal("0.17")) == "anomalia_datos", "«Más de 4,25 goles: 54 % frente a 17 %»"
    assert pl.judge(Decimal("0.30"), Decimal("0.50")) == "anomalia_datos"
    assert pl.judge(Decimal("0.571"), Decimal("0.519")) == "ok"
    assert pl.judge(None, Decimal("0.5")) is None and pl.judge(Decimal("0.5"), None) is None


def test_the_gate_refuses_an_implausible_gap_only_when_set() -> None:
    wild = cand(1, price="4.55", p_model="0.54", p_fair="0.17", price_age_min=5)
    off = GateConfig(max_probability_gap=None)
    on = GateConfig(max_probability_gap=Decimal("0.20"))
    assert isinstance(assess(wild, NOW, off), (Leg, Reject)) and assess(wild, NOW, off) != Reject.IMPLAUSIBLE_GAP
    assert assess(wild, NOW, on) == Reject.IMPLAUSIBLE_GAP
    sane = cand(2, price="1.85", p_model="0.571", p_fair="0.519")
    assert assess(sane, NOW, on) == assess(sane, NOW, off), "a plausible selection is judged exactly as before"
