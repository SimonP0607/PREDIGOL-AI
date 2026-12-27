"""The prices of a match at the exchanges (IA-603): Kalshi and Polymarket, two prediction markets, and Smarkets, a betting exchange, where people trade with each
other. Beside the houses and apart from them: none of these counts in the best price, in the consensus nor in Mi parlay.

A market is named as in the book of prices (``GET /matches/{id}/odds-book``): the same ``key``, ``period``, ``line`` - the home team's in a handicap - and
``selection``, so a row of an exchange goes under the houses' of the same line. ``odds`` is what a reader would be paid after the exchange's fee, which is what can be
set against a house's; ``asked`` is the price as it stands there, before it."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ExchangeKey = Literal["kalshi", "polymarket", "smarkets"]


class ExchangeSeen(BaseModel):
    model_config = ConfigDict(frozen=True)

    key: ExchangeKey
    name: str = Field(description="As it is written: Kalshi, Polymarket, Smarkets.")
    kind: Literal["prediction", "betting"] = Field(description="prediction: a prediction market. betting: an exchange where people bet with each other.")
    read_at: datetime = Field(description="When its prices were read. The hour of all of them: a match is read whole.")
    state: Literal["current", "stale"] = Field(description="stale: a reading was missed since. After the kick-off, current is the last price before it.")
    prices: int = Field(ge=0, description="How many of its prices are in ``markets``.")


class ExchangeSelection(BaseModel):
    model_config = ConfigDict(frozen=True)

    selection: str = Field(description="As in the book of prices; 'Player' in a player market, with the name in ``player``.")
    player: str | None = None


class ExchangePrices(BaseModel):
    model_config = ConfigDict(frozen=True)

    exchange: ExchangeKey
    odds: list[Decimal | None] = Field(description="What each selection pays there after the exchange's fee, in the order of ``selections``; null where it has none.")
    asked: list[Decimal | None] = Field(description="The same before the fee.")


class ExchangeLine(BaseModel):
    model_config = ConfigDict(frozen=True)

    line: Decimal | None = Field(description="The line, as ``OddsBookLine.line``: the home team's in a handicap.")
    selections: list[ExchangeSelection]
    exchanges: list[ExchangePrices]


class ExchangeMarket(BaseModel):
    model_config = ConfigDict(frozen=True)

    key: str = Field(description="As ``OddsMarketInfo.key``.")
    family: str
    period: Literal["FT", "1H", "2H", "INTERVAL"]
    lines: list[ExchangeLine]


class MatchExchanges(BaseModel):
    model_config = ConfigDict(frozen=True)

    fixture_id: int
    kickoff_at: datetime
    exchanges: list[ExchangeSeen] = Field(default_factory=list, description="The exchanges with a price of this match, always in the same order.")
    markets: list[ExchangeMarket] = Field(default_factory=list, description="In the order of the book of prices.")
