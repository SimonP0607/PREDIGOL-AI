"""AD-B14 (IA-410): the corners and yellow cards of family-v1 that AD-B07 left without a calibrator - ``outcome-cal-v1`` first (branch D)
and, only where it does not pass, the raw figure (branch E). Pure: no database."""

from __future__ import annotations

import random
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest

from fbi.families import forecast as family_forecast
from fbi.families import history
from fbi.families.score import key_shape
from fbi.families.score import measure_of as score_measure_of
from fbi.market.rules import RULES_BY_MEASURE
from fbi.picks.count_settlement import settle_numbers
from fbi.picks.settlement import Status
from fbi.research import outcome_cal as oc
from fbi.research import protocol as proto
from fbi.research import seal_b03 as sb

KO = datetime(2026, 12, 1, 20, 0, tzinfo=UTC)


@pytest.mark.parametrize("market,counts,line,expected", [
    ("CORNERS_OU", oc.Counts(7, 4), 10.5, "Over"),
    ("CORNERS_OU", oc.Counts(5, 4), 9.5, "Under"),
    ("CORNERS_1X2", oc.Counts(3, 3), 0, "Draw"),
    ("CORNERS_1X2", oc.Counts(2, 6), 0, "Away"),
    ("YELLOW_OU", oc.Counts(2, 1), 2.5, "Over"),
    ("YELLOW_OU_HOME", oc.Counts(2, 1), 1.5, "Over"),
    ("YELLOW_OU_AWAY", oc.Counts(2, 1), 1.5, "Under"),
    ("YELLOW_1X2", oc.Counts(0, 1), 0, "Away"),
    ("YELLOW_OU", oc.Counts(2, 1), 3.0, None),
])
def test_what_settles_each_count_market(market: str, counts: oc.Counts, line: float, expected: str | None) -> None:
    assert oc.BRANCH_D[market].outcome(counts, line) == expected


def test_the_markets_are_the_counts_of_family_v1_without_a_calibrator() -> None:
    assert set(oc.BRANCH_D) == {"CORNERS_OU", "CORNERS_1X2", "YELLOW_OU", "YELLOW_OU_HOME", "YELLOW_OU_AWAY", "YELLOW_1X2"}
    assert not {"CORNERS_OU_HOME", "CORNERS_OU_AWAY", "CARDS_OU", "CARDS_OU_HOME", "CARDS_OU_AWAY"} & set(oc.BRANCH_D), (
        "AD-B07 validated their calibrator")
    assert "CORNERS_DC" not in oc.BRANCH_D and "YELLOW_DC" not in oc.BRANCH_D, "derived from who has more of the count"
    assert oc.BRANCH_D["CORNERS_1X2"].selections == ("Home", "Draw", "Away")
    assert oc.BRANCH_D["YELLOW_OU"].selections == ("Over", "Under")
    families = {spec.family for spec in family_forecast.SPECS}
    assert {m.split("_")[0] for m in oc.BRANCH_D} <= families


@pytest.mark.parametrize("market", sorted(oc.BRANCH_D))
def test_the_measure_is_the_one_the_scoreboard_grades_with(market: str) -> None:
    assert oc.measure_of(market) == score_measure_of(market)


@pytest.mark.parametrize("market", sorted(oc.BRANCH_D))
def test_the_outcome_is_the_one_the_settlement_rule_gives(market: str) -> None:
    """For every count up to 15 a side and the lines family-v1 writes, the outcome is the one selection the rule of the market settles as a
    win (``fbi.picks.count_settlement``: the arithmetic that settles a pick on a family)."""
    spec = oc.BRANCH_D[market]
    measure = oc.measure_of(market)
    rule = RULES_BY_MEASURE[measure]
    home_col, away_col = history.columns_of(measure)
    kind, subject = key_shape(market)
    lines = (0.0,) if not spec.binary else (8.5, 9.5, 10.5, 11.5, 12.5) if market == "CORNERS_OU" else (
        (2.5, 3.5, 4.5) if market == "YELLOW_OU" else (1.5, 2.5))
    for line in lines:
        for h in range(16):
            for a in range(16):
                won = [s for s in spec.selections
                       if settle_numbers(rule, kind, subject, s, Decimal(str(line)), {home_col: h, away_col: a}) is Status.WIN]
                assert [spec.outcome(oc.Counts(h, a), line)] == won, (market, line, h, a, won)


