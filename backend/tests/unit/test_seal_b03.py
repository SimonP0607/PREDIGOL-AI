"""IA-403: AD-B03 v2, the stable seal judged on the figure a reader sees in the days before a match (``fbi.research.seal_b03``, pure)."""

from __future__ import annotations

import math
import random
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest

from fbi.research import protocol as proto
from fbi.research import seal_b03 as sb

KO = datetime(2026, 12, 1, 20, 0, tzinfo=UTC)


def rows(*, fixture: int = 1, market: str = "OU", h: int = 12, age_hours: float = 15, calibrated: bool = True, p: dict[str, float] | None = None,
         p_model: dict[str, float] | None = None, p_market: dict[str, float] | None = None, goals: tuple[int, int] = (2, 1),
         current: dict[str, float] | None = None, current_age_hours: float = 2, kickoff: datetime = KO, league: int = 39) -> list[dict[str, Any]]:
    sels = sb.MARKETS[market][1]
    p = p or dict(zip(sels, [0.6, 0.4, 0.0][: len(sels)] if len(sels) == 2 else [0.5, 0.3, 0.2], strict=True))
    p_model = p_model or p
    p_market = p_market or p
    moment = kickoff - timedelta(hours=h)
    return [{"fixture_id": fixture, "kickoff_at": kickoff, "provider_league_id": league, "goals_home": goals[0], "goals_away": goals[1],
             "market_key": market, "h": h, "moment": moment, "selection": s, "model_name": "dixon_coles",
             "calibration": "CALIBRATED" if calibrated else "UNCALIBRATED", "p": p[s], "p_model": p_model[s], "p_market_used": p_market[s],
             "market_as_of": moment - timedelta(hours=age_hours), "current_calibration": None if current is None else "CALIBRATED",
             "current_p": None if current is None else current[s],
             "current_market_as_of": None if current is None else moment - timedelta(hours=current_age_hours)} for s in sels]


def test_the_outcome_of_each_market_by_the_regular_time_score() -> None:
    assert [sb.outcome_of("1X2", *g) for g in ((2, 1), (1, 1), (0, 3))] == ["Home", "Draw", "Away"]
    assert [sb.outcome_of("OU", *g) for g in ((2, 1), (1, 1))] == ["Over", "Under"]
    assert [sb.outcome_of("BTTS", *g) for g in ((2, 1), (2, 0))] == ["Yes", "No"]
    with pytest.raises(ValueError):
        sb.outcome_of("AH", 1, 0)


def test_only_a_calibrated_complete_reading_with_a_price_older_than_six_hours_is_an_observation() -> None:
    assert len(sb.observations(rows(age_hours=15))) == 1
    assert sb.observations(rows(age_hours=5)) == [], "a fresh price is today's rule, not judged here"
    assert sb.observations(rows(calibrated=False)) == []
    assert sb.observations(rows()[:1]) == [], "a market with an outcome missing is not complete"
    gone = rows()
    gone[0]["market_as_of"] = None
    assert sb.observations(gone) == []


def test_one_observation_per_match_and_market_the_qualifying_moment_closest_to_the_kick_off() -> None:
    obs = sb.observations(rows(h=48, age_hours=30) + rows(h=24, age_hours=4) + rows(h=12, age_hours=16))
    assert [(o.hours_before, round(o.age.total_seconds() / 3600)) for o in obs] == [(12, 16)]
    obs = sb.observations(rows(h=48, age_hours=30) + rows(h=12, age_hours=3))
    assert [(o.hours_before, o.band()) for o in obs] == [(48, "24-96h")], "the 12 h reading had a fresh price: the 48 h one counts"


def test_the_oldest_price_of_the_outcomes_counts_and_the_current_reading_only_when_fresh_and_calibrated() -> None:
    rs = rows(age_hours=5, current={"Over": 0.61, "Under": 0.39})
    rs[1]["market_as_of"] = rs[1]["moment"] - timedelta(hours=7)
    (o,) = sb.observations(rs)
    assert round(o.age.total_seconds() / 3600) == 7 and o.p_current == {"Over": 0.61, "Under": 0.39}
    (stale,) = sb.observations(rows(current={"Over": 0.61, "Under": 0.39}, current_age_hours=8))
    assert stale.p_current is None
    (o2,) = sb.observations(rows(league=12345), priority={39})
    assert o2.priority is False and sb.observations(rows(), priority={39})[0].priority is True


