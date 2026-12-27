"""What an exchange says of a match (IA-603): the match, what each selection costs there, and which of those prices are worth telling. Pure.

An exchange has no odds: it has a price for «this happens» that pays 1, and two sides of it. What somebody asks (``ask``) is what a reader would pay now; what
somebody bids (``bid``) says how far the two are. The odds a reader compares with a house's are what is left after the exchange's own fee (``net_odds``):

* Kalshi: 0,07 x p x (1 - p) for each contract, on top of what it costs (its fee schedule of 7-jul-2026).
* Polymarket: rate x p x (1 - p), 0,05 for a match (its docs, read on 27-dic-2026; the rate comes with each market).
* Smarkets: 2 % of what is won (its standard rate).

``market`` and ``selection`` are the words of the book of prices (``fbi.odds.book_markets``: the ``tax-v3`` key without its period), so a price here stands beside
the houses' for the same thing. ``line`` is the line the selections are grouped under: the HOME team's handicap in a handicap, as in the book.

WHICH ARE TOLD (``TELLING``, ``told``). A house's price is an offer to anybody; here a price can be one person's, for two dollars, or what is left of a market nobody
looks at. Three questions, the same for every market:

1. there is somebody on the two sides, and they are near each other: three cents, or a third of the price. Smarkets' players are asked by the exchange's own makers
   and nobody bids: there the ask alone is enough;
2. there is room for something at that price: five, in the exchange's money, or a little less that wins fifty (Polymarket says only what its whole book holds: at
   least two hundred and fifty);
3. where the selections cover every outcome, their asks add up to what they should: no less than 98 % (a sum under that is an old price or a misread one) and no
   more than 120 %.

A change here is a new version: what is kept is everything that was read, so an old reading can be judged again."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Final, Literal

Exchange = Literal["kalshi", "polymarket", "smarkets"]
Kind = Literal["prediction", "betting"]
EXCHANGES: Final[tuple[Exchange, ...]] = ("kalshi", "polymarket", "smarkets")
KNOWN_AS: Final[Mapping[str, tuple[str, Kind]]] = {"kalshi": ("Kalshi", "prediction"), "polymarket": ("Polymarket", "prediction"), "smarkets": ("Smarkets", "betting")}
"""What each is called and what it is: a prediction market, or a betting exchange."""

ONE: Final = Decimal(1)
KALSHI_RATE: Final = Decimal("0.07")
POLYMARKET_RATE: Final = Decimal("0.05")
SMARKETS_COMMISSION: Final = Decimal("0.02")

HOME: Final = "Home"
DRAW: Final = "Draw"
AWAY: Final = "Away"
OVER: Final = "Over"
UNDER: Final = "Under"
YES: Final = "Yes"
NO: Final = "No"
NO_GOAL: Final = "No goal"

RESULT: Final = "result.1x2"
DOUBLE: Final = "result.double_chance"
HANDICAP: Final = "result.asian_handicap"
TOTAL: Final = "goals.total"
BTTS: Final = "goals.btts"
SCORE: Final = "goals.correct_score"
FIRST: Final = "goals.first_team_to_score"
CORNERS: Final = "corners.total"


class ExchangeError(Exception):
    """An exchange that did not answer, or answered what cannot be read. Our own words: no text of theirs travels in it."""


class ExchangeRefusedError(ExchangeError):
    """The exchange does not want to be read (401, 403, 451): the pass leaves it alone, and says so. It is never asked in another way."""


@dataclass(frozen=True, slots=True)
class ExchangeMatch:
    """A match as the exchange names it."""

    exchange: Exchange
    ref: str
    competition: str
    """The exchange's own name of the competition: a key of ``config/market/exchanges.yaml``."""
    home: str
    away: str
    starts_at: datetime
    asks: Mapping[str, Any] = field(default_factory=dict)
    """What a read of its prices needs: the ids it is asked by."""
    also: tuple[str, ...] = ()
    """The exchange's short names of the two teams, home and away, when it has them."""


@dataclass(frozen=True, slots=True)
class Price:
    """What one selection costs at an exchange."""

    market: str
    period: str
    selection: str
    ask: Decimal | None
    bid: Decimal | None = None
    line: Decimal | None = None
    player: str | None = None
    size: Decimal | None = None
    """What can be paid at that ask, in the exchange's own money. None: it does not say."""
    volume: Decimal | None = None
    """What has been traded in its market, in the exchange's own money."""
    fee: Decimal | None = None
    """The rate of the fee when it comes with the market; None: the exchange's usual one."""

    @property
    def group(self) -> tuple[str, str, str]:
        return (self.market, self.period, line_text(self.line))


