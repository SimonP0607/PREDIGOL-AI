"""The comparator of the reader's own odds over HTTP (plan RP-10.2; IA-236): what the reader sends and what comes back.

``POST /api/v1/matches/{fixture_id}/reader-odds`` (404 while ``FBI_READER_ODDS`` or ``FBI_MARKET_PROBS`` is off). The reader names a selection of the
board of prices of the match (C-14: the market's ``key``, the ``selection`` and its ``line`` exactly as the board gives them) and types the odds found
at a house; the answer is the calculation of ``fbi.market.reader_odds`` against the consensus without margin of that selection, with how many
houses make it and how old it is.

Three rules of the plan live in this shape:

* nothing of what the reader sends is kept: the request travels in the body (never in the address), the answer does not repeat the odds or the
  house, and no table, log or cache holds them;
* no field recommends: there is no verdict, no «value», no probability of PrediGol - only the reader's own figure against the market's, and
  odds far above the fair ones are said to be an outlier to check (``atypical``), never an opportunity;
* a figure that cannot be given is null with its reason in ``reference``, never a zero.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from fbi.api.contracts.common import Contract

MARKET_PATTERN = r"^[a-z0-9_]{1,60}\.[A-Za-z0-9]{1,8}\.[a-z0-9_]{1,20}$"
"""A market's key on the board of prices: code, period, subject (``goals_over_under.FT.match``; ``fbi.odds.quote_current.market_key``)."""
ReaderOddsStatus = Literal["ok", "cuota_invalida"]
ReaderOddsReference = Literal["suficiente", "insuficiente", "sin_dato", "fuera_de_plazo"]
ReaderOddsHouse = Literal["cotizada", "no_cotizada", "no_licenciada", "sin_casa"]


class ReaderOddsIn(BaseModel):
    """One selection of the match's board of prices and the odds the reader found for it."""

    model_config = ConfigDict(extra="forbid")
    market: str = Field(pattern=MARKET_PATTERN, max_length=92, description="The market's ``key`` on the board of prices (C-14).")
    selection: str = Field(min_length=1, max_length=40, description="The selection, as the board names it (Home, Over, 1X...).")
    line: float = Field(default=0.0, ge=-1000, le=1000, allow_inf_nan=False,
                        description="The selection's line on the board; 0 for a market without one.")
    odds: float = Field(gt=0, le=1_000_000, allow_inf_nan=False,
                        description="The decimal odds the reader found. Compared between 1.01 and 1000; outside, ``status`` says ``cuota_invalida``.")
    house: str | None = Field(default=None, max_length=60,
                              description="The house where the reader found them, by its name. Optional; only its state comes back.")


class ReaderOddsComparison(Contract):
    version: str = Field(description="The rules of the calculation: reader-odds-v2.")
    status: ReaderOddsStatus = Field(description="``cuota_invalida``: the odds are not between 1.01 and 1000 and nothing is computed.")
    reference: ReaderOddsReference = Field(
        description="``suficiente``: the consensus without margin of three houses or more, and the comparison is given. ``insuficiente``: one or two "
                    "houses - no fair odds. ``sin_dato``: the board has no consensus for this selection. ``fuera_de_plazo``: the match has started "
                    "or is not scheduled - nothing is compared with a reference from before the kick-off.")
    house: ReaderOddsHouse = Field(
        description="``cotizada``: a house of that brand, licensed in Colombia, prices this selection now (it may be the brand's international "
                    "edition: never read it as «your own book is in the reference»). ``no_cotizada``: licensed, and none of the houses that price "
                    "the selection. ``no_licenciada``: not on the list of licensed houses of Colombia. ``sin_casa``: none was given.")
    implied_probability: float | None = Field(
        ge=0, le=1, description="One over the reader's odds, with the margin of the house inside. Null only with ``cuota_invalida``.")
    fair_probability: float | None = Field(
        ge=0, le=1, description="The consensus without margin of the selection (the board's ``implied.value``). Only with ``suficiente``.")
    fair_odds: float | None = Field(
        ge=1, description="One over the fair probability, three decimals (the board's ``implied.fair_odds``). Only with ``suficiente``. A selection "
                          "the houses hold all but certain reads 1.0: said as it rounds, never an error.")
    distance_pct: float | None = Field(
        description="How far the reader's odds are from the fair odds, in percent of the fair odds: positive when above. Only with ``suficiente``.")
    margin_points: float | None = Field(
        description="The margin the reader pays on this selection: points of probability between the implied probability of the odds and the "
                    "fair one. Only with ``suficiente``.")
    atypical: bool = Field(
        description="The reader's odds are more than 25 % above the fair odds: what the whole product holds to be an outlier price (the one Cuotas "
                    "flags and Mi parlay does not take). The figures are still given; the note asks the reader to check the line, the market and "
                    "the odds. A caution about the comparison, never a verdict about the bet.")
    books: int = Field(ge=0, description="How many houses make the consensus of the selection now; 0 when there is none.")
    reference_as_of: datetime | None = Field(description="The newest price among the houses of the consensus. Null when there is none.")
    reference_age_minutes: int | None = Field(ge=0, description="Minutes between ``reference_as_of`` and the answer. Null when there is none.")
    note_es: str = Field(min_length=1, description="What the answer says, in Spanish. Never a recommendation.")
    note_en: str = Field(min_length=1)


__all__ = ["MARKET_PATTERN", "ReaderOddsComparison", "ReaderOddsHouse", "ReaderOddsIn", "ReaderOddsReference", "ReaderOddsStatus"]
