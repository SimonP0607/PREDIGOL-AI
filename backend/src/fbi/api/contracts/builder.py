"""The automatic parlay builder's answer (REVIEW PREDIGOL, point 15): the parlay PrediGol builds for the user's filters
with the rule of its own parlays, each leg with the numbers that justify it - or no parlay, and why.

Nothing is stored: the user decides whether to save it (``POST /me/parlays``, the same check as any parlay of theirs).
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import Field

from fbi.api.contracts.common import Contract
from fbi.api.contracts.product import CompetitionBadge, PickWhy, Source, TeamBadge
from fbi.api.contracts.records import ItemAi

BuildReason = Literal["no_candidates", "risk_cap", "not_reviewed", "no_match", "too_few_legs", "total_odds_cap",
                      "no_growth"]


class BuilderLeg(Contract):
    pick_id: int | None = Field(description="Null: a selection that is no pick (IA-726).")
    fixture_id: int
    kickoff_at: datetime
    competition: CompetitionBadge
    home: TeamBadge
    away: TeamBadge
    market_key: str
    selection: str
    line: Decimal
    odds: Decimal = Field(description="The best price available now.")
    bookmaker: str | None
    price_at: datetime
    n_bookmakers: int = Field(description="Books quoting the selection now (a leg needs three or more).")
    p_model: Decimal = Field(description="PrediGol's probability, conditional on the bet settling.")
    p_low: Decimal | None = Field(description="The pessimistic end of the model's interval: what the legs are chosen by. Null in the builder of the readings (IA-726), which has the page's "
                                              "figure and no other.")
    p_high: Decimal | None
    p_market: Decimal = Field(description="The market's de-vigged consensus.")
    fair_odds: Decimal = Field(description="1 / p_market.")
    edge: Decimal = Field(description="p_model - p_market.")
    price_edge: Decimal = Field(description="odds x p_market - 1: how far the price is above (or below) the fair one.")
    ev: Decimal = Field(description="Expected value per unit at the current price.")
    growth: Decimal = Field(description="Expected log growth of a 1% stake on this leg alone, at p_low.")
    ai: ItemAi | None = Field(default=None, description="The AI's newest review: the decision only where the "
                                                        "reader may see it (the owner's preview, or enforced).")
    why: PickWhy | None = Field(default=None, exclude_if=lambda v: v is None, description=(
        "IA-726: the reason of most weight of the idea of its match it says. Absent: its match has no reading behind it, and it is here for its figure and its price."))


class BuilderReading(Contract):
    """What only the builder of the readings says of its parlay (IA-726)."""

    bookmaker_id: int
    bookmaker: str = Field(description="The house it is made in: the one that leaves most of it, or the one asked for.")
    one_in: int
    hardest: int = Field(description="The selection most likely to fail, by its place in ``legs`` (0: the first).")
    falls_by_one: Decimal = Field(description="Of every hundred like it that are lost, the share lost by one selection alone.")
    with_reasons: int = Field(description="How many of its selections say an idea the reading of their match holds.")
    units: Decimal | None = Field(default=None, exclude_if=lambda v: v is None, description="The unit it would carry, half of one at most: in the owner's view alone (D8).")


class BuilderFunnel(Contract):
    passing: int = Field(description="Selections of the window through the value gate at the current price.")
    risk: int = Field(description="Of those, through the risk stage (no price above max_odds).")
    reviewed: int = Field(description="Of those, through PrediGol Intelligence (reviewed; its vetoes only when "
                                      "enforced).")
    matching: int = Field(description="Matching the filters.")
    combinable: int = Field(description="Also three books or more, an interval no wider than 40 points, no quarter "
                                        "line.")
    matches: int = Field(description="Distinct matches among the combinable ones.")
    max_odds: Decimal | None = Field(default=None, description="The risk stage's cap on a selection's price.")


class BuilderFilters(Contract):
    hours: int
    min_legs: int
    max_legs: int
    markets: list[str]
    competition_ids: list[int]
    min_odds: Decimal | None
    max_odds: Decimal | None
    max_total_odds: Decimal | None
    total_odds: Decimal | None = Field(default=None, exclude_if=lambda v: v is None, description="IA-726: the odds it is made to pay, about; absent: none was asked for.")
    bookmaker_id: int | None = Field(default=None, exclude_if=lambda v: v is None, description="IA-726: the house it is made in; absent: whichever leaves most.")
    reasoned: bool = Field(default=False, exclude_if=lambda v: not v, description="IA-726: only selections that say an idea the reading of their match holds.")


class BuilderOption(Contract):
    competition: CompetitionBadge
    selections: int = Field(description="Selections of that competition that passed the rules in the window, under the filters already "
                                         "chosen (all but the competition) - IA-271.")
    matches: int = Field(default=0, description="Distinct matches among them: a parlay has one leg per match (IA-271).")
    buildable: bool = Field(default=True, description="The builder can build a parlay from this competition alone, with the other "
                                                      "filters as they are (IA-271).")
    reason: BuildReason | None = Field(default=None, description="When it cannot: the builder's own reason (IA-271).")


class BuilderHouse(Contract):
    """A house the builder of the readings can be asked to make the parlay in (IA-730)."""

    id: int
    name: str
    matches: int = Field(description="Matches of the window with a selection it prices.")


class BuiltParlay(Contract):
    status: Literal["ok", "no_valid_parlay"]
    reason: BuildReason | None
    source: Source
    rule_version: str = Field(description="The builder's version on top of the parlays' own rule.")
    parlay_rule: str
    filters: BuilderFilters
    legs: list[BuilderLeg]
    combined_odds: Decimal | None
    p_all_low: Decimal | None = Field(description="Every leg wins, at the pessimistic probabilities, corrected for "
                                                  "significant negative dependence.")
    p_all_market: Decimal | None = Field(description="Every leg wins by the market's fair probabilities.")
    expected_log_growth: Decimal | None = Field(description="Of a 1% stake on the whole parlay, at p_low.")
    risk: Literal["moderate", "high", "very_high"] | None
    correlated_pairs: int
    funnel: BuilderFunnel
    competitions: list[BuilderOption] = Field(description="Competitions with selections that passed the rules in "
                                                          "the window: what the filter can offer.")
    markets: list[str] = Field(description="Markets with selections that passed the rules in the window.")
    prices_as_of: datetime | None = Field(description="The oldest price among the legs.")
    generated_at: datetime
    reading: BuilderReading | None = Field(default=None, exclude_if=lambda v: v is None, description=(
        "IA-726: only in a parlay built from the readings of the matches (``rule_version`` reading-parlays-vN). Then ``p_all_low`` is how likely all of it is by the figures of the page."))
    houses: list[BuilderHouse] | None = Field(default=None, exclude_if=lambda v: v is None, description=(
        "IA-730: only in the builder of the readings: what ``bookmaker_id`` can ask for, the house with most matches first, whether there is a parlay or not."))
