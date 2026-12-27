"""The difference between the corners, or the cards, of the two sides (sixth axis, IA-577, ``fbi.market.count_difference``). Pure: no database.

What is held here: however much the two counts go together, each side's stays exactly as the family states it; who takes more is what a reader is
told; the measurement finds the number in the matches played and judges it on the ones it had not seen; and the product says what the tool measured."""

from __future__ import annotations

from decimal import Decimal

import numpy as np
import pytest
from numpy.typing import NDArray
from scripts import ia_reader_lines as tool

from fbi.families import rows
from fbi.families.fit import Dispersion, prediction
from fbi.market import count_difference as cd
from fbi.market import reader_lines as rl
from tests.unit.test_reader_lines_ia571 import Open, reader, said, sets_of

Array = NDArray[np.float64]
RNG = np.random.default_rng(577)
D = Decimal


def poisson(mean: Array, size: int = 40) -> Array:
    """The distribution of a count of each mean, one per row."""
    out = np.empty((mean.size, size))
    out[:, 0] = np.exp(-mean)
    for k in range(1, size):
        out[:, k] = out[:, k - 1] * mean / k
    return out / out.sum(axis=1, keepdims=True)


def pair(home: Array, away: Array, t: float) -> Array:
    """The joint distribution by hand: P(i, j) = h(i) a(j) (1 + t u(i) v(j))."""
    u, v = 2 * np.cumsum(home) - home - 1, 2 * np.cumsum(away) - away - 1
    return np.outer(home, away) * (1 + t * np.outer(u, v))


@pytest.mark.parametrize("t", [-1.0, -0.6, 0.0, 0.9, 1.0])
def test_each_side_stays_as_it_was_stated_however_much_the_two_go_together(t: float) -> None:
    home, away = poisson(np.array([5.6])), poisson(np.array([4.1]))
    joint = pair(home[0], away[0], t)
    assert (joint >= -1e-15).all() and joint.sum() == pytest.approx(1.0)
    assert joint.sum(axis=1) == pytest.approx(home[0], abs=1e-12) and joint.sum(axis=0) == pytest.approx(away[0], abs=1e-12)
    i, j = np.indices(joint.shape)
    by_hand = np.bincount((i - j + home.shape[1] - 1).ravel(), weights=joint.ravel())
    apart, more = cd.apart_and_together(home, away)
    assert (apart + t * more)[0] == pytest.approx(by_hand, abs=1e-12) and more.sum() == pytest.approx(0.0, abs=1e-12)
    spread = float(((np.arange(by_hand.size) - home.shape[1] + 1 - 1.5) ** 2 * by_hand).sum())
    assert spread == pytest.approx(9.7) if t == 0 else (spread > 9.7) == (t < 0), "one side's corners are the ones the other does not take: they end further apart"


def test_who_takes_more_is_what_the_reader_is_told() -> None:
    apart, more = cd.apart_and_together(poisson(np.array([5.6, 3.0])), poisson(np.array([4.1, 6.2])))
    told = (np.array([0.58, 0.21]), np.array([0.12, 0.13]), np.array([0.30, 0.66]))
    margin = cd.as_told(apart - 0.6 * more, *told)
    level = margin.shape[1] // 2
    assert margin[:, level + 1:].sum(axis=1) == pytest.approx(told[0]) and margin[:, level] == pytest.approx(told[1])
    assert margin[:, :level].sum(axis=1) == pytest.approx(told[2]) and margin.sum(axis=1) == pytest.approx([1.0, 1.0])
    with pytest.raises(ValueError, match="different sizes"):
        cd.apart_and_together(poisson(np.array([5.6])), poisson(np.array([4.1]), 30))


