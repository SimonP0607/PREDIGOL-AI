"""EXP-E2 (RP-9.2): the residual, the cases out of the rows, and the verdict over the sample the protocol fixes."""

from __future__ import annotations

import math
import random
from datetime import UTC, date, datetime, timedelta

import pytest

from fbi.research import exp_conditions, exp_e2, exp_protocol

DAY0 = date(2026, 11, 27)


def row(fixture: int, side: str, margin: int, q: float | None, positions: list[str], day: int = 0) -> dict[str, object]:
    return {"fixture_id": fixture, "team_side": side, "kickoff_at": datetime(2026, 11, 27, 18, tzinfo=UTC) + timedelta(days=day), "margin": margin, "q_win": q,
            "eleven": {"1": "Uno Primero", "2": "David Kamara"}, "absent": [{"man": 50 + i, "name": f"Hombre {'ABC'[i]}lonso", "position": p} for i, p in enumerate(positions)]}


def world(n: int, shift: float, seed: int = 3) -> list[exp_e2.Case]:
    rng = random.Random(seed)
    out = []
    for i in range(n):
        q = 0.45
        out.append(exp_e2.Case(i, "home", DAY0 + timedelta(days=i % 60), (exp_e2.DEFENDER,), (1.0 if rng.random() < q + shift else 0.0) - q))
    return out


def test_the_residual_is_the_win_minus_the_prior_probability() -> None:
    assert exp_e2.residual(1, 0.4) == pytest.approx(0.6) and exp_e2.residual(0, 0.4) == pytest.approx(-0.4) and exp_e2.residual(-2, 0.4) == pytest.approx(-0.4)


def test_a_row_with_no_prior_price_is_not_a_case_and_the_types_come_from_the_positions() -> None:
    found = exp_e2.cases_of([row(1, "home", 1, 0.5, ["Goalkeeper", "Attacker"]), row(2, "away", 0, None, ["Defender"]), row(3, "home", -1, 0.3, [""])])
    assert [c.fixture for c in found] == [1, 3]
    assert found[0].types == (exp_e2.GOALKEEPER, exp_e2.FORWARD) and found[1].types == (), "an unknown position counts in the sample, in no type"
    assert found[0].residual == pytest.approx(0.5) and found[1].residual == pytest.approx(-0.3)


def test_a_man_who_starts_under_another_number_is_not_absent() -> None:
    one = row(1, "home", 1, 0.5, ["Goalkeeper", "Attacker"])
    one["absent"] = [{"man": 90, "name": "D. Kamara", "position": "Goalkeeper"}]
    two = row(2, "home", 1, 0.5, [])
    two["absent"] = [{"man": 90, "name": "D. Kamara", "position": "Goalkeeper"}, {"man": 91, "name": "Pedro Rojas", "position": "Attacker"}]
    assert [(c.fixture, c.types) for c in exp_e2.cases_of([one, two])] == [(2, (exp_e2.FORWARD,))]


def test_below_the_fixed_sample_nothing_is_declared() -> None:
    judgement, figures = exp_e2.judge(world(499, 0.0), seed=7)
    assert judgement.verdict == "insuficiente" and "499 de 500" in judgement.reason and math.isnan(judgement.mean) and figures["n"] == 499


def test_a_residual_within_the_error_is_an_abandonment_and_a_clear_one_is_a_success() -> None:
    flat, figures = exp_e2.judge(world(1500, 0.0), seed=7)
    assert flat.verdict == "abandono" and figures["low"] < 0.0 < figures["high"]
    moved, figures = exp_e2.judge(world(1500, 0.12), seed=7)
    assert moved.verdict == "exito" and figures["low"] > 0.0 and figures["same_sign_halves"] is True and moved.n == 1500


def test_it_is_the_protocols_sample_and_plugs_into_the_launcher() -> None:
    assert exp_e2.REQUIRED == 500 and exp_e2.KEY == "EXP-E2" and exp_protocol.E2.segments == exp_e2.TYPES and "500 casos" in exp_protocol.E2.min_sample
    assert "fbi.research.exp_e2" in exp_conditions.PLUGINS
    exp_conditions.unregister("EXP-E2")
    try:
        spec = exp_e2.register()
        assert spec.required == 500 and spec.run is exp_e2.run
    finally:
        exp_conditions.unregister("EXP-E2")