def reading(*, fixture: int = 1, market: str = "YELLOW_OU", line: float = 2.5, kickoff: datetime = KO,
            p: dict[str, float] | None = None, league: int = 39) -> dict[str, Any]:
    spec = oc.BRANCH_D[market]
    p = p or dict(zip(spec.selections, [0.6, 0.4] if spec.binary else [0.45, 0.25, 0.3], strict=True))
    sels = sorted(p)
    return {"fixture_id": fixture, "kickoff_at": kickoff, "provider_league_id": league, "ft_home": 9, "ft_away": 9, "ht_home": None,
            "ht_away": None, "line": line, "model_name": "family-yellow_ft", "selections": sels, "p_model": [p[s] for s in sels]}


def test_a_count_reading_is_an_observation_only_with_its_count() -> None:
    spec = oc.BRANCH_D["YELLOW_OU"]
    counts = {1: oc.Counts(2, 1)}
    (o,) = oc.from_readings([reading(), reading(fixture=2)], spec, hours=12, priority={39}, counts=counts)
    assert (o.fixture_id, o.outcome, o.line, o.priority, o.model) == (1, "Over", 2.5, True, "family-yellow_ft"), (
        "settled from the count, not from the goals; a match without its count does not count")
    assert oc.from_readings([reading()], spec, hours=12, counts={}) == []
    (three,) = oc.from_readings([reading(market="CORNERS_1X2", line=0.0)], oc.BRANCH_D["CORNERS_1X2"], hours=12,
                                counts={1: oc.Counts(4, 4)})
    assert three.outcome == "Draw"


def synthetic(n_days: int, per_day: int, *, start: date, truth: float | None, raw: float, spread: float = 0.05, seed: int = 5,
              market: str = "YELLOW_OU", line: float = 2.5) -> list[oc.Obs]:
    """Observations of a yes/no count market: the model says ``raw`` give or take ``spread``; the outcome is drawn with probability
    ``truth`` or, with ``truth`` ``None``, with the model's own figure (a calibrated model)."""
    rng = random.Random(seed)
    out = []
    for d in range(n_days):
        day = start + timedelta(days=d)
        kickoff = datetime(day.year, day.month, day.day, 20, 0, tzinfo=UTC)
        for k in range(per_day):
            wobble = min(max(raw + rng.uniform(-spread, spread), 0.02), 0.98)
            out.append(oc.Obs(fixture_id=d * 1000 + k, market=market, line=line, kickoff=kickoff, day=day, fit_day=day, hours_before=12,
                              model="family-yellow_ft", priority=k % 3 == 0,
                              outcome="Over" if rng.random() < (wobble if truth is None else truth) else "Under",
                              p_model={"Over": wobble, "Under": 1 - wobble}))
    return out


def test_a_calibrator_that_fixes_an_overconfident_count_passes_and_the_raw_figure_is_not_asked() -> None:
    d, e = oc.branch_d("YELLOW_OU", synthetic(60, 70, start=date(2026, 10, 24), truth=0.5, raw=0.64), seed=1)
    assert [v.verdict for v in d] == [sb.PASA] and e == [], d[0].reasons
    out = oc.report_counts(d, e, measured_at=KO)
    assert out["verdicts"] == {"YELLOW_OU@2.5": oc.PASA_CALIBRATED} and set(out["D"]) == {"YELLOW_OU@2.5"} and out["E"] == {}


