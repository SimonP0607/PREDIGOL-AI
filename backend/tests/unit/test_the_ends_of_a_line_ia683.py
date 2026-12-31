"""IA-683: a line has to keep its word where the page says it the most and where it says it the least, and not only on the average. Pure."""

from __future__ import annotations

from typing import Any

import numpy as np
import pytest
from scripts import ia_reader_lines as tool

from fbi.market import reader_lines as rl

FINE: dict[str, Any] = {"matches": 9000, "said": 0.5, "happened": 0.5, "recent": 0.0, "bands": 0.004}


def tails(high: tuple[float, float, bool], recent: tuple[float, float, bool] | None) -> dict[str, Any]:
    low = [900, 0.3, 0.3, False]
    return {"all": {"high": [900, *high], "low": low}, "recent": {} if recent is None else {"high": [450, *recent], "low": [450, 0.3, 0.3, False]}}


@pytest.mark.parametrize(("high", "recent", "holds"), [
    ((0.70, 0.64, True), (0.70, 0.65, False), False),   # off over a year and still further than three points in the last half
    ((0.70, 0.64, True), (0.70, 0.68, False), True),    # it was off, and keeps its word now
    ((0.70, 0.64, True), (0.70, 0.75, True), True),     # now it is off on the other side: nothing that lasts
    ((0.70, 0.66, False), (0.70, 0.62, True), True),    # over all its matches it is what chance gives
    ((0.70, 0.68, True), (0.70, 0.62, True), True),     # over all of them it is under three points
    ((0.70, 0.60, True), None, True),                   # too few recent matches to be asked
    ((0.04, 0.052, True), (0.04, 0.055, True), False),  # of what comes in four times in a hundred, a quarter of it is too much
    ((0.04, 0.048, True), (0.04, 0.055, True), True)])
def test_an_end_is_off_only_when_it_lasts(high: tuple[float, float, bool], recent: tuple[float, float, bool] | None, holds: bool) -> None:
    m = {**FINE, "tails": tails(high, recent)}
    assert rl.tails_hold(m) is holds and rl.passes(m) is holds
    assert rl.passes(FINE) and rl.passes({**FINE, "tails": None}), "a line whose ends were not measured is not taken away for it"


def test_how_far_an_end_may_be() -> None:
    assert [rl.tail_limit(p) for p in (0.5, 0.12, 0.04, 0.98)] == pytest.approx([0.03, 0.03, 0.01, 0.005])


def test_the_two_ends_are_the_tenths_of_what_the_page_says() -> None:
    p = np.concatenate([np.full(400, 0.8), np.full(3200, 0.5), np.full(400, 0.2), np.full(2000, 0.004), np.full(2000, 0.995)])
    y = np.concatenate([np.arange(400) < 280, np.arange(3200) < 1600, np.arange(400) < 80, np.zeros(2000), np.ones(2000)]).astype(float)
    ends = tool.ends_of(p, y)
    assert ends["high"] == [400, 0.8, 0.7, True] and ends["low"] == [400, 0.2, 0.2, False], "what is told as «less than 1 %» has its own measure"
    assert tool.ends_of(p[:2900], y[:2900]) == {}, "with fewer than three hundred matches at an end nothing is asked"


def test_something_rare_is_measured_with_the_chance_of_what_is_rare() -> None:
    def far(expected: int, seen: int, n: int = 1000) -> bool:
        said = expected / n
        return tool._further_than_chance(said, seen / n, n, float(np.sqrt(n * said * (1 - said))))

    assert not far(3, 8) and far(3, 10), "eight for three come once in fifty times; the normal curve would call it three errors"
    assert not far(100, 122) and far(100, 126)
    assert tool._further_than_chance(0.997, 0.990, 1000, 1.73) and not tool._further_than_chance(0.997, 0.992, 1000, 1.73), "the same of what nearly always happens"


def market(b: float, n: int = 40_000, seed: int = 683) -> tool.Market:
    """A market the page says with a slope of ``b``, all year long."""
    rng = np.random.default_rng(seed)
    p = rng.beta(6, 6, n)
    return tool.Market("X", rng.uniform(0, 372, n), {"Yes": p}, {"Yes": (rng.random(n) < tool.shaped(p, 0.0, b)).astype(float)}, False)


def test_a_market_is_corrected_before_it_is_taken_away(monkeypatch: pytest.MonkeyPatch) -> None:
    wrong, right = market(0.7), market(1.0)
    monkeypatch.setattr(tool, "Z", 1e9)  # nothing is said better by that much: only the ends can keep a correction
    kept = tool.judge(wrong)
    assert kept.shapes is not None and kept.shapes["Yes"][1] == pytest.approx(0.7, abs=0.05)
    assert rl.tails_hold(kept.row(0.0, {"Yes": (kept.q["Yes"], wrong.y["Yes"][kept.keep])})["selections"]["Yes"])
    assert not rl.tails_hold(tool.numbers(wrong.p["Yes"], wrong.y["Yes"], wrong.ago))
    assert tool.judge(right).shapes is None, "a market whose ends hold is left as it is"


def test_a_correction_that_says_the_matches_worse_is_not_kept(monkeypatch: pytest.MonkeyPatch) -> None:
    wrong = market(0.7)
    monkeypatch.setattr(tool.Market, "loss", lambda self, q, keep: np.where(np.arange(int(keep.sum())) % 2, 1.0, 1.01) if q["Yes"] is not None and not np.array_equal(
        q["Yes"], self.p["Yes"][keep]) else np.where(np.arange(int(keep.sum())) % 2, 0.99, 1.0))
    assert tool.judge(wrong).shapes is None