def number(value: Any) -> Decimal | None:
    """A number, whatever it is written as; None for what is not one."""
    if value is None or isinstance(value, bool):
        return None
    try:
        out = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None
    return out if out.is_finite() else None


def line_text(line: Decimal | None) -> str:
    """A line as the shortest exact text («2.5», «-1», «0»); empty without one."""
    if line is None:
        return ""
    text = format(line.normalize(), "f")
    return "0" if text in ("-0", "0") else text


def chance(value: Any) -> Decimal | None:
    """A price that can be one: more than 0 and less than 1."""
    p = number(value)
    return p if p is not None and 0 < p < 1 else None


def net_odds(exchange: str, ask: Decimal, fee: Decimal | None = None) -> Decimal:
    """What a reader is paid for each 1 they put, stake included, after the exchange's fee."""
    if exchange == "smarkets":
        return ONE + (ONE / ask - ONE) * (ONE - (SMARKETS_COMMISSION if fee is None else fee))
    rate = fee if fee is not None else (KALSHI_RATE if exchange == "kalshi" else POLYMARKET_RATE)
    return ONE / (ask + rate * ask * (ONE - ask))


# ── the two sides of a price ────────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class Asked:
    """The two sides of one «this happens»: what it costs and what is bid for it, with what each leaves room for."""

    ask: Decimal | None
    bid: Decimal | None
    ask_size: Decimal | None = None
    """What can be paid at the ask, in money."""
    bid_size: Decimal | None = None
    """What can be paid on the other side, in money: «it does not happen» costs what is left of the bid."""
    volume: Decimal | None = None
    fee: Decimal | None = None

    def price(self, market: str, period: str, selection: str, *, line: Decimal | None = None, player: str | None = None) -> Price:
        return Price(market, period, selection, self.ask, self.bid, line, player, self.ask_size, self.volume, self.fee)

    def other(self, market: str, period: str, selection: str, *, line: Decimal | None = None) -> Price:
        """The price of its not happening."""
        return Price(market, period, selection, None if self.bid is None else ONE - self.bid, None if self.ask is None else ONE - self.ask, line, None,
                     self.bid_size, self.volume, self.fee)


def both(asked: Asked, market: str, period: str, first: str, second: str, *, line: Decimal | None = None) -> list[Price]:
    """A market with two sides: over and under, yes and no."""
    return [asked.price(market, period, first, line=line), asked.other(market, period, second, line=line)]


KEPT: Final[Mapping[str, str]] = {HOME: "X2", DRAW: "12", AWAY: "1X"}
"""What is left when one of the three results does not happen."""


def result(asked: Asked, period: str, side: str) -> list[Price]:
    """One of the three results, traded by itself: its own price, and the double chance that is its not happening."""
    return [asked.price(RESULT, period, side), asked.other(DOUBLE, period, KEPT[side])]


def wins_by(asked: Asked, period: str, side: str, more_than: Decimal) -> list[Price]:
    """«This team wins by more than 1,5»: its handicap of -1,5, and the other team's of +1,5 when it does not. The line is the home team's, as in the book."""
    home_line = -more_than if side == HOME else more_than
    return both(asked, HANDICAP, period, side, AWAY if side == HOME else HOME, line=home_line)


# ── which prices are worth telling ──────────────────────────────────────────────────────────