def test_where_the_calibrator_does_not_pass_the_raw_figure_is_judged_on_the_same_matches() -> None:
    """A calibrated, informative model: the calibrator has nothing to fix (D: NO PASA) and the raw figure knows more than the frequency
    (E: PASA) - one PASA, «sin ajuste»."""
    obs = synthetic(60, 70, start=date(2026, 10, 24), truth=None, raw=0.5, spread=0.3)
    d, e = oc.branch_d("YELLOW_OU", obs, seed=1)
    assert [v.verdict for v in d] == [sb.NO_PASA] and [v.branch for v in e] == ["E"], d[0].reasons
    assert e[0].verdict == sb.PASA and e[0].n == d[0].n, e[0].reasons
    assert oc.report_counts(d, e, measured_at=KO)["verdicts"] == {"YELLOW_OU@2.5": oc.PASA_RAW}


def test_a_drift_the_window_cannot_follow_fails_both_branches_and_a_short_sample_is_pending() -> None:
    """The yellow cards falling day after day (as FAMILIAS_F10 saw in 2026) while the model keeps saying 60 %: the calibrator of a window
    of 28 days lags behind and stays off by more than 0,03 (D: NO PASA), and the raw figure is further off still (E: NO PASA)."""
    rng = random.Random(8)
    obs = []
    for d_ in range(60):
        day = date(2026, 10, 24) + timedelta(days=d_)
        truth = 0.6 - 0.3 * d_ / 60
        for k in range(70):
            obs.append(oc.Obs(fixture_id=d_ * 1000 + k, market="YELLOW_OU", line=2.5, kickoff=datetime(day.year, day.month, day.day, 20,
                              tzinfo=UTC), day=day, fit_day=day, hours_before=12, model="family-yellow_ft", priority=False,
                              outcome="Over" if rng.random() < truth else "Under", p_model={"Over": 0.6, "Under": 0.4}))
    d, e = oc.branch_d("YELLOW_OU", obs, seed=1)
    assert [v.verdict for v in d] == [sb.NO_PASA] and [v.verdict for v in e] == [sb.NO_PASA], (d[0].reasons, e[0].reasons)
    assert oc.report_counts(d, e, measured_at=KO)["verdicts"] == {"YELLOW_OU@2.5": sb.NO_PASA}
    short_d, short_e = oc.branch_d("YELLOW_OU", synthetic(30, 20, start=date(2026, 11, 10), truth=0.5, raw=0.64), seed=1)
    assert [v.verdict for v in short_d] == [sb.PENDIENTE] and short_e == []
    assert oc.report_counts(short_d, short_e, measured_at=KO)["verdicts"] == {"YELLOW_OU@2.5": sb.PENDIENTE}


@pytest.mark.parametrize("calibrated,raw,expected", [
    (sb.PASA, None, oc.PASA_CALIBRATED),
    (sb.PENDIENTE, None, sb.PENDIENTE),
    (sb.NO_PASA, None, sb.NO_PASA),
    (sb.NO_PASA, sb.PASA, oc.PASA_RAW),
    (sb.NO_PASA, sb.PENDIENTE, sb.PENDIENTE),
    (sb.NO_PASA, sb.NO_PASA, sb.NO_PASA),
])
def test_one_verdict_per_market_and_line_in_the_fixed_order(calibrated: str, raw: str | None, expected: str) -> None:
    d = oc.Verdict("D", "YELLOW_OU", 2.5, calibrated)
    e = None if raw is None else oc.Verdict("E", "YELLOW_OU", 2.5, raw)
    assert oc.final_verdict(d, e) == expected


def test_the_report_carries_its_own_protocol_stamp_and_seed() -> None:
    out = oc.report_counts([], [], measured_at=KO)
    assert out["stamp"] == proto.stamp("AD-B14") and out["stamp"]["version"] == "proto-ad-b14-v1"
    assert proto.require(oc.PROTOCOL_COUNTS).seed == 20261221
    assert (out["eval_from"], out["window_days"]) == (oc.EVAL_FROM.isoformat(), 28)
