"""IA-726, several selections of one match in Mi parlay, without a database: what each pays in the parlay when it is settled, what a house pays for the whole, and how two are sold as one."""

from __future__ import annotations

import math
from decimal import Decimal
from typing import Any

import pytest

from fbi.api.services.houses import whole
from fbi.parlays.together import Thing, together
from fbi.picks.parlays.pair import sold_as
from fbi.picks.product_settlement import one_bet, parlay_outcome

D = Decimal


def group(legs: list[int], odds: str, each: list[str], **also: Any) -> dict[str, Any]:
    """What ``create_parlay`` keeps with each leg of a match: together they pay ``odds``, and their prices are ``each``."""
    return {"legs": legs, "odds": odds, "factor": str(D(odds) / math.prod((D(o) for o in each), start=D(1))), **also}


def settled(legs: list[tuple[str, str | None]], together_of: list[dict[str, Any] | None]) -> tuple[str, Decimal | None] | None:
    return parlay_outcome(one_bet([(s, None if o is None else D(o)) for s, o in legs], together_of))


def test_two_of_a_match_that_come_in_pay_what_the_two_pay_together_and_not_their_odds_multiplied() -> None:
    both = group([1, 2], "2.45", ["1.80", "1.70"])
    assert settled([("WIN", "1.80"), ("WIN", "1.70")], [both, both]) == ("WON", D("1.4500")), "1.80 x 1.70 would be 3.06"
    assert settled([("WIN", "1.80"), ("WIN", "1.70"), ("WIN", "2.00")], [both, both, None]) == ("WON", D("3.9000"))
    assert settled([("WIN", "1.80"), ("LOSS", "1.70"), ("WIN", "2.00")], [both, both, None]) == ("LOST", D(-1))
    assert settled([("WIN", "1.80"), ("PENDING", "1.70")], [both, both]) is None


def test_one_of_the_two_given_back_leaves_the_other_with_its_own_price() -> None:
    both = group([1, 2], "2.45", ["1.80", "1.70"])
    for back in ("VOID", "PUSH"):
        assert settled([("WIN", "1.80"), (back, "1.70")], [both, both]) == ("PARTIAL_VOID", D("0.8000"))
        assert settled([(back, "1.80"), ("WIN", "1.70")], [both, both]) == ("PARTIAL_VOID", D("0.7000"))
        assert settled([(back, "1.80"), (back, "1.70")], [both, both]) == ("VOID", D(0))


def test_of_three_with_one_given_back_the_two_that_stay_go_on_being_one_bet() -> None:
    """The correction of three is x0.64: of the two that stay, its square root."""
    three = group([1, 2, 3], "5.12", ["2", "2", "2"])
    assert settled([("WIN", "2")] * 3, [three] * 3) == ("WON", D("4.1200"))
    assert settled([("WIN", "2"), ("WIN", "2"), ("PUSH", "2")], [three] * 3) == ("PARTIAL_VOID", D("2.2000")), "4 x 0.8 - 1"
    assert settled([("PUSH", "2"), ("WIN", "2"), ("WIN", "2")], [three] * 3) == ("PARTIAL_VOID", D("2.2000")), "whichever it is"


def test_a_parlay_of_matches_apart_or_without_every_price_is_left_as_it_was() -> None:
    legs: list[tuple[str, Decimal | None]] = [("WIN", D("1.80")), ("WIN", D("1.70"))]
    assert one_bet(legs, None) == one_bet(legs, [None, None]) == one_bet(legs, []) == legs
    unpriced: dict[str, Any] = {"legs": [1, 2], "odds": None, "factor": None}
    half: list[tuple[str, Decimal | None]] = [("WIN", D("1.80")), ("WIN", None)]
    assert one_bet(half, [unpriced, unpriced]) == half
    assert parlay_outcome(one_bet(half, [unpriced, unpriced])) == ("WON", None), "the profit is not guessed"


def test_what_a_house_pays_for_the_whole_is_its_own_prices_corrected() -> None:
    of_one = {"legs": [1, 3], "p": "0.45", "multiplied_p": "0.30"}
    assert whole([D("1.80"), D("2.00"), D("1.70")], [of_one]) == D("4.08"), "1.80 x 1.70 x 0.30/0.45 = 2.04, and 2.00 of the other match"
    assert whole([D("1.80"), D("2.00"), None], [of_one]) is None, "it has not every leg"
    assert whole([D("1.80"), D("2.00")], []) is None, "one of each match: the page multiplies"
    assert whole([D("1.80"), D("1.10")], [{"legs": [1, 2], "p": "0.55", "multiplied_p": "0.45"}]) == D("1.80"), "never less than the best of them alone"


@pytest.mark.parametrize(("a", "b", "sold"), [
    (("1X2", "Home", D(0)), ("OU", "Over", D("2.5")), ("result_and_total", "Home/Over", D("2.5"))),
    (("OU", "Under", D("3.5")), ("1X2", "Away", D(0)), ("result_and_total", "Away/Under", D("3.5"))),
    (("BTTS", "Yes", D(0)), ("1X2", "Draw", D(0)), ("result_and_btts", "Draw/Yes", D(0))),
    (("BTTS", "No", D(0)), ("OU", "Over", D("1.5")), ("total_and_btts", "Over/No", D("1.5"))),
    (("DC", "1X", D(0)), ("OU", "Over", D("1.5")), None),
])
def test_two_selections_are_asked_for_as_the_houses_sell_them(a: tuple[str, str, Decimal], b: tuple[str, str, Decimal], sold: tuple[str, str, Decimal] | None) -> None:
    assert sold_as(a, b) == sold_as(b, a) == sold


def test_a_market_nobody_can_count_is_said_to_be_so_wherever_it_is() -> None:
    known, unknown = Thing("1X2", "Home", D(0), 0.5), Thing("no_such_market.FT.match", "Yes", D(0), 0.5)
    assert together([known, unknown], None).problem == together([unknown, known], None).problem == "sin_medir"
    assert together([known, unknown], None).between == together([unknown, known], None).between == (0, 1)