def test_the_measurement_finds_how_much_they_go_together_and_judges_it_on_the_other_part() -> None:
    n, planted = 6000, -0.7
    home, away = poisson(RNG.uniform(3.5, 7.0, n)), poisson(RNG.uniform(3.0, 6.0, n))
    margin = np.empty(n)
    for k in range(n):
        at = int(RNG.choice(home.shape[1] ** 2, p=np.maximum(pair(home[k], away[k], planted), 0.0).ravel()))
        margin[k] = at // home.shape[1] - at % home.shape[1]
    apart, more = cd.apart_and_together(home, away)
    truth, level = apart + planted * more, apart.shape[1] // 2
    told = {"Home": truth[:, level + 1:].sum(axis=1), "Draw": truth[:, level], "Away": truth[:, :level].sum(axis=1)}
    market = tool.Market("CORNERS_1X2", RNG.uniform(0, 365, n), *tool.outcome(told, np.sign(margin)), False)
    found = tool.Difference(home, away, margin, tool.judge(market, shape=False))
    learnt = found.learn()
    assert learnt.every == pytest.approx(planted, abs=0.2) and all(x == pytest.approx(planted, abs=0.3) for x in learnt.halves)
    assert learnt.gain > 2 * learnt.error > 0 and set(learnt.of(np.array([True, False]))) == set(learnt.halves)
    lines = {(r["unit"], r["line"]): r for r in tool.rows_of_a_difference("CORNERS", found, learnt)}
    assert len(lines) == 35 + 12 and sum(r["passes"] for r in lines.values()) >= 40, "said as they were made, nearly every handicap passes"
    apart_only = {(r["unit"], r["line"]): r for r in tool.rows_of_a_difference("CORNERS", found, tool.Together(0.0, (0.0, 0.0), 0.0, 0.0))}
    assert sum(r["passes"] for r in apart_only.values()) < sum(r["passes"] for r in lines.values()), "taken apart, the wide ones do not"


def test_the_product_says_what_the_tool_measured() -> None:
    match = prediction(5.4, 4.6, Dispersion(0.09, 0.10, 0.02))
    counts = sets_of(rows.count_markets(match, prefix="CORNERS", total_lines=[x + 0.5 for x in range(4, 16)], side_lines=[x + 0.5 for x in range(1, 10)],
                                        available=frozenset({"CORNERS_OU", "CORNERS_OU_HOME", "CORNERS_OU_AWAY", "CORNERS_1X2"})))
    size = max(match.pmf_home.size, match.pmf_away.size)
    home, away = (np.pad(x, (0, size - x.size))[None, :] for x in (match.pmf_home, match.pmf_away))
    apart, more = cd.apart_and_together(home, away)
    r = reader(gate=Open(together={"CORNERS": -0.6}), level_sets=counts)
    result = [np.array([said(r, "CORNERS_1X2", s) or 0.0]) for s in ("Home", "Draw", "Away")]
    margin = cd.as_told(apart - 0.6 * more, *result)[0]
    past = {line: float(margin[margin.size // 2 + int(line + 0.5):].sum()) for line in (-2.5, -0.5, 1.5, 3.5)}
    for line, p in past.items():
        assert said(r, "CORNERS_AH", "Home", str(-line)) == pytest.approx(p, abs=1e-3)
    assert said(r, "CORNERS_AH", "Home", "-0.5") == pytest.approx(said(r, "CORNERS_1X2", "Home")), "half a corner is still who takes more"
    alone = reader(level_sets=counts)
    assert (said(r, "CORNERS_AH", "Home", "-4.5") or 0) > (said(alone, "CORNERS_AH", "Home", "-4.5") or 1), "a wide win is likelier than when each goes its own way"


def test_the_file_carries_one_number_per_count_with_what_each_part_taught() -> None:
    import json

    body = json.loads(rl.FILE.read_text(encoding="utf-8"))
    assert set(body["together"]) == {"CORNERS", "CARDS"} == set(body["together_parts"]) and rl.load().together == body["together"]
    for count, t in body["together"].items():
        early, late = body["together_parts"][count]
        assert -1 <= t <= 1 and min(early, late) - 0.05 <= t <= max(early, late) + 0.05, count
    assert body["together"]["CORNERS"] < 0 < body["together"]["CARDS"], "who dominates takes the corners the other does not; a rough match has cards for both"
