"""The verdict of LAD-P1 over the shadow and the settled results (``fbi.forecasting.ladder_verdict``): the outcome of each figure, what stays out, and the arithmetic of the window."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest

from fbi.forecasting import ladder_eval
from fbi.forecasting import ladder_verdict as lv

D = Decimal
GOALS = {"home": 2, "away": 1, "h1_home": 1, "h1_away": 0, "h2_home": 1, "h2_away": 1}


@pytest.mark.parametrize(
    ("market", "selection", "line", "expected"),
    [
        ("OU", "Over", D("2.5"), "win"), ("OU", "Under", D("2.5"), "lose"), ("OU", "Over", D("3"), "push"), ("OU", "Under", D("3"), "push"),
        ("OU_HOME", "Over", D("1.5"), "win"), ("OU_HOME", "Over", D("2"), "push"), ("OU_AWAY", "Over", D("1.5"), "lose"), ("OU_AWAY", "Under", D("0.5"), "lose"),
        ("OU_1H", "Over", D("0.5"), "win"), ("OU_1H", "Over", D("1.5"), "lose"), ("OU_2H", "Over", D("1.5"), "win"), ("OU_2H", "Under", D("2"), "push"),
        ("AH", "Home", D("-0.5"), "win"), ("AH", "Home", D("-1"), "push"), ("AH", "Away", D("1.5"), "win"), ("AH", "Away", D("1"), "push"), ("AH", "Away", D("0.5"), "lose"),
    ],
)
def test_the_outcome_of_a_figure_follows_the_goals_of_its_own_market(market: str, selection: str, line: Decimal, expected: str) -> None:
    assert lv.state_of(market, selection, line, GOALS) == expected


def test_what_the_protocol_leaves_out_has_no_outcome() -> None:
    assert lv.state_of("OU", "Over", D("2.25"), GOALS) is None and lv.state_of("AH", "Home", D("-0.75"), GOALS) is None, "quarter lines are not scored"
    assert lv.state_of("OU", "Over", D("-0.25"), GOALS) is None
    assert lv.state_of("BTTS", "Yes", D("0"), GOALS) is None and lv.state_of("1X2", "Home", D("0"), GOALS) is None, "only goal and handicap lines"
    assert lv.state_of("OU_1H", "Over", D("0.5"), {"home": 2, "away": 1, "h1_home": None, "h1_away": None}) is None, "no half-time score, no outcome"


def shadow_row(fixture: int, day: date, *, market: str = "OU", line: str = "2.5", selection: str = "Over", win: float = 0.5, push: float = 0.0, p_win: float = 0.5,
               kind: str = "half") -> dict[str, object]:
    when = datetime(day.year, day.month, day.day, 19, tzinfo=UTC)
    return {"fixture_id": fixture, "market": market, "selection": selection, "line": D(line), "kickoff_at": when, "win": win, "push": push,
            "half_win": p_win, "half_push": push, "half_kind": kind, "pooled_win": p_win, "pooled_push": push, "pooled_kind": kind}


def test_only_projected_lines_of_settled_matches_enter_the_loss() -> None:
    day = date(2026, 12, 1)
    shadow = [shadow_row(1, day), shadow_row(1, day, line="3.5", kind="kept"), shadow_row(1, day, line="1.5", kind="none"), shadow_row(2, day), shadow_row(1, day, line="2.25")]
    rows = lv.figure_rows(shadow, {1: GOALS}, variant="pooled")
    assert len(rows) == 1 and rows[0]["state"] == "win" and rows[0]["day"] == day, "kept, none, unsettled match and quarter line stay out"


def test_the_share_counts_only_matches_refused_by_tests_3_and_7() -> None:
    matches = [
        {"fixture_id": 1, "stored_violations": {"3": 2}, "half_violations": {"3": 0}, "pooled_violations": {"3": 0}},
        {"fixture_id": 2, "stored_violations": {"7": 1}, "half_violations": {"7": 1}, "pooled_violations": {"7": 0}},
        {"fixture_id": 3, "stored_violations": {"3": 1}, "half_violations": {"3": 0}, "pooled_violations": {"3": 0, "5": 1}},
        {"fixture_id": 4, "stored_violations": {"5": 3}, "half_violations": {"5": 3}, "pooled_violations": {"5": 3}},
        {"fixture_id": 5, "stored_violations": {}, "half_violations": {}, "pooled_violations": {}},
    ]
    for variant in ("pooled", "half"):
        share, n = lv.publishable_share(matches, variant=variant)
        assert share == pytest.approx(2 / 3) and n == 3, "a match refused by test 5 only is not counted; one that gains a test-5 violation is not fixed"
    assert lv.publishable_share(matches[3:], variant="pooled") == (None, 0)


def window(days: int, per_day: int, *, projected: float, stored: float = 0.5) -> tuple[list[dict[str, object]], list[dict[str, object]], dict[int, dict[str, int | None]]]:
    start = ladder_eval.FROZEN_ON + timedelta(days=1)
    shadow: list[dict[str, object]] = []
    matches: list[dict[str, object]] = []
    goals: dict[int, dict[str, int | None]] = {}
    fixture = 0
    for d in range(days):
        for _ in range(per_day):
            fixture += 1
            shadow.append(shadow_row(fixture, start + timedelta(days=d), win=stored, p_win=projected))
            matches.append({"fixture_id": fixture, "stored_violations": {"3": 1}, "half_violations": {"3": 0}, "pooled_violations": {"3": 0}})
            goals[fixture] = {"home": 2, "away": 1}
    return shadow, matches, goals


def test_a_short_window_is_pending_and_says_how_far_it_is() -> None:
    out = lv.verdict(*window(5, 100, projected=0.5))
    assert out["verdict"] == "pendiente" and out["variants"]["pooled"]["days"] == 5 and out["variants"]["pooled"]["figures"] == 500
    assert "no se juzga antes" in out["variants"]["pooled"]["why"]


def test_a_long_window_with_the_same_figures_meets_the_criterion_and_a_worse_one_does_not() -> None:
    same = lv.verdict(*window(31, 200, projected=0.5))
    assert same["verdict"] == "cumple" and same["variants"]["pooled"]["decides"] and not same["variants"]["half"]["decides"]
    assert same["variants"]["pooled"]["difference"] == pytest.approx(0.0) and same["variants"]["pooled"]["by_market"]["OU"]["figures"] == 6200
    worse = lv.verdict(*window(31, 200, projected=0.3))
    assert worse["verdict"] == "no_cumple" and worse["variants"]["pooled"]["low"] > ladder_eval.MARGIN


def test_a_window_where_too_few_refused_matches_become_publishable_does_not_meet_it() -> None:
    shadow, matches, goals = window(31, 200, projected=0.5)
    for m in matches:
        m["pooled_violations"] = {"3": 1}
    out = lv.verdict(shadow, matches, goals)
    assert out["verdict"] == "no_cumple" and "publicables" in out["variants"]["pooled"]["why"]
