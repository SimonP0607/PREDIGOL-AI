"""IA-407: AD-B11, a calibrator fitted on every outcome of every match (``fbi.research.outcome_cal``, pure)."""

from __future__ import annotations

import math
import random
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest

from fbi.research import outcome_cal as oc
from fbi.research import protocol as proto
from fbi.research import seal_b03 as sb

KO = datetime(2026, 12, 1, 20, 0, tzinfo=UTC)


@pytest.mark.parametrize("market,score,line,expected", [
    ("1X2_1H", oc.Score(2, 1, 1, 1), 0, "Draw"),
    ("1X2_2H", oc.Score(2, 1, 1, 1), 0, "Home"),
    ("BTTS_1H", oc.Score(2, 1, 1, 1), 0, "Yes"),
    ("BTTS_2H", oc.Score(2, 1, 1, 1), 0, "No"),
    ("OU_1H", oc.Score(2, 1, 1, 1), 1.5, "Over"),
    ("OU_2H", oc.Score(2, 1, 1, 1), 0.5, "Over"),
    ("OU_2H", oc.Score(2, 1, 1, 1), 1.5, "Under"),
    ("OU_HOME_1H", oc.Score(2, 1, 1, 1), 0.5, "Over"),
    ("OU_AWAY_2H", oc.Score(2, 1, 1, 1), 0.5, "Under"),
    ("DNB_1H", oc.Score(2, 1, 1, 1), 0, None),
    ("DNB_2H", oc.Score(2, 1, 1, 1), 0, "Home"),
    ("HSH", oc.Score(2, 1, 1, 1), 0, "1st Half"),
    ("HSH", oc.Score(3, 1, 1, 0), 0, "2nd Half"),
    ("HSH_HOME", oc.Score(2, 1, 1, 1), 0, "Draw"),
    ("HSH_AWAY", oc.Score(2, 1, 1, 1), 0, "1st Half"),
    ("HTFT", oc.Score(2, 1, 1, 1), 0, "Draw/Home"),
    ("HTFT", oc.Score(1, 2, 1, 0), 0, "Home/Away"),
])
def test_what_settles_each_market_of_the_halves(market: str, score: oc.Score, line: float, expected: str | None) -> None:
    assert oc.BRANCH_B[market].outcome(score, line) == expected


def test_without_a_half_time_score_or_with_a_negative_second_half_nothing_is_settled() -> None:
    assert all(m.outcome(oc.Score(2, 1), 0.5) is None for m in oc.BRANCH_B.values())
    assert oc.BRANCH_B["1X2_2H"].outcome(oc.Score(1, 1, 2, 0), 0) is None
    assert oc.BRANCH_A["1X2"].outcome(oc.Score(1, 1), 0) == "Draw" and oc.BRANCH_A["OU"].outcome(oc.Score(2, 1), 2.5) == "Over"


def test_the_selections_are_the_ones_family_v1_writes() -> None:
    assert oc.BRANCH_B["HTFT"].selections == ("Home/Home", "Home/Draw", "Home/Away", "Draw/Home", "Draw/Draw", "Draw/Away",
                                              "Away/Home", "Away/Draw", "Away/Away")
    assert oc.BRANCH_B["HSH"].selections == ("1st Half", "2nd Half", "Draw")
    assert "DC_1H" not in oc.BRANCH_B and "DC_2H" not in oc.BRANCH_B, "derived from the 1X2 of their half"
    assert len(oc.BRANCH_B) == 16 and set(oc.BRANCH_A) == {"1X2", "OU", "BTTS"}


def test_the_fit_and_its_rules_are_the_ones_of_the_calibration_layer() -> None:
    import numpy as np

    from fbi.intel import calibration, stats

    rng = random.Random(7)
    x = [rng.gauss(0, 1.2) for _ in range(800)]
    y = [1.0 if rng.random() < 1 / (1 + math.exp(-(0.3 + 0.7 * v))) else 0.0 for v in x]
    a, b = oc.fit_logistic(x, y)
    m = stats.fit_logistic(np.array(x).reshape(-1, 1), np.array(y), l2=calibration.L2)
    assert math.isclose(a, m.w[0], rel_tol=1e-9, abs_tol=1e-12) and math.isclose(b, m.w[1], rel_tol=1e-9, abs_tol=1e-12)
    assert (oc.WINDOW, oc.MIN_TRAIN, oc.L2) == (calibration.WINDOW, calibration.MIN_TRAIN, calibration.L2)


