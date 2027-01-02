"""The prices in force of a match with the page's own figure beside each (IA-635; steps 3 and 4 of the owner's seventh axis).

ONE NUMBER. The probability of a pick is the one the page of its match shows beside the same price: contract C-14 (``fbi.api.services.market_probs.build``),
read here and never computed again. Until now a pick carried the figure of a model nobody had corrected, 9.9 points over the page's on average (28-dic-2026).

And of every house, not the best alone: how many price the selection now, what the second best pays (a price one house alone gives is hard to take) and when
they were last asked. A price that has not moved in a day is not an old price if it was confirmed ten minutes ago: its age is that of the last ask.

Read only.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Collection, Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Final

from fbi.api.contracts.intelligence.base import Missing
from fbi.api.contracts.intelligence.market_probs import MarketProbsPrivate
from fbi.api.repositories import Conn
from fbi.api.services import count_outlook, market_probs
from fbi.api.services import forecast as forecast_service
from fbi.api.services.market_status import load_catalogue
from fbi.market import in_force
from fbi.market.eligibility import CORE
from fbi.odds.quote_current import CurrentQuote
from fbi.picks.ideas import catalogue as cat
from fbi.picks.ideas.sheet import Expected

ZERO: Final = Decimal(0)
CENT: Final = Decimal("0.01")
Key = tuple[str, str, Decimal]
"""(market, selection, its own line): ``("AH", "Away", Decimal("-1.5"))`` is the away side giving a goal and a half."""


def least_odds(p: float) -> Decimal:
    """The least price that pays what a probability is worth, to the cent, rounded up: 1,82 for 55 %."""
    return Decimal(math.ceil(round(100 / p, 6))) / 100


@dataclass(frozen=True, slots=True)
class Price:
    market: str
    key: str
    selection: str
    line: Decimal
    state: str
    """The state of its market in the catalogue (IA-070): ``evaluable`` when its calibration is signed."""
    odds: Decimal
    bookmaker_id: int
    bookmaker: str
    books: int
    asked_at: datetime
    second: Decimal | None = None
    page: float | None = None
    pct: int | float | None = None
    page_at: datetime | None = None
    base: str | None = None
    origin: str | None = None
    houses: float | None = None
    """What the houses together say, without their margin, and how many are in it."""
    houses_pct: int | None = None
    houses_in: int = 0
    behind: float | None = None
    """How far the houses have come down on it since the page's figure was made: what they gave it then less what they give it now (IA-712). None: one of the two is not known."""
    paid: Mapping[int, Decimal] = field(default_factory=dict, compare=False)
    """What each house pays for it (IA-726): a parlay is made in one of them."""

    @property
    def ref(self) -> Key:
        return (self.market, self.selection, self.line)

    @property
    def least(self) -> Decimal | None:
        """The least price at which it is worth taking by the page's figure."""
        return least_odds(self.page) if self.page is not None and 0 < self.page < 1 else None

    @property
    def over_fair(self) -> float | None:
        """How much more than fair the best price pays (0,02: two per cent)."""
        return None if self.page is None else float(self.odds) * self.page - 1

    @property
    def over_houses(self) -> float | None:
        """How far the page's figure is over what the houses say."""
        return None if self.page is None or self.houses is None else self.page - self.houses

    @property
    def outlier(self) -> bool:
        return self.houses is not None and float(self.odds) * self.houses - 1 > cat.MAX_OVER_HOUSES

    @property
    def stale(self) -> bool:
        """Whether the page's figure is of before the houses came down on it: then a price that went up seems to pay its worth, and it does not."""
        return self.behind is not None and round(self.behind, 6) >= cat.BEHIND

    def old(self, at: datetime, kickoff: datetime) -> bool:
        limit: timedelta = cat.FRESH if kickoff - at <= cat.NEAR else cat.FRESH_FAR
        return at - self.asked_at > limit


@dataclass(frozen=True, slots=True)
class Board:
    """Every price of a match's five markets, by selection; and of its corners, cards and shots, when they are asked for."""

    prices: Mapping[Key, Price] = field(default_factory=dict)
    expects: Mapping[str, Expected] = field(default_factory=dict)
    """What «Qué puede esperarse» of the chronicle says of the corners and the cards (``count_outlook``): the way it leans, the line and how often it holds."""

    def get(self, market: str, selection: str, line: Decimal | float = ZERO) -> Price | None:
        return self.prices.get((market, selection, Decimal(str(line))))

    @property
    def result(self) -> tuple[float, float, float] | None:
        """The page's figure of the result - home, draw, away - or None without the three."""
        found = [self.get("1X2", s) for s in ("Home", "Draw", "Away")]
        home, draw, away = (None if p is None else p.page for p in found)
        return None if home is None or draw is None or away is None else (home, draw, away)


