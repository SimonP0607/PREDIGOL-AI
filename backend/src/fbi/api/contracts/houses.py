"""Which houses and markets have each match (UX-568, «Mis casas y mercados»): what Partidos marks and filters by the ones a reader chose. The same answer for
every reader: the page keeps the reader's own. Bookmakers are the PROVIDER's ids, as in the odds explorer (``BookmakerBadge.provider_id``); a market is
named by its key (``ExchangeBadge.key``)."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import Field

from fbi.api.contracts.common import Contract
from fbi.api.contracts.exchanges import ExchangeKey
from fbi.api.contracts.odds_explorer import OddsBookmaker, OddsExchange


class MatchHouses(Contract):
    fixture_id: int
    bookmakers: list[int] = Field(description="The bookmakers with a price in force for who wins this match (the provider's ids, sorted).")
    exchanges: list[ExchangeKey] = Field(description="The markets with a price worth telling for who wins it, always in the same order.")


class DayHouses(Contract):
    """The matches still to start between two instants that some house or market prices."""

    matches: list[MatchHouses]
    bookmakers: list[OddsBookmaker] = Field(description="The bookmakers ``matches`` names (a dictionary).")
    exchanges: list[OddsExchange] = Field(description="The markets ``matches`` names (a dictionary).")
    generated_at: datetime


class HousePrice(Contract):
    bookmaker_id: int = Field(description="PrediGol's id of the house, the one ``GET /me/favorites`` gives in ``bookmakers[].id``.")
    name: str
    odds: Decimal


class ExchangePrice(Contract):
    key: ExchangeKey
    name: str
    odds: Decimal = Field(description="After the exchange's fee.")


class PickHouses(Contract):
    """What each house and each market pays NOW for the selection of a pick: the prices in force, the ones Mi parlay reads. Empty once its match starts."""

    pick_id: int
    houses: list[HousePrice] = Field(description="By name.")
    exchanges: list[ExchangePrice]