def reading(*, fixture: int = 1, market: str = "OU_1H", line: float = 0.5, kickoff: datetime = KO, p: dict[str, float] | None = None,
            ht: tuple[int | None, int | None] = (1, 0), ft: tuple[int, int] = (2, 1), league: int = 39) -> dict[str, Any]:
    spec = oc.BRANCH_B.get(market) or oc.BRANCH_A[market]
    p = p or dict(zip(spec.selections, [0.6, 0.4] if spec.binary else [1 / len(spec.selections)] * len(spec.selections), strict=True))
    sels = sorted(p)
    return {"fixture_id": fixture, "kickoff_at": kickoff, "provider_league_id": league, "ft_home": ft[0], "ft_away": ft[1],
            "ht_home": ht[0], "ht_away": ht[1], "line": line, "model_name": "halves", "selections": sels, "p_model": [p[s] for s in sels]}


def test_a_reading_is_an_observation_when_complete_and_settled() -> None:
    (o,) = oc.from_readings([reading()], oc.BRANCH_B["OU_1H"], hours=12, priority={39})
    assert (o.outcome, o.line, o.hours_before, o.priority, o.day, o.fit_day) == ("Over", 0.5, 12, True, date(2026, 12, 1), date(2026, 12, 1))
    assert math.isclose(sum(o.p_model.values()), 1.0)
    assert oc.from_readings([reading(ht=(None, None))], oc.BRANCH_B["OU_1H"], hours=12) == []
    broken = reading()
    broken["selections"], broken["p_model"] = ["Over"], [0.6]
    assert oc.from_readings([broken], oc.BRANCH_B["OU_1H"], hours=12) == []
    early = reading(kickoff=datetime(2026, 12, 1, 15, 0, tzinfo=UTC))
    (e,) = oc.from_readings([early], oc.BRANCH_B["OU_1H"], hours=12)
    assert e.fit_day == date(2026, 11, 30), "read at 22:00 Bogotá the evening before: the fit of that day"


def noprice_rows(*, fixture: int = 1, market: str = "OU", h: int = 72, basis: str = "needs_price", goals: tuple[int, int] = (2, 1),
                 close: dict[str, float] | None = None) -> list[dict[str, Any]]:
    sels = sb.MARKETS[market][1]
    p = dict(zip(sels, [0.6, 0.4] if len(sels) == 2 else [0.5, 0.3, 0.2], strict=True))
    return [{"fixture_id": fixture, "kickoff_at": KO, "provider_league_id": 39, "goals_home": goals[0], "goals_away": goals[1],
             "market_key": market, "h": h, "moment": KO - timedelta(hours=h), "selection": s, "model_name": "poisson",
             "calibration": "CALIBRATED" if basis == "champion" else "UNCALIBRATED", "basis": basis, "p_model": p[s],
             "platt_id": None, "platt_a": None, "platt_b": None, "close_calibration": None if close is None else "CALIBRATED",
             "close_p_market": None if close is None else close[s]} for s in sels]


def test_branch_a_takes_the_unit_of_ad_b10_without_needing_its_platt() -> None:
    obs = oc.from_noprice(noprice_rows(h=96) + noprice_rows(h=72) + noprice_rows(h=24, basis="champion"))
    assert [(o.hours_before, o.fit_day) for o in obs] == [(72, date(2026, 11, 28))]
    (o,) = oc.from_noprice(noprice_rows(close={"Over": 0.55, "Under": 0.45}))
    assert o.p_close == {"Over": 0.55, "Under": 0.45} and o.outcome == "Over" and o.line == 2.5


def synthetic(n_days: int, per_day: int, *, start: date, truth: float | None, raw: float, seed: int = 3, market: str = "OU_1H",
              line: float = 0.5) -> list[oc.Obs]:
    """Observations of a yes/no market whose outcome is drawn with probability ``truth`` while the model says ``raw`` give or take five
    points; with ``truth`` ``None`` the outcome is drawn with the model's own figure (a calibrated model)."""
    rng = random.Random(seed)
    out = []
    for d in range(n_days):
        day = start + timedelta(days=d)
        kickoff = datetime(day.year, day.month, day.day, 20, 0, tzinfo=UTC)
        for k in range(per_day):
            wobble = raw + rng.uniform(-0.05, 0.05)
            out.append(oc.Obs(fixture_id=d * 1000 + k, market=market, line=line, kickoff=kickoff, day=day, fit_day=day, hours_before=12,
                              model="halves", priority=k % 3 == 0,
                              outcome="Over" if rng.random() < (wobble if truth is None else truth) else "Under",
                              p_model={"Over": wobble, "Under": 1 - wobble}))
    return out