TELLING: Final = "exchange-price-v1"
NEAR: Final = Decimal("0.03")
NEAR_PART: Final = Decimal(1) / 3
ROOM, WINS = Decimal(5), Decimal(50)
ROOM_OF_A_BOOK: Final = Decimal(250)
LEAST_SUM, MOST_SUM = Decimal("0.98"), Decimal("1.20")
SHORTEST: Final = Decimal("0.97")
"""A chance over this leaves less than three hundredths to win: nobody compares it."""
WHOLE: Final[Mapping[str, tuple[frozenset[str], int]]] = {
    # the markets whose selections cover every outcome -> (them, how many times they cover it)
    RESULT: (frozenset({HOME, DRAW, AWAY}), 1), DOUBLE: (frozenset({"1X", "12", "X2"}), 2), HANDICAP: (frozenset({HOME, AWAY}), 1),
    TOTAL: (frozenset({OVER, UNDER}), 1), f"{TOTAL}.home": (frozenset({OVER, UNDER}), 1), f"{TOTAL}.away": (frozenset({OVER, UNDER}), 1),
    BTTS: (frozenset({YES, NO}), 1), FIRST: (frozenset({HOME, AWAY, NO_GOAL}), 1),
    CORNERS: (frozenset({OVER, UNDER}), 1), f"{CORNERS}.home": (frozenset({OVER, UNDER}), 1), f"{CORNERS}.away": (frozenset({OVER, UNDER}), 1),
    "result.draw_no_bet": (frozenset({HOME, AWAY}), 1), "result.european_handicap": (frozenset({HOME, DRAW, AWAY}), 1),
    "corners.1x2": (frozenset({HOME, DRAW, AWAY}), 1), "corners.asian_handicap": (frozenset({HOME, AWAY}), 1),
    "cards.total": (frozenset({OVER, UNDER}), 1), "cards.total.home": (frozenset({OVER, UNDER}), 1), "cards.total.away": (frozenset({OVER, UNDER}), 1),
    "cards.asian_handicap": (frozenset({HOME, AWAY}), 1), "shots.total": (frozenset({OVER, UNDER}), 1), "shots.on_target": (frozenset({OVER, UNDER}), 1),
    "tackles.total": (frozenset({OVER, UNDER}), 1), "goals.odd_even": (frozenset({"Odd", "Even"}), 1),
}


def worth(exchange: str, p: Price) -> bool:
    """The first two questions, of one price by itself. Pure."""
    if p.ask is None or not 0 < p.ask <= SHORTEST:
        return False
    if p.size is not None and (p.size < ROOM_OF_A_BOOK if exchange == "polymarket" else p.size < ROOM and p.size < WINS * p.ask):
        return False
    if p.bid is None:
        return exchange == "smarkets" and p.player is not None
    return p.ask - p.bid <= max(NEAR, p.ask * NEAR_PART)


def told(exchange: str, prices: Iterable[Price]) -> list[Price]:
    """The prices worth telling a reader, in the order they came. Pure."""
    groups: dict[tuple[str, str, str], list[Price]] = defaultdict(list)
    for p in prices:
        groups[p.group].append(p)
    wrong: set[tuple[str, str, str]] = set()
    for group, mine in groups.items():
        whole = WHOLE.get(group[0])
        if whole is None:
            continue
        asks = {p.selection: p.ask for p in mine if p.ask is not None}
        if set(asks) == whole[0] and not LEAST_SUM * whole[1] <= sum(asks.values()) <= MOST_SUM * whole[1]:
            wrong.add(group)
    return [p for group, mine in groups.items() if group not in wrong for p in mine if worth(exchange, p)]


# ── how a reading is kept ───────────────────────────────────────────────────────────────────

SHAPE: Final = 1
_FIELDS: Final = ("market", "period", "line", "selection", "player", "ask", "bid", "size", "volume", "fee")


def packed(prices: Sequence[Price]) -> dict[str, Any]:
    """A reading as it is kept: a row a selection, in the order of ``_FIELDS``, numbers as text."""
    def text(value: Decimal | None) -> str | None:
        return None if value is None else format(value.quantize(Decimal("0.0001")).normalize(), "f")

    return {"shape": SHAPE, "fields": list(_FIELDS),
            "rows": [[p.market, p.period, line_text(p.line) or None, p.selection, p.player, text(p.ask), text(p.bid),
                      None if p.size is None else str(int(p.size)), None if p.volume is None else str(int(p.volume)), text(p.fee)] for p in prices if p.ask is not None]}


def unpacked(kept: Mapping[str, Any]) -> list[Price]:
    """The prices of a reading that was kept; empty for a shape this code does not know."""
    if kept.get("shape") != SHAPE:
        return []
    return [Price(market=r[0], period=r[1], line=number(r[2]), selection=r[3], player=r[4], ask=number(r[5]), bid=number(r[6]), size=number(r[7]), volume=number(r[8]),
                  fee=number(r[9])) for r in kept.get("rows") or ()]


__all__ = [
    "AWAY", "BTTS", "CORNERS", "DOUBLE", "DRAW", "EXCHANGES", "FIRST", "HANDICAP", "HOME", "KNOWN_AS", "NO", "NO_GOAL", "ONE", "OVER", "RESULT", "SCORE", "TELLING", "TOTAL", "UNDER",
    "WHOLE", "YES", "Asked", "Exchange", "ExchangeError", "ExchangeMatch", "ExchangeRefusedError", "Kind", "Price", "both", "chance", "line_text", "net_odds", "number", "packed",
    "result", "told", "unpacked", "wins_by", "worth",
]
