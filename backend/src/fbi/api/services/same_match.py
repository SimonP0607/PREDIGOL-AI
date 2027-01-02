"""Several selections of one match in Mi parlay (IA-726; the owner, 2 January 2027: «uno puede combinar cuantas selecciones uno quiera de un partido en especial… y hay que entender bien esa fórmula
matemática para ver si se están dando correctamente el resultado o la multiplicación»).

They are one bet and not several. How likely: counted on the one account of the goals the page of the match is written from, with what was measured for its corners and its cards
(``fbi.parlays.together``); multiplying is up to thirteen points wrong. What it pays: the price a house asks for the two together where one sells them as one bet, and otherwise about what it would be,
out of the price of each and of how they go together - and it is said to be about that.

Read only. ``judge`` is what ``fbi.api.services.market_probs.parlay_policy`` gives Mi parlay (``fbi.userdata.records.MarketPolicy``)."""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from typing import Final

from fbi.api.repositories import Conn
from fbi.market import in_force
from fbi.market.core_now import best_now
from fbi.parlays.together import Goals, Thing, goals_of, pays, together
from fbi.picks.parlays.pair import prices_of, sold_as
from fbi.userdata.records import Beside, LegIn, SameMatch

ZERO: Final = Decimal(0)
ABOVE: Final = Decimal("1.25")
"""A house that asks for the two together this much more than its prices and the page say is not believed: one stale or mistaken quote, as with a selection alone
(``fbi.userdata.records.OUTLIER_EDGE``)."""
PROBLEMS: Final = {"contradictorias": "contradictory", "repetida": "repeated", "sin_medir": "unmeasured", "sin_goles": "unmeasured"}


ASKED: Final = (("1X2", "Home", ZERO), ("1X2", "Draw", ZERO), ("1X2", "Away", ZERO), ("OU", "Over", Decimal("2.5")))
"""What the goals of a match are counted from: who wins it, and whether there are three or more."""


def account(conn: Conn, fixture_id: int, told: Beside) -> Goals | None:
    """The goals of a match by the figures its page writes; by the houses' without their margin where it writes none, as with a selection alone; None without either."""
    figures = [told(market, selection, line, None) for market, selection, line in ASKED]
    if None in figures:
        prices = best_now(conn, [(fixture_id, "1X2"), (fixture_id, "OU")])
        figures = [None if (now_ := prices.get((fixture_id, *key))) is None or now_.p_fair is None else float(now_.p_fair) for key in ASKED]
    home, draw, away, over = figures
    return None if home is None or draw is None or away is None or over is None else goals_of((home, draw, away), over)


def asked_by_a_house(conn: Conn, fixture_id: int, legs: Sequence[LegIn], about: Decimal) -> tuple[Decimal, str] | None:
    """The best price a house asks for exactly these, where one sells them as one bet. ``about``: what they would pay by the price of each."""
    if len(legs) != 2:
        return None
    key = sold_as(*((leg.market_key, leg.selection, leg.line) for leg in legs))
    book = None if key is None else in_force.book(conn, fixture_id, shown=True)
    if key is None or book is None:
        return None
    quotes = in_force.unify(book.quotes)
    paid = {h: o for h, o in prices_of(quotes).get(key, {}).items() if o <= about * ABOVE}
    if not paid:
        return None
    house = min(paid, key=lambda h: (-paid[h], h))
    return paid[house], next(q.bookmaker for q in quotes if q.bookmaker_id == house)


def judge(conn: Conn, fixture_id: int, told: Beside, legs: Sequence[LegIn], figures: Sequence[float | None], odds: Sequence[Decimal | None]) -> SameMatch:
    """What several selections of a match are as one bet, or which two cannot be in it."""
    missing = next((i for i, p in enumerate(figures) if p is None), None)
    if missing is not None:
        return SameMatch("unmeasured", (0, missing) if missing else (0, 1))
    found = together([Thing(leg.market_key, leg.selection, leg.line, p) for leg, p in zip(legs, figures, strict=True) if p is not None], account(conn, fixture_id, told))
    if found.problem is not None:
        return SameMatch(PROBLEMS[found.problem], found.between or (0, 1))
    priced = [o for o in odds if o is not None]
    price = pays(priced, found) if len(priced) == len(odds) else None
    sold = None if price is None else asked_by_a_house(conn, fixture_id, legs, price)
    return SameMatch(p=found.p, multiplied=found.multiplied, odds=price if sold is None else sold[0], sold_by=None if sold is None else sold[1], measured=found.measured)


__all__ = ["account", "asked_by_a_house", "judge"]