def test_a_fit_uses_only_matches_that_had_ended_before_its_day_and_within_the_window() -> None:
    obs = synthetic(60, 20, start=date(2026, 10, 24), truth=0.5, raw=0.62)
    pool = oc.Pool(obs, oc.BRANCH_B["OU_1H"])
    day = date(2026, 12, 1)
    train = pool.train_set(day)
    cutoff = oc.cutoff_of(day)
    assert cutoff == datetime(2026, 12, 1, 5, 0, tzinfo=UTC)
    assert train and max(o.kickoff for o in train) < cutoff - oc.SETTLE and min(o.kickoff for o in train) >= cutoff - oc.WINDOW
    assert len({o.day for o in train}) == 28
    assert pool.fit_for(date(2026, 10, 26)) is None, "two days of matches: below the minimum"


def test_a_calibrator_that_fixes_an_overconfident_model_passes() -> None:
    obs = synthetic(60, 70, start=date(2026, 10, 24), truth=0.5, raw=0.62)
    (v,) = oc.branch_b("OU_1H", obs, seed=1)
    assert v.verdict == sb.PASA, v.reasons
    assert v.vs_raw is not None and v.vs_raw.high < 0 and max(v.ece.values()) <= sb.MAX_ECE < max(v.ece_raw.values())
    assert v.key == "OU_1H@0.5" and v.days == 36 and v.without_fit == 0 and v.fits["days_fitted"] == 36, "17-nov to 22-dec"


def test_a_calibrator_that_cannot_beat_a_calibrated_model_does_not_pass_and_a_short_one_is_pending() -> None:
    same = oc.branch_b("OU_1H", synthetic(60, 70, start=date(2026, 10, 24), truth=None, raw=0.62), seed=1)[0]
    assert same.verdict == sb.NO_PASA and any("no baja el log loss" in r for r in same.reasons)
    short = oc.branch_b("OU_1H", synthetic(30, 20, start=date(2026, 11, 10), truth=0.5, raw=0.62), seed=1)[0]
    assert short.verdict == sb.PENDIENTE


def test_several_outcomes_are_fitted_one_against_the_rest_and_scaled_to_one() -> None:
    spec = oc.BRANCH_B["1X2_1H"]
    rng = random.Random(9)
    train = []
    for k in range(900):
        day = date(2026, 11, 1) + timedelta(days=k % 10)
        u = rng.random()
        outcome = "Home" if u < 0.35 else "Draw" if u < 0.75 else "Away"
        train.append(oc.Obs(k, "1X2_1H", 0.0, datetime(day.year, day.month, day.day, 20, tzinfo=UTC), day, day, 12, "halves", False,
                            outcome, {"Home": 0.45, "Draw": 0.3, "Away": 0.25}))
    f = oc.fit(train, spec)
    assert f is not None and set(f.params) == {"Home", "Draw", "Away"}
    p = oc.apply(f, spec, {"Home": 0.45, "Draw": 0.3, "Away": 0.25})
    assert math.isclose(sum(p.values()), 1.0) and abs(p["Draw"] - 0.4) < 0.05 and abs(p["Home"] - 0.35) < 0.05
    binary = oc.fit(synthetic(10, 60, start=date(2026, 11, 1), truth=0.5, raw=0.62), oc.BRANCH_B["OU_1H"])
    assert binary is not None and set(binary.params) == {"Over"}


def test_the_report_carries_the_protocol_stamp_and_its_seed() -> None:
    out = oc.report([], measured_at=KO)
    assert out["stamp"] == proto.stamp("AD-B11") and out["stamp"]["version"] == "proto-ad-b11-v1"
    assert proto.require("AD-B11").seed == 20261218 and out["window_days"] == 28


