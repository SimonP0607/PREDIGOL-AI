"""IA-406: AD-B10, the model's own calibrator (platt) judged on the figures that have no price at all (``fbi.research.noprice_b10``)."""

from __future__ import annotations

import math
import random
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest

from fbi.research import noprice_b10 as nb
from fbi.research import protocol as proto
from fbi.research import seal_b03 as sb

KO = datetime(2026, 12, 1, 20, 0, tzinfo=UTC)


def rows(*, fixture: int = 1, market: str = "OU", h: int = 24, basis: str = "needs_price", p_model: dict[str, float] | None = None,
         a: float | None = 0.0, b: float | None = 0.8, goals: tuple[int, int] = (2, 1), close: dict[str, float] | None = None,
         kickoff: datetime = KO, league: int = 39) -> list[dict[str, Any]]:
    sels = sb.MARKETS[market][1]
    p_model = p_model or dict(zip(sels, [0.6, 0.4] if len(sels) == 2 else [0.5, 0.3, 0.2], strict=True))
    moment = kickoff - timedelta(hours=h)
    return [{"fixture_id": fixture, "kickoff_at": kickoff, "provider_league_id": league, "goals_home": goals[0], "goals_away": goals[1],
             "market_key": market, "h": h, "moment": moment, "selection": s, "model_name": "dixon_coles",
             "calibration": "CALIBRATED" if basis == "champion" else "UNCALIBRATED", "basis": basis, "p_model": p_model[s],
             "platt_id": None if a is None else 7, "platt_a": a, "platt_b": b,
             "close_calibration": None if close is None else "CALIBRATED", "close_p_market": None if close is None else close[s]}
            for s in sels]


def test_the_platt_figure_is_the_one_of_the_calibration_layer() -> None:
    from fbi.intel.calibration import apply_params

    rng = random.Random(11)
    for _ in range(400):
        a, b, p = rng.uniform(-1.5, 1.5), rng.uniform(0.2, 1.6), rng.uniform(1e-7, 1 - 1e-7)
        assert math.isclose(nb.platt(a, b, p) or -1, apply_params("platt", {"a": a, "b": b}, p, None) or -2, rel_tol=1e-12)
    assert nb.platt(30.0, 1.0, 0.99) == apply_params("platt", {"a": 30.0, "b": 1.0}, 0.99, None), "the clips are the same"
    assert nb.platt(0.0, 1.0, 1.0) is None and apply_params("platt", {"a": 0.0, "b": 1.0}, 1.0, None) is None


def test_a_market_is_calibrated_outcome_by_outcome_and_scaled_to_add_up_to_one() -> None:
    cal = nb.calibrate(0.0, 0.8, {"Home": 0.5, "Draw": 0.3, "Away": 0.2})
    assert cal is not None and math.isclose(sum(cal.values()), 1.0)
    raw = {s: nb.platt(0.0, 0.8, p) or 0 for s, p in {"Home": 0.5, "Draw": 0.3, "Away": 0.2}.items()}
    assert all(math.isclose(cal[s], raw[s] / sum(raw.values())) for s in raw)
    assert cal["Home"] < 0.5 and cal["Away"] > 0.2, "a slope below one pulls an overconfident model towards the middle"


def test_only_a_complete_needs_price_reading_with_a_platt_fit_is_an_observation() -> None:
    assert len(nb.observations(rows())) == 1
    assert nb.observations(rows(basis="champion")) == [], "a calibrated reading is today's rule or the seal's, not this protocol's"
    assert nb.observations(rows(basis="no_champion")) == [], "without a champion the protocol does not apply"
    assert nb.observations(rows(a=None)) == [], "no platt fit known at that moment"
    assert nb.observations(rows()[:1]) == [], "a market with an outcome missing is not complete"


def test_one_observation_per_match_and_market_the_qualifying_moment_closest_to_the_kick_off() -> None:
    obs = nb.observations(rows(h=96) + rows(h=48) + rows(h=12, basis="champion"))
    assert [o.hours_before for o in obs] == [48], "at 12 h it had a price: the 48 h reading counts"
    obs = nb.observations(rows(h=72) + rows(h=24) + rows(market="1X2", h=96))
    assert sorted((o.market, o.hours_before) for o in obs) == [("1X2", 96), ("OU", 24)]


def test_the_close_is_kept_only_when_forecast_v1_was_calibrated_at_the_kick_off_and_the_priority_by_league() -> None:
    (o,) = nb.observations(rows(close={"Over": 0.55, "Under": 0.45}))
    assert o.p_close == {"Over": 0.55, "Under": 0.45}
    (o2,) = nb.observations(rows())
    assert o2.p_close is None
    assert nb.observations(rows(league=12345), priority={39})[0].priority is False
    assert nb.observations(rows(), priority={39})[0].priority is True


