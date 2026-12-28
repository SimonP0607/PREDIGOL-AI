"""IA-628: how the goals of a match fall in its two halves (``score_matrix.Split``) once its final score is known. Pure."""

from __future__ import annotations

import math
from dataclasses import asdict, replace
from datetime import UTC, datetime
from decimal import Decimal

import numpy as np
import pytest

from fbi.api.services import reader_lines as service
from fbi.forecasting import score_matrix as sm
from fbi.market import reader_lines as rl

MATCH = sm.build(sm.Params(1.62, 1.08, -0.06, "dixon_coles"))
ALONE = sm.Split(0.4450)
LEARNT = sm.Split(0.4439, even=0.0536, level_first=0.0317, level_second=-0.0254, home_first=0.0134, turned=0.1435)


def level(matrix: sm.ScoreMatrix) -> float:
    return float(np.trace(matrix.p))


def test_with_nothing_measured_each_goal_falls_on_its_own() -> None:
    """The split of before: two binomials, one a side."""
    n = MATCH.p.shape[0]
    for share, second in ((0.445, False), (0.555, True)):
        t = np.array([[math.comb(m, k) * share ** k * (1 - share) ** (m - k) if k <= m else 0.0 for m in range(n)] for k in range(n)])
        assert np.allclose(sm.half(MATCH, ALONE, second=second).p, t @ MATCH.p @ t.T, atol=1e-12)


@pytest.mark.parametrize("split", [ALONE, LEARNT, sm.Split(0.3, even=-0.1), sm.Split(0.5, level_first=0.3, turned=-0.4), sm.Split(0.44, level_second=-0.5, home_first=0.2)])
def test_the_two_halves_are_one_match(split: sm.Split) -> None:
    first, second, ways = sm.half(MATCH, split), sm.half(MATCH, split, second=True), sm.by_halves(MATCH, split)
    assert first.p.sum() == pytest.approx(1.0) and second.p.sum() == pytest.approx(1.0) and ways.p.sum() == pytest.approx(1.0)
    n = MATCH.p.shape[0]
    whole, early, late = np.zeros((n, n)), np.zeros((n, n)), np.zeros((n, n))
    np.add.at(whole, (ways.home_first + ways.home_second, ways.away_first + ways.away_second), ways.p)
    np.add.at(early, (ways.home_first, ways.away_first), ways.p)
    np.add.at(late, (ways.home_second, ways.away_second), ways.p)
    assert np.allclose(whole, MATCH.p) and np.allclose(early, first.p) and np.allclose(late, second.p), "every way of falling adds up to the match and to each half"
    ends = sm.half_time_full_time(MATCH, split)
    i, j = np.indices((n, n))
    for last, hit in (("Home", i > j), ("Draw", i == j), ("Away", i < j)):
        assert sum(p for (_, end), p in ends.items() if end == last) == pytest.approx(float(MATCH.p[hit].sum()))
        assert sum(p for (half, _), p in ends.items() if half == last) == pytest.approx(float(first.p[hit].sum()))
    for side, a, b in (("", ways.home_first + ways.away_first, ways.home_second + ways.away_second), ("HOME", ways.home_first, ways.home_second),
                       ("AWAY", ways.away_first, ways.away_second)):
        busier = sm.busier_half(MATCH, split, side)
        assert busier == pytest.approx([float(ways.p[a > b].sum()), float(ways.p[a == b].sum()), float(ways.p[a < b].sum())]) and sum(busier) == pytest.approx(1.0)


def test_each_number_moves_what_its_name_says_and_the_match_stays_as_it_was() -> None:
    def chance(split: sm.Split, hit: str) -> float:
        w = sm.by_halves(MATCH, split)
        first, second = np.sign(w.home_first - w.away_first), np.sign(w.home_second - w.away_second)
        last = np.sign(w.home_first + w.home_second - w.away_first - w.away_second)
        return float(w.p[{"a goal in both": (w.home_first + w.away_first > 0) & (w.home_second + w.away_second > 0), "level at half time": first == 0, "level second half": second == 0,
                          "home ahead at half time": first > 0, "turned round": first * last < 0}[hit]].sum())

    for name, hit in (("even", "a goal in both"), ("level_first", "level at half time"), ("level_second", "level second half"), ("home_first", "home ahead at half time"),
                      ("turned", "turned round")):
        said = [chance(replace(ALONE, **{name: x}), hit) for x in (-0.3, 0.0, 0.3)]
        assert said == sorted(said) and said[2] - said[0] > 0.004, name
    assert chance(LEARNT, "turned round") > chance(ALONE, "turned round") + 0.004 and level(sm.half(MATCH, LEARNT, second=True)) < level(sm.half(MATCH, ALONE, second=True)) - 0.008
    assert abs(level(sm.half(MATCH, LEARNT)) - level(sm.half(MATCH, ALONE))) < 0.004, "a first half ends level as often as it was said"


def test_a_split_is_a_share_and_finite_numbers() -> None:
    for share in (0.0, 1.0, -0.2, 1.4):
        with pytest.raises(ValueError, match="between 0 and 1"):
            sm.Split(share)
    with pytest.raises(ValueError, match="finite"):
        sm.Split(0.4, turned=math.inf)


def test_the_file_of_the_measurement_says_how_the_goals_fell_and_the_product_reads_them_so() -> None:
    gate = rl.load()
    split = sm.Split(gate.first_half, **gate.halves)
    for name, x in asdict(LEARNT).items():
        assert getattr(split, name) == pytest.approx(x, abs=0.02), name
    at, zero, line = datetime(2026, 12, 28, 12, tzinfo=UTC), Decimal(0), Decimal("2.5")
    stated = {("1X2", "Home", zero): 0.47, ("1X2", "Draw", zero): 0.27, ("1X2", "Away", zero): 0.26, ("OU", "Over", line): 0.5, ("OU", "Under", line): 0.5}
    whole = service.ReaderLines(gate=gate, stated={k: (p, at) for k, p in stated.items()}, signed={}, counts={}).whole
    assert whole is not None and whole.split == split