def test_ad_b12_base_rate_adds_half_a_match_to_each_outcome() -> None:
    spec = oc.BRANCH_B["OU_1H"]
    train = synthetic(10, 60, start=date(2026, 11, 1), truth=0.5, raw=0.6)
    over = sum(o.outcome == "Over" for o in train)
    base = oc.base_rate(train, spec)
    assert base is not None and math.isclose(base["Over"], (over + 0.5) / (len(train) + 1)) and math.isclose(sum(base.values()), 1.0)
    assert oc.base_rate(train[:100], spec) is None


def test_ad_b12_does_not_look_before_the_sample_and_judges_a_calibrated_informative_model() -> None:
    obs = synthetic(60, 70, start=date(2026, 11, 10), truth=None, raw=0.62)
    since, until = oc.PROSPECTIVE_FROM, datetime(2027, 1, 9, tzinfo=UTC)
    early = oc.identity_b("OU_1H", obs, since=since, until=datetime(2026, 12, 20, tzinfo=UTC), seed=1)[0]
    assert early.verdict == sb.PENDIENTE and early.ece == {} and early.vs_base is None and "sin mirar" in early.reasons[0]
    (v,) = oc.identity_b("OU_1H", obs, since=since, until=until, seed=1)
    assert v.n == 70 * 24 and v.days == 24, "from 16-dec (05:00 UTC) to 8-jan: 24 days"
    assert v.verdict == sb.NO_PASA and any("frecuencia previa" in r for r in v.reasons), "a model that only wobbles says nothing more"


def test_ad_b12_passes_a_model_that_knows_more_than_the_frequency_and_flags_a_miscalibrated_one() -> None:
    rng = random.Random(4)
    good: list[oc.Obs] = []
    bad: list[oc.Obs] = []
    for d in range(70):
        day = date(2026, 11, 5) + timedelta(days=d)
        kickoff = datetime(day.year, day.month, day.day, 20, 0, tzinfo=UTC)
        for k in range(70):
            p = rng.choice((0.3, 0.7))
            over = rng.random() < p
            for bucket, said in ((good, p), (bad, 0.5 + (p - 0.5) * 1.6)):
                bucket.append(oc.Obs(d * 1000 + k, "OU_1H", 0.5, kickoff, day, day, 12, "halves", False, "Over" if over else "Under",
                                     {"Over": said, "Under": 1 - said}))
    until = datetime(2027, 1, 14, tzinfo=UTC)
    (v,) = oc.identity_b("OU_1H", good, since=oc.PROSPECTIVE_FROM, until=until, seed=1)
    assert v.verdict == sb.PASA, v.reasons
    assert v.vs_base is not None and v.vs_base.high < 0 and max(v.ece.values()) <= sb.MAX_ECE
    (w,) = oc.identity_b("OU_1H", bad, since=oc.PROSPECTIVE_FROM, until=until, seed=1)
    assert w.verdict == sb.NO_PASA and any("ECE" in r for r in w.reasons)
    (info,) = oc.identity_b("OU_1H", good, since=datetime(2026, 11, 10, tzinfo=UTC), until=oc.PROSPECTIVE_FROM, seed=1, informative=True)
    assert info.verdict == oc.INFORMATIVE and info.vs_base is not None


def test_ad_b12_is_registered_with_its_own_stamp() -> None:
    out = oc.report([], measured_at=KO, key=oc.PROTOCOL_IDENTITY)
    assert out["stamp"] == proto.stamp("AD-B12") and proto.require("AD-B12").seed == 20261219
    prospective = oc.PROSPECTIVE_FROM
    assert prospective == datetime(2026, 12, 16, 5, 0, tzinfo=UTC)


def test_ad_b13_logit2_is_the_one_of_the_calibration_layer() -> None:
    import numpy as np

    from fbi.intel import calibration, stats

    rng = random.Random(8)
    x1 = [rng.gauss(0, 1) for _ in range(900)]
    x2 = [v * 0.8 + rng.gauss(0, 0.5) for v in x1]
    y = [1.0 if rng.random() < 1 / (1 + math.exp(-(0.1 + 0.3 * a + 0.6 * b))) else 0.0 for a, b in zip(x1, x2, strict=True)]
    got = oc.fit_logistic2(x1, x2, y)
    want = stats.fit_logistic(np.column_stack([x1, x2]), np.array(y), l2=calibration.L2).w
    assert all(math.isclose(g, w, rel_tol=1e-9, abs_tol=1e-12) for g, w in zip(got, want, strict=True))