def world(n_days: int, per_day: int, *, cal: float, raw: float, market: float, seed: int = 3) -> list[sb.Observation]:
    """Synthetic observations of OU whose outcome is drawn with probability ``cal``: the calibrated figure says ``cal``, the raw ``raw``."""
    rng = random.Random(seed)
    out = []
    for d in range(n_days):
        for k in range(per_day):
            over = rng.random() < cal
            out.append(sb.Observation(fixture_id=d * 1000 + k, market="OU", day=date(2026, 11, 17) + timedelta(days=d), hours_before=12,
                                      age=timedelta(hours=10 if k % 2 else 30), model="dixon_coles", priority=k % 3 == 0,
                                      outcome="Over" if over else "Under", p={"Over": cal, "Under": 1 - cal},
                                      p_model={"Over": raw, "Under": 1 - raw}, p_market={"Over": market, "Under": 1 - market}, p_current=None))
    return out


def test_with_too_few_matches_the_market_is_pending_and_nothing_is_interpreted() -> None:
    v = sb.judge("OU", world(4, 100, cal=0.5, raw=0.62, market=0.5), seed=1)
    assert v.verdict == sb.PENDIENTE and "pendiente por muestra" in v.reasons[0]


def test_a_calibrated_figure_better_than_the_raw_model_and_as_good_as_its_price_passes() -> None:
    v = sb.judge("OU", world(30, 60, cal=0.5, raw=0.62, market=0.5), seed=1)
    assert v.verdict == sb.PASA, v.reasons
    assert v.vs_raw is not None and v.vs_raw.high < 0 and v.n == 1800 and v.days == 30
    assert set(v.ece) == {"Over", "Under"} and max(v.ece.values()) <= sb.MAX_ECE
    assert v.bands["6-24h"]["n"] + v.bands["24-96h"]["n"] == 1800 and set(v.priority) == {"prioridad", "resto"}


def test_a_figure_no_better_than_the_raw_model_or_worse_than_its_price_does_not_pass() -> None:
    same = sb.judge("OU", world(30, 60, cal=0.5, raw=0.5, market=0.5), seed=1)
    assert same.verdict == sb.NO_PASA and any("no baja el log loss" in r for r in same.reasons)
    obs = world(30, 60, cal=0.5, raw=0.62, market=0.5)
    shifted = [sb.Observation(o.fixture_id, o.market, o.day, o.hours_before, o.age, o.model, o.priority, o.outcome,
                              {"Over": 0.56, "Under": 0.44}, o.p_model, o.p_market, None) for o in obs]
    v = sb.judge("OU", shifted, seed=1)
    assert v.verdict == sb.NO_PASA and any("peor que el consenso" in r for r in v.reasons) and any("ECE" in r for r in v.reasons)


def test_the_verdicts_carry_the_protocol_v2_stamp_and_its_seed() -> None:
    out = sb.report(rows(), measured_at=KO)
    assert out["stamp"] == proto.stamp("AD-B03") and out["stamp"]["version"] == "proto-ad-b03-v2"
    assert set(out["verdicts"]) == {"1X2", "OU", "BTTS"} and set(out["verdicts"].values()) == {sb.PENDIENTE}
    assert proto.require("AD-B03").seed == 20261216


def test_the_loss_is_the_multiclass_log_loss_of_what_happened() -> None:
    (o,) = sb.observations(rows(market="1X2", goals=(1, 1), p={"Home": 0.5, "Draw": 0.25, "Away": 0.25}))
    assert o.outcome == "Draw" and math.isclose(o.loss(o.p), -math.log(0.25))
    assert math.isclose(o.loss({"Home": 1.0, "Draw": 0.5, "Away": 0.5}), -math.log(0.25)), "normalised over the outcomes"


def test_the_ece_is_the_one_of_the_calibration_gate() -> None:
    import numpy as np

    from fbi.intel import stats

    rng = random.Random(5)
    p = [rng.random() for _ in range(500)]
    y = [1.0 if rng.random() < x else 0.0 for x in p]
    assert math.isclose(sb.ece(y, p), stats.ece(np.array(y), np.array(p)))