def board_of(quotes: list[CurrentQuote], marks: MarketProbsPrivate, *, asked_at: datetime | None) -> Board:
    """The houses' prices and the page's figures of the same selections, joined. Pure."""
    held: dict[tuple[str, str, Decimal], list[CurrentQuote]] = defaultdict(list)
    for q in quotes:
        held[(in_force.key_of(q), q.selection, q.line)].append(q)
    out: dict[Key, Price] = {}
    for m in marks.markets.items:
        for s in m.selections:
            line = Decimal(str(s.line))
            # of the houses that pay the same, the one the match's own Mercados names (IA-649: «2,17 en Pinnacle» in the pick and «Dafabet · 2,17» beside it)
            mine = sorted(held.get((m.key, s.selection, line), ()), key=lambda q: (-q.odds, q.bookmaker, q.bookmaker_id))
            if not mine:
                continue
            top = mine[0]
            model = None if isinstance(s.model, Missing) else s.model
            said = None if isinstance(s.implied, Missing) else s.implied
            price = Price(
                market=m.unit, key=m.key, selection=s.selection, line=line, state=str(m.state), odds=Decimal(top.odds).quantize(CENT),
                bookmaker_id=top.bookmaker_id, bookmaker=top.bookmaker, books=len({q.bookmaker_id for q in mine}),
                asked_at=max(top.captured_at, asked_at or top.captured_at), second=Decimal(mine[1].odds).quantize(CENT) if len(mine) > 1 else None,
                page=None if model is None else float(model.value), pct=None if model is None else model.pct, page_at=None if model is None else model.as_of,
                base=s.figure_base, origin=None if model is None else model.origin, houses=None if said is None else float(said.value),
                houses_pct=None if said is None else int(said.pct), houses_in=0 if said is None else int(said.books),
                paid={q.bookmaker_id: Decimal(q.odds).quantize(CENT) for q in mine})
            out[price.ref] = price
    return Board(out)


TOTAL: Final = Decimal("2.5")


def rests_on(key: Key) -> Key:
    """The selection whose figure the one of ``key`` is read off: a side giving goals, off that side winning; any line of goals, off the one of two and a half."""
    market, selection, _ = key
    return ("1X2", selection, ZERO) if market == "AH" else ("OU", selection, TOTAL) if market == "OU" else key


def since_the_figure(board: Board, then: Mapping[Key, float]) -> Board:
    """The same prices, each with how far the houses have come down on it since its figure was made. ``then``: what they gave each selection when the page's figure of it was made. Pure."""
    out: dict[Key, Price] = {}
    for key, price in board.prices.items():
        base = rests_on(key)
        was, now = then.get(base), board.prices.get(base)
        out[key] = price if was is None or now is None or now.houses is None else replace(price, behind=was - now.houses)
    return replace(board, prices=out)


def read(conn: Conn, fixture_id: int, *, at: datetime, counts: Collection[str] = ()) -> Board:
    """The prices of a match at ``at``: the result, the double chance, the handicap, the goals and both teams to score, of the whole match; and the markets of
    ``counts``, by their unit of the catalogue."""
    found = in_force.book(conn, fixture_id)
    if found is None:
        return Board()
    asked = {b for u in counts for b in bets_of(u)}
    quotes = [q for q in in_force.unify(found.quotes) if q.period == "FT" and ((q.market_key in CORE and q.subject == "match") or q.bet_id in asked)]
    if not quotes:
        return Board()
    marks = market_probs.build(conn, fixture_id, at=at, quotes=quotes, histories=False)
    then = {(str(r["market_key"]), str(r["selection"]), Decimal(r["line"])): float(r["p_market_used"]) for r in forecast_service.stated_rows(conn, fixture_id, at=at)
            if r.get("p_market_used") is not None}
    board = since_the_figure(board_of(quotes, marks, asked_at=found.in_force.checked_at), then)
    if not asked:
        return board
    told = {name: Expected("over" if more else "under", p, line) for name, more, line, p in count_outlook.expected(conn, fixture_id, at=at)}
    return replace(board, expects=told)


def bets_of(unit: str) -> tuple[int, ...]:
    """The provider's bets a market of the catalogue is made of."""
    return load_catalogue().status(unit).entry.bet_ids