def market_obs(n_days: int, per_day: int, *, start: date, seed: int = 5, model_bias: float = 0.1) -> list[oc.Obs]:
    """BTTS observations where the market knows the truth and the model is ``model_bias`` too high."""
    rng = random.Random(seed)
    out = []
    for d in range(n_days):
        day = start + timedelta(days=d)
        kickoff = datetime(day.year, day.month, day.day, 20, 0, tzinfo=UTC)
        for k in range(per_day):
            truth = rng.uniform(0.35, 0.65)
            said = min(truth + model_bias, 0.95)
            out.append(oc.Obs(d * 1000 + k, "BTTS", 0.0, kickoff, day, day, 24, "poisson", k % 4 == 0,
                              "Yes" if rng.random() < truth else "No", {"Yes": said, "No": 1 - said}, None,
                              {"Yes": truth, "No": 1 - truth}))
    return out


def test_ad_b13_counts_without_looking_and_passes_a_logit2_that_leans_on_a_good_market() -> None:
    spec = oc.BRANCH_A["BTTS"]
    train = market_obs(60, 60, start=date(2026, 10, 24))
    later = market_obs(40, 60, start=date(2026, 12, 16), seed=6)
    early = oc.judge_market(spec, later[:600], oc.MarketPool(train, spec), seed=1)
    assert early.verdict == sb.PENDIENTE and early.vs_raw is None and early.ece == {} and "sin mirar" in early.reasons[0]
    pool = oc.MarketPool(train + later, spec)
    v = oc.judge_market(spec, later, pool, seed=1)
    assert v.verdict == sb.PASA, v.reasons
    assert v.vs_raw is not None and v.vs_raw.high < 0 and v.vs_close["mean"] <= oc.MAX_VS_MARKET and max(v.ece.values()) <= sb.MAX_ECE
    f = pool.market_fit_for(date(2026, 12, 20))
    assert f is not None and f.params[2] > f.params[1], "the market carries more weight than the biased model"


def test_ad_b13_reads_the_seal_unit_with_the_consensus_it_used() -> None:
    rows = []
    for s, p, m in (("Yes", 0.6, 0.55), ("No", 0.4, 0.45)):
        rows.append({"fixture_id": 7, "kickoff_at": KO, "provider_league_id": 39, "goals_home": 1, "goals_away": 1, "market_key": "BTTS",
                     "h": 24, "moment": KO - timedelta(hours=24), "selection": s, "model_name": "poisson", "calibration": "CALIBRATED",
                     "p": p, "p_model": p + 0.02 if s == "Yes" else p - 0.02, "p_market_used": m,
                     "market_as_of": KO - timedelta(hours=40), "current_calibration": None, "current_p": None,
                     "current_market_as_of": None})
    (o,) = oc.from_seal(rows, priority={39})
    assert (o.outcome, o.hours_before, o.kickoff, o.fit_day, o.priority) == ("Yes", 24, KO, date(2026, 11, 30), True)
    assert o.p_market == {"Yes": 0.55, "No": 0.45} and math.isclose(o.p_model["Yes"], 0.62)
    training = [{"fixture_id": 8, "kickoff_at": KO, "provider_league_id": 39, "ft_home": 2, "ft_away": 0, "ht_home": 1, "ht_away": 0,
                 "line": 0.0, "model_name": "poisson", "selections": ["No", "Yes"], "p_model": [0.45, 0.55], "p_market": [0.5, 0.5]},
                {"fixture_id": 9, "kickoff_at": KO, "provider_league_id": 39, "ft_home": 2, "ft_away": 1, "ht_home": 1, "ht_away": 0,
                 "line": 0.0, "model_name": "poisson", "selections": ["No", "Yes"], "p_model": [0.45, 0.55], "p_market": [None, None]}]
    (t,) = oc.from_market_readings(training, oc.BRANCH_A["BTTS"], hours=48)
    assert (t.fixture_id, t.outcome, t.p_market) == (8, "No", {"Yes": 0.5, "No": 0.5})


def test_ad_b13_is_registered_with_its_own_stamp() -> None:
    out = oc.report([], measured_at=KO, key=oc.PROTOCOL_MARKET)
    assert out["stamp"] == proto.stamp("AD-B13") and proto.require("AD-B13").seed == 20261220 and out["C"] == {}
