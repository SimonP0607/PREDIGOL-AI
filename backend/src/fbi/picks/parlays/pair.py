"""Two ideas of one match, where houses sell them as one bet (IA-726; the owner: «que hay más de 2.5 goles en el partido y gana, ejemplo, el local… no hay ningún problema con ello»).

Their chance is counted on the one account of the goals of the page, never multiplied; and the price is the one a house really asks for the two together, which is not the product of its
prices either («gana uno y más de 2,5» pays 0.88 of it). A house charges more for a pair than for its two halves: what it has to leave is in ``rules.SIZES``.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Final

from fbi.api.repositories import Conn
from fbi.market import in_force
from fbi.odds.quote_current import CurrentQuote
from fbi.parlays.together import Thing, together
from fbi.picks.ideas.catalogue import BY_NAME
from fbi.picks.parlays import rules
from fbi.picks.parlays.pool import Match, Offer, goals
from fbi.picks.parlays.rules import Size

ZERO: Final = Decimal(0)
WITH_GOALS: Final[Mapping[str, str]] = {"OU": "result_and_total", "BTTS": "result_and_btts"}
"""The market a house sells a result with, by what it goes with (``fbi.odds.quote_taxonomy``)."""
Sold = tuple[str, str, Decimal]
"""(kind of market, «Home/Over», line)."""


@dataclass(frozen=True, slots=True)
class Pair:
    match: Match
    first: Offer
    second: Offer
    house: int
    odds: Decimal
    """What the house pays for the two."""
    page: float
    houses: float
    books: int
    apart: Decimal | None = None
    """What multiplying its own two prices gives."""

    @property
    def keeps(self) -> float:
        return float(self.odds) * self.houses


def sold_as(result: Offer, other: Offer) -> Sold:
    return WITH_GOALS[other.market], f"{result.selection}/{other.selection}", other.line if other.market == "OU" else ZERO


def twos(m: Match) -> list[tuple[Offer, Offer]]:
    """A result and something of the goals, each an idea of its own."""
    said = m.said()
    results = [o for o in said if o.market == "1X2"]
    others = [o for o in said if o.market in WITH_GOALS and o.idea is not None and BY_NAME[o.idea].family == "goles"]
    return [(a, b) for a in results for b in others]


def prices_of(quotes: Iterable[CurrentQuote]) -> dict[Sold, dict[int, Decimal]]:
    out: dict[Sold, dict[int, Decimal]] = {}
    for q in quotes:
        if q.kind in WITH_GOALS.values() and q.period == "FT" and q.subject == "match":
            out.setdefault((q.kind, q.selection, q.line), {})[q.bookmaker_id] = Decimal(q.odds)
    return out


def pairs(m: Match, sold: Mapping[Sold, Mapping[int, Decimal]]) -> list[Pair]:
    """What the houses ask for each two ideas of a match, each at the one that pays most."""
    account, fair = goals(m.account), goals(m.fair)
    found: list[Pair] = []
    for a, b in twos(m):
        paid = sold.get(sold_as(a, b), {})
        page = together((a.thing, b.thing), account)
        houses = together((Thing(*a.ref, a.houses), Thing(*b.ref, b.houses)), fair)
        if page.p is None or houses.p is None or len(paid) < rules.MIN_HOUSES:
            continue
        taken = {h: o for h, o in paid.items() if o > 1 and float(o) * houses.p - 1 <= rules.MAX_OVER_HOUSES}
        if not taken:
            continue
        house = min(taken, key=lambda h: (-taken[h], h))
        apart = a.paid[house] * b.paid[house] if house in a.paid and house in b.paid else None
        found.append(Pair(m, a, b, house, taken[house], page.p, houses.p, len(paid), apart))
    return found


def best(found: Iterable[Pair], size: Size) -> Pair | None:
    """Of the pairs of a day that pay and leave what is asked, the one that leaves most; and of two that leave the same, the likelier."""
    worth = (p for p in found if size.low <= p.odds <= size.high and p.keeps >= size.keeps)
    return max(worth, key=lambda p: (min(p.keeps, 1.0), p.page, -p.match.fixture_id), default=None)


def read(conn: Conn, matches: Sequence[Match]) -> list[Pair]:
    """The pairs of the matches with two ideas, out of the prices in force."""
    out: list[Pair] = []
    for m in matches:
        if twos(m) and (book := in_force.book(conn, m.fixture_id, shown=True)) is not None:
            out += pairs(m, prices_of(in_force.unify(book.quotes)))
    return out


__all__ = ["Pair", "best", "pairs", "prices_of", "read", "sold_as", "twos"]
