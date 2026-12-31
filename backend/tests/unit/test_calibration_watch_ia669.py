"""IA-669 (``calib-watch-v1``): a probability that keeps its word is left alone, one that does not is caught, and a match is one piece of evidence however many selections it has."""

from __future__ import annotations

from typing import Any

import numpy as np
import pytest

from fbi.intel import calibration, calibration_watch, stats
from fbi.intel.calibration_watch import Told, by_group, watch

OVERS = (0.5, 1.5, 2.5, 3.5, 4.5)


def matches(rng: np.random.Generator, n: int, *, too_high: float = 0.0, sharper: float = 1.0) -> tuple[Any, Any, Any]:
    """The five totals of ``n`` matches with their true probability, said with a fault or with none: the goals of a match decide its five selections at once."""
    from math import exp, factorial

    said, happened, whose = [], [], []
    for m in range(n):
        mean = rng.uniform(1.8, 3.6)
        goals = rng.poisson(mean)
        for line in OVERS:
            p = 1 - sum(exp(-mean) * mean ** k / factorial(k) for k in range(int(line) + 1))
            z = sharper * float(stats.logit(p))
            said.append(min(0.99, max(0.01, float(stats.sigmoid(z)) + too_high)))
            happened.append(float(goals > line))
            whose.append(m)
    return np.array(said), np.array(happened), whose


def test_a_forecast_that_keeps_its_word_is_left_alone_and_the_rule_of_before_retired_it() -> None:
    rng = np.random.default_rng(1)
    failed = before = 0
    for _ in range(40):
        p, y, who = matches(rng, 320)
        seen = watch(p, y, who, draws=1000)
        assert seen is not None and (seen.n, seen.matches) == (1600, 320)
        failed += seen.fails
        days = np.array(who) // 23  # fourteen days of twenty-three matches
        before += float(np.mean([stats.ece(y[days == d], p[days == d]) for d in np.unique(days)])) > 0.05
    assert failed <= 2 and before == 40


@pytest.mark.parametrize(("fault", "least"), [({"too_high": 0.08}, 18), ({"too_high": -0.08}, 18), ({"sharper": 1.8}, 18)])
def test_one_that_does_not_is_caught(fault: dict[str, float], least: int) -> None:
    rng = np.random.default_rng(2)
    caught = 0
    for _ in range(20):
        p, y, who = matches(rng, 700, **fault)
        seen = watch(p, y, who, draws=1000)
        assert seen is not None
        caught += seen.off
    assert caught >= least


def test_a_match_is_one_piece_of_evidence_and_not_as_many_as_its_selections() -> None:
    rng = np.random.default_rng(3)
    p = np.full(60, 0.5)
    y = (rng.random(60) < 0.5).astype(float)
    once, ten_times = watch(p, y, range(60)), watch(np.repeat(p, 10), np.repeat(y, 10), np.repeat(np.arange(60), 10).tolist())
    assert once is not None and ten_times is not None
    assert ten_times.n == 600 and ten_times.matches == 60 and ten_times.ece == pytest.approx(once.ece) and ten_times.noise == pytest.approx(once.noise)


def test_fewer_selections_than_asked_say_nothing_and_the_same_ones_say_the_same() -> None:
    p, y, who = matches(np.random.default_rng(4), 90, too_high=0.3)
    seen = watch(p, y, who)
    assert seen is not None and seen.n == 450 < calibration_watch.MIN_N and seen.off and not seen.fails
    assert watch(p, y, who) == seen and watch([], [], []) is None
    assert set(seen.as_json()) >= {"version", "n", "matches", "said", "happened", "ece", "noise", "p_value", "off", "worse"} and seen.as_json()["version"] == "calib-watch-v1"


def test_one_that_is_worse_than_what_it_corrects_is_caught_too() -> None:
    p, y, who = matches(np.random.default_rng(5), 500)
    worse = watch(np.clip(p + 0.1, 0.01, 0.99), y, who, p)
    better = watch(p, y, who, np.clip(p + 0.1, 0.01, 0.99))
    assert worse is not None and better is not None and worse.worse and worse.fails and "of the model it corrects" in worse.reason()
    assert better.worse_by is not None and better.worse_by < 0 and not better.worse and "keeps its word" in better.reason()


def test_an_error_under_two_points_retires_nobody_however_sure_it_is() -> None:
    n = 200_000
    p = np.full(n, 0.5)
    y = np.zeros(n)
    y[: int(n * 0.515)] = 1.0
    seen = watch(p, y, range(n), draws=200)
    assert seen is not None and seen.ece == pytest.approx(0.015) and seen.ece > seen.noise and not seen.off


def test_sixty_leagues_that_keep_their_word_name_none_and_the_one_that_does_not_is_named() -> None:
    rng = np.random.default_rng(6)
    rows = [Told(f"liga {n}", (n, m), 0.55, float(rng.random() < 0.55)) for n in range(60) for m in range(150)]
    assert [g.group for g in by_group(rows, least=100) if g.away] == [] and len(by_group(rows, least=100)) == 60
    rows += [Told("la que falla", m, 0.60, float(rng.random() < 0.40)) for m in range(150)]
    rows += [Told("con pocos", m, 0.9, 0.0) for m in range(40)]
    found = by_group(rows, least=100)
    assert [g.group for g in found if g.away] == ["la que falla"] == [found[0].group] and "con pocos" not in {g.group for g in found}
    assert found[0].happened < found[0].said and found[0].z < -4 and (found[0].n, found[0].matches) == (150, 150)


def test_the_window_is_a_month_and_the_gate_that_lets_one_in_does_not_change() -> None:
    assert calibration.RETIRE_WINDOW_DAYS == 28 and calibration.GATE_VERSION == "calib-gate-v1"
    assert (calibration.MAX_ECE, calibration.MIN_OOS_N, calibration.MIN_GAIN_VS_RAW) == (0.03, 1500, 0.005)
    assert (calibration_watch.MIN_N, calibration_watch.LEAST, calibration_watch.NOISE, calibration_watch.WORSE) == (500, 0.02, 0.995, 2.58)
