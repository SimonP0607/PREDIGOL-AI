"""IA-726: several things of one match at once (``fbi.parlays.together``), and the combination that reaches some odds losing least (``fbi.parlays.fit``). Pure."""

from __future__ import annotations

import itertools
import json
import math
import random
from datetime import UTC, datetime
from decimal import Decimal

import numpy as np
import pytest

from fbi.api.services import reader_lines as service
from fbi.market import reader_lines as rl
from fbi.parlays import fit as fitting
from fbi.parlays import together as things
from fbi.parlays.fit import Option, fit
from fbi.parlays.together import Thing, factor, goals_of, pays, together

RESULT, OVER = (0.62, 0.21, 0.17), 0.64


def thing(market: str, selection: str, line: float | str, page: float) -> Thing:
    return Thing(market, selection, Decimal(str(line)), page)


WIN, DRAW, LOSE = thing("1X2", "Home", 0, 0.62), thing("1X2", "Draw", 0, 0.21), thing("1X2", "Away", 0, 0.17)
MORE, LESS = thing("OU", "Over", 2.5, 0.64), thing("OU", "Under", 2.5, 0.36)
CORNERS = thing("corners_over_under.FT.match", "Over", 8.5, 0.66)


@pytest.fixture(scope="module")
def account() -> things.Goals:
    found = goals_of(RESULT, OVER)
    assert found is not None
    return found


def test_the_account_of_the_goals_is_the_one_the_page_reads_its_lines_from(account: things.Goals) -> None:
    """The same distribution, number by number: what is said of two things together can never part from what the page says of each."""
    now = datetime(2027, 1, 2, tzinfo=UTC)
    stated = {("1X2", s, rl.line_of(0)): (p, now) for s, p in zip(("Home", "Draw", "Away"), RESULT, strict=True)}
    stated |= {("OU", "Over", rl.line_of("2.5")): (OVER, now), ("OU", "Under", rl.line_of("2.5")): (1 - OVER, now)}
    whole = service.whole_match(stated, home_by=rl.load().home_by)
    assert whole is not None and np.array_equal(whole.goals.score.p, account.matrix.p)
    said = account.matrix.p
    i, j = np.indices(said.shape)
    assert [round(float(said[m].sum()), 6) for m in (i > j, i == j, i < j, i + j > 2)] == [*RESULT, OVER]


def test_two_things_that_share_the_goals_are_counted_on_them_and_not_multiplied(account: things.Goals) -> None:
    both = together((WIN, MORE), account)
    assert both.p == pytest.approx(0.4527, abs=5e-4) and both.multiplied == pytest.approx(0.62 * 0.64) and both.lift == pytest.approx(1.141, abs=2e-3)
    tight = together((WIN, LESS), account)
    assert both.p + tight.p == pytest.approx(0.62), "of every win, some have three goals or more and the rest have not"  # type: ignore[operator]
    scored = together((MORE, thing("BTTS", "Yes", 0, 0.57)), account)
    assert scored.lift is not None and scored.lift > 1.3, "multiplying would say a third less of it"
    assert together((WIN, MORE, thing("BTTS", "Yes", 0, 0.57)), account).p < both.p  # type: ignore[operator]
    assert together((WIN,), account).p == 0.62 and together((CORNERS,), None).p == 0.66


def test_what_cannot_come_in_at_once_or_is_the_same_bet_twice_is_said_and_given_no_figure(account: things.Goals) -> None:
    assert (together((WIN, LOSE), account).problem, together((MORE, LESS), account).problem) == ("contradictorias", "contradictorias")
    assert together((WIN, thing("DC", "X2", 0, 0.38)), account).problem == "contradictorias"
    twice = together((MORE, WIN, thing("DC", "1X", 0, 0.83)), account)
    assert (twice.problem, twice.between, twice.p) == ("repetida", (1, 2), None), "who wins does not lose: the second only costs its margin"
    assert together((thing("OU", "Over", 3.5, 0.41), thing("OU", "Over", 2.5, 0.64)), account).problem == "repetida"
    never = (thing("OU", "Under", 1.5, 0.15), thing("BTTS", "Yes", 0, 0.57))
    assert together(never, account).problem == "contradictorias"
    assert together((WIN, MORE), None).problem == "sin_goles"


def test_two_by_two_they_could_and_the_three_at_once_cannot(account: things.Goals) -> None:
    """The home side by two, both score, and three goals at most: 2-0 has no goal of the away side, 3-1 has four."""
    of = (thing("AH", "Home", -1.5, 0.38), thing("BTTS", "Yes", 0, 0.57), thing("OU", "Under", 3.5, 0.62))
    assert all(together(two, account).problem is None for two in itertools.combinations(of, 2))
    assert together(of, account).problem == "contradictorias"


def test_a_line_that_gives_the_stake_back_is_left_out_of_the_count_both_ways(account: things.Goals) -> None:
    whole = together((thing("AH", "Home", -1, 0.55), MORE), account)
    p = account.matrix.p
    i, j = np.indices(p.shape)
    decided = i - j != 1
    assert whole.p == pytest.approx(float(p[(i - j > 1) & (i + j > 2)].sum() / p[decided].sum()))


def test_the_halves_are_counted_on_the_same_goals(account: things.Goals) -> None:
    early = thing("goals_over_under.1H.match", "Over", 0.5, 0.76)
    found = together((MORE, early), account)
    assert found.p is not None and found.lift is not None and found.lift > 1.1 and found.p < min(0.64, 0.76)