def world(n_days: int, per_day: int, *, truth: float, raw: float, b: float, seed: int = 3) -> list[nb.Observation]:
    """Synthetic OU observations whose outcome is drawn with probability ``truth``: the raw model says ``raw``, platt (a=0, slope b)."""
    rng = random.Random(seed)
    p_platt = nb.calibrate(0.0, b, {"Over": raw, "Under": 1 - raw})
    assert p_platt is not None
    out = []
    for d in range(n_days):
        for k in range(per_day):
            over = rng.random() < truth
            out.append(nb.Observation(fixture_id=d * 1000 + k, market="OU", day=date(2026, 11, 17) + timedelta(days=d),
                                      hours_before=nb.MOMENTS[k % len(nb.MOMENTS)], model="dixon_coles", priority=k % 3 == 0,
                                      outcome="Over" if over else "Under", platt_id=7, p_model={"Over": raw, "Under": 1 - raw},
                                      p_platt=p_platt, p_close=None))
    return out


def test_with_too_few_matches_the_market_is_pending_and_nothing_is_interpreted() -> None:
    v = nb.judge("OU", world(4, 100, truth=0.5, raw=0.62, b=0.0), seed=1)
    assert v.verdict == sb.PENDIENTE and "pendiente por muestra" in v.reasons[0]


def test_a_platt_figure_better_than_the_raw_model_and_calibrated_passes_without_a_market() -> None:
    v = nb.judge("OU", world(30, 60, truth=0.5, raw=0.62, b=0.0), seed=1)
    assert v.verdict == sb.PASA, v.reasons
    assert v.vs_raw is not None and v.vs_raw.high < 0 and v.n == 1800 and v.days == 30
    assert max(v.ece.values()) <= sb.MAX_ECE < max(v.ece_raw.values()), "the raw model is the overconfident one"
    assert sum(s["n"] for s in v.moments.values()) == 1800 and set(v.priority) == {"prioridad", "resto"}
    assert v.vs_close == {"n": 0, "mean": None}


def test_a_platt_figure_no_better_than_the_raw_model_or_miscalibrated_does_not_pass() -> None:
    same = nb.judge("OU", world(30, 60, truth=0.62, raw=0.62, b=1.0), seed=1)
    assert same.verdict == sb.NO_PASA and any("no baja el log loss" in r for r in same.reasons)
    half = nb.judge("OU", world(30, 60, truth=0.7, raw=0.62, b=0.0), seed=1)
    assert half.verdict == sb.NO_PASA and any("ECE" in r for r in half.reasons)


def test_the_coverage_of_the_next_hours_counts_what_a_platt_fit_would_cover() -> None:
    upcoming: list[dict[str, Any]] = [{"market_key": "1X2", "current_calibration": "CALIBRATED", "seal_basis": "champion", "has_platt": True},
                {"market_key": "1X2", "current_calibration": "UNCALIBRATED", "seal_basis": "needs_price", "has_platt": True},
                {"market_key": "1X2", "current_calibration": "UNCALIBRATED", "seal_basis": "needs_price", "has_platt": False},
                {"market_key": "OU", "current_calibration": None, "seal_basis": "no_champion", "has_platt": False},
                {"market_key": "AH", "current_calibration": "CALIBRATED", "seal_basis": "champion", "has_platt": True}]
    cov = nb.coverage(upcoming)
    assert cov["1X2"] == {"partidos": 3, "calibrados_hoy": 1, "sin_precio": 2, "sin_precio_con_platt": 1}
    assert cov["OU"] == {"partidos": 1, "calibrados_hoy": 0, "sin_precio": 0, "sin_precio_con_platt": 0}
    assert cov["BTTS"]["partidos"] == 0 and "AH" not in cov


def test_the_verdicts_carry_the_protocol_stamp_and_its_seed() -> None:
    out = nb.report(rows(), measured_at=KO)
    assert out["stamp"] == proto.stamp("AD-B10") and out["stamp"]["version"] == "proto-ad-b10-v1"
    assert set(out["verdicts"]) == {"1X2", "OU", "BTTS"} and set(out["verdicts"].values()) == {sb.PENDIENTE}
    assert out["calibrator"] == "cal-logit2-v1" and out["coverage_next_hours"]["hours"] == 96
    assert proto.require("AD-B10").seed == 20261217


@pytest.mark.parametrize("goals,outcome", [((1, 1), "Draw"), ((0, 2), "Away")])
def test_the_loss_is_the_multiclass_log_loss_of_what_happened(goals: tuple[int, int], outcome: str) -> None:
    (o,) = nb.observations(rows(market="1X2", goals=goals))
    assert o.outcome == outcome and math.isclose(o.loss(o.p_platt), -math.log(o.p_platt[outcome]))
    assert math.isclose(o.loss(o.p_model), -math.log(o.p_model[outcome] / sum(o.p_model.values())))
