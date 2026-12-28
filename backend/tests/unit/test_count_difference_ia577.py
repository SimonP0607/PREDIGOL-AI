"""The difference between the corners, or the cards, of the two sides (sixth axis, IA-577 and IA-629, ``fbi.market.count_difference``). Pure: no database.

What is held here: however much the two counts go together, each side's stays exactly as the family states it; who takes more and the handicaps are
one account of that difference; the measurement finds its two numbers in the matches played and judges them on the ones it had not seen; and the
product says what the tool measured."""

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


class Shut(Open):
    """Every line but who takes more corners."""

    def allows(self, unit: str, line: Decimal) -> bool:
        return unit != "CORNERS_1X2"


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


def test_a_line_the_owner_signed_keeps_who_takes_more() -> None:
    apart, more = cd.apart_and_together(poisson(np.array([5.6, 3.0])), poisson(np.array([4.1, 6.2])))
    told = (np.array([0.58, 0.21]), np.array([0.12, 0.13]), np.array([0.30, 0.66]))
    margin = cd.as_told(cd.told(apart, more, -0.6), *told)
    assert [x.tolist() for x in cd.result(margin)] == [pytest.approx(x.tolist()) for x in told] and margin.sum(axis=1) == pytest.approx([1.0, 1.0])
    with pytest.raises(ValueError, match="different sizes"):
        cd.apart_and_together(poisson(np.array([5.6])), poisson(np.array([4.1]), 30))


def test_the_same_count_of_both_is_as_much_likelier_as_it_is_said() -> None:
    apart, more = cd.apart_and_together(poisson(np.array([2.3, 1.1])), poisson(np.array([2.6, 1.9])))
    plain, level = cd.told(apart, more, 0.8), cd.told(apart, more, np.array([0.8, 0.8]), np.array([-0.1, 0.4]))
    assert plain == pytest.approx(apart + 0.8 * more) and level.sum(axis=1) == pytest.approx([1.0, 1.0])
    (home, draw, away), (h, d, a) = cd.result(plain), cd.result(level)
    assert d[0] < draw[0] and d[1] > draw[1] and h / a == pytest.approx(home / away), "what the draw loses or takes is shared as the two sides stand"
    assert d / (1 - d) == pytest.approx(draw / (1 - draw) * np.exp([-0.1, 0.4]))


def test_the_measurement_finds_the_two_numbers_and_judges_them_on_the_other_part() -> None:
    n, planted = 6000, (-0.7, 0.3)
    home, away = poisson(RNG.uniform(3.5, 7.0, n)), poisson(RNG.uniform(3.0, 6.0, n))
    apart, more = cd.apart_and_together(home, away)
    truth, level = cd.told(apart, more, *planted), apart.shape[1] // 2
    margin = np.array([float(RNG.choice(truth.shape[1], p=p) - level) for p in truth])
    found = tool.Difference(home, away, margin, RNG.uniform(0, 365, n))
    learnt = found.learn()
    for x in (learnt.every, *learnt.halves):
        assert x == pytest.approx(planted, abs=0.3)
    assert learnt.gain > 2 * learnt.error > 0
    first, second = learnt.of(np.array([True, False]))
    assert ((first[0], second[0]), (first[1], second[1])) == learnt.halves, "each part is judged with what the other taught"
    lines = {(r["unit"], r["line"]): r for r in tool.rows_of_a_difference("CORNERS", found, learnt)}
    assert len(lines) == 2 + 35 + 12 and sum(r["passes"] for r in lines.values()) >= 42, "said as they were made, nearly every one passes"
    assert lines[("CORNERS_1X2", 0.0)]["passes"] and lines[("CORNERS_DC", 0.0)]["passes"]
    alone = tool.Together((0.0, 0.0), ((0.0, 0.0), (0.0, 0.0)), 0.0, 0.0)
    apart_only = {(r["unit"], r["line"]): r for r in tool.rows_of_a_difference("CORNERS", found, alone)}
    assert sum(r["passes"] for r in apart_only.values()) < sum(r["passes"] for r in lines.values()), "taken apart, the wide ones do not"
    assert {r["unit"] for r in tool.rows_of_a_difference("YELLOW", found, learnt)} == {"YELLOW_1X2", "YELLOW_DC"}, "no house asks a handicap of the yellow ones"


def test_the_product_says_what_the_tool_measured() -> None:
    match = prediction(5.4, 4.6, Dispersion(0.09, 0.10, 0.02))
    counts = sets_of(rows.count_markets(match, prefix="CORNERS", total_lines=[x + 0.5 for x in range(4, 16)], side_lines=[x + 0.5 for x in range(1, 10)],
                                        available=frozenset({"CORNERS_OU", "CORNERS_OU_HOME", "CORNERS_OU_AWAY", "CORNERS_1X2"})))
    size = max(match.pmf_home.size, match.pmf_away.size)
    home, away = (np.pad(x, (0, size - x.size))[None, :] for x in (match.pmf_home, match.pmf_away))
    margin = cd.told(*cd.apart_and_together(home, away), -0.6, 0.1)
    r = reader(gate=Open(together={"CORNERS": -0.6}, level={"CORNERS": 0.1}), level_sets=counts)
    assert [said(r, "CORNERS_1X2", s) for s in ("Home", "Draw", "Away")] == pytest.approx([float(p[0]) for p in cd.result(margin)], abs=1e-3), "who takes more, off the difference"
    assert said(r, "CORNERS_DC", "1X") == pytest.approx((said(r, "CORNERS_1X2", "Home") or 0) + (said(r, "CORNERS_1X2", "Draw") or 0))
    past = {line: float(margin[0][margin.shape[1] // 2 + int(line + 0.5):].sum()) for line in (-2.5, -0.5, 1.5, 3.5)}
    for line, p in past.items():
        assert said(r, "CORNERS_AH", "Home", str(-line)) == pytest.approx(p, abs=1e-3)
    assert said(r, "CORNERS_AH", "Home", "-0.5") == pytest.approx(said(r, "CORNERS_1X2", "Home")), "half a corner is still who takes more"
    alone = reader(level_sets=counts)
    assert (said(r, "CORNERS_AH", "Home", "-4.5") or 0) > (said(alone, "CORNERS_AH", "Home", "-4.5") or 1), "a wide win is likelier than when each goes its own way"
    shut = reader(gate=Shut(together={"CORNERS": -0.6}), level_sets=counts)
    assert said(shut, "CORNERS_1X2", "Home") is None and said(shut, "CORNERS_AH", "Home", "-1.5") is None, "who takes more did not pass: neither it nor what hangs from it"


def test_the_file_carries_two_numbers_per_count_with_what_each_part_taught() -> None:
    import json

    body, gate = json.loads(rl.FILE.read_text(encoding="utf-8")), rl.load()
    assert set(body["together"]) == {"CORNERS", "CARDS", "YELLOW"} == set(body["together_parts"]) == set(body["level"])
    assert (gate.together, gate.level) == (body["together"], body["level"])
    for count, t in body["together"].items():
        (early, a), (late, b) = body["together_parts"][count]
        assert -1 <= t <= 1 and min(early, late) - 0.05 <= t <= max(early, late) + 0.05, count
        assert min(a, b) - 0.02 <= body["level"][count] <= max(a, b) + 0.02 and abs(body["level"][count]) < 0.2, count
    assert body["together"]["CORNERS"] < 0 < body["together"]["CARDS"], "who dominates takes the corners the other does not; a rough match has cards for both"
    assert all(gate.allows(f"{count}_1X2", D(0)) and gate.allows(f"{count}_DC", D(0)) for count in body["together"]), "who takes more of each is told (IA-629)"