def test_corners_and_cards_use_what_was_measured_and_two_of_one_count_are_not_put_together(account: things.Goals) -> None:
    near = together((WIN, CORNERS), account)
    assert near.p == pytest.approx(0.62 * 0.66 * (factor(WIN, CORNERS) or 1)) and near.measured
    assert together((CORNERS, thing("corners_over_under.FT.home", "Over", 4.5, 0.6)), account).problem == "sin_medir"
    other = together((WIN, thing("corners_over_under.FT.home", "Over", 4.5, 0.6)), account)
    assert other.problem is None and not other.measured and other.p == pytest.approx(0.62 * 0.6), "nobody measured it: it counts as if they did not touch, and says so"
    assert together((WIN, thing("no_such_market.FT.match", "Over", 1.5, 0.5)), account).problem == "sin_medir"


def test_only_a_dependence_whose_interval_leaves_no_doubt_is_used() -> None:
    kept = json.loads(things.FILE.read_text(encoding="utf-8"))
    doubtful = [(a, b, c) for a, b, *cells in kept["pairs"] for c in cells if c[1] <= 1 <= c[2]]
    sure = [(a, b, c) for a, b, *cells in kept["pairs"] for c in cells if not c[1] <= 1 <= c[2]]
    assert doubtful and sure and len(kept["pairs"]) == 96 and all(c[1] <= c[0] <= c[2] for _, _, c in [*doubtful, *sure])
    assert all((a.split(".")[0], b.split(".")[0]) in {("goals", "corners"), ("goals", "cards"), ("corners", "cards")} or a.split(".")[0] != b.split(".")[0] for a, b, _ in sure)
    for first in (MORE, LESS, WIN, LOSE):
        for second in (CORNERS, thing("cards_over_under.FT.match", "Over", 4.5, 0.5)):
            assert factor(first, second) == factor(second, first), "the order says nothing"


def test_what_a_house_pays_for_two_is_its_prices_corrected_by_how_they_go_together(account: things.Goals) -> None:
    odds = [Decimal("1.55"), Decimal("1.50")]
    assert pays(odds, together((WIN, MORE), account)) == Decimal("2.04"), "2.33 multiplied: it pays less for two things that come in together"
    assert pays(odds, together((WIN, thing("OU", "Under", 2.5, 0.36)), account)) > Decimal("2.33")  # type: ignore[operator]
    assert pays(odds, together((WIN, LOSE), account)) is None
    hand = together((thing("DC", "1X", 0, 0.83), thing("OU", "Over", 0.5, 0.97)), account)
    assert pays([Decimal("1.17"), Decimal("1.01")], hand) >= Decimal("1.17"), "never less than the best of them alone"  # type: ignore[operator]


# ── the combination ────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

def by_hand(groups: list[list[Option]], low: float, high: float, least: int, most: int) -> float | None:
    """Every combination, one by one: what the best of them leaves."""
    best = None
    for chosen in itertools.product(*[[None, *g] for g in groups]):
        of = [x for x in chosen if x is not None]
        if least <= sum(x.legs for x in of) <= most and low <= math.prod(x.odds for x in of) <= high:
            worth = sum(min(math.log(x.keeps), 0) - x.liked / 100 for x in of)
            best = worth if best is None or worth > best else best
    return best


def test_it_is_the_best_of_every_combination() -> None:
    rng = random.Random(726)
    for _ in range(60):
        groups = [[Option(round(rng.uniform(1.15, 3.2), 2), rng.uniform(0.9, 1.03), rng.choice((1, 1, 2)), rng.choice((0, 0.5, 1))) for _ in range(rng.randint(1, 3))] for _ in range(6)]
        low = rng.choice((2.0, 4.5, 9.0))
        want, got = by_hand(groups, low, low * 1.3, 2, 4), fit(groups, low=low, high=low * 1.3, least=2, most=4)
        if want is None or got is None:
            assert want is None or got is None
            assert got is None
            continue
        of = [groups[g][i] for g, i in got.picks]
        assert low - 1e-9 <= got.odds <= low * 1.3 + 1e-9 and 2 <= got.legs <= 4 and len({g for g, _ in got.picks}) == len(of)
        assert got.odds == pytest.approx(math.prod(x.odds for x in of)) and got.keeps == pytest.approx(math.prod(x.keeps for x in of)) and got.legs == sum(x.legs for x in of)
        worth = sum(min(math.log(x.keeps), 0) - x.liked / 100 for x in of)
        assert worth >= want - 0.03, "a hundredth of the odds is what it may miss by, at the edges of what was asked"


def test_nothing_that_seems_to_pay_more_than_its_worth_is_looked_for() -> None:
    bargain, fair = Option(2.0, 1.15), Option(2.0, 1.0, liked=0)
    got = fit([[bargain], [Option(2.5, 0.99)], [fair]], low=3.9, high=5.1, least=2, most=2)
    assert got is not None and fitting.CAP == 0.0 and {g for g, _ in got.picks} == {0, 2}
    worse = fit([[Option(2.0, 1.15, liked=3)], [Option(2.5, 0.96)], [fair]], low=3.9, high=5.1, least=2, most=2)
    assert worse is not None and {g for g, _ in worse.picks} == {0, 2}


def test_what_cannot_be_reached_is_none_and_what_makes_no_sense_is_refused() -> None:
    assert fit([[Option(1.5, 0.97)], [Option(1.5, 0.97)]], low=5, high=6) is None
    assert fit([], low=2, high=3) is None and fit([[Option(1.0, 1.0)], [Option(0.5, 0.2)]], low=2, high=3) is None
    for low, high, least, most in ((1.0, 2.0, 2, 4), (3.0, 2.0, 2, 4), (2.0, 3.0, 5, 4), (2.0, 3.0, 0, 4)):
        with pytest.raises(ValueError, match="a total above 1"):
            fit([], low=low, high=high, least=least, most=most)
