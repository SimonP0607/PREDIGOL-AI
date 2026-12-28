"""What a player did in each season of his career, club by club and competition by competition (BE-152).

Version 1.0.0: ``GET /players/{id}/career`` answers it while ``FBI_PROFILES`` is on (the player's page). One row per season, club and competition in which he played. The
figures are what the source says of a whole season; in the competitions whose matches PrediGol holds, they are the count of those matches - the same as the rest of his page -
as long as it knows as many of them. A null is not recorded, never a 0. Nothing here is a forecast.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import Field

from fbi.api.contracts.common import COMPETITION_COUNTRY, Contract

PLAYER_CAREER_VERSION = "1.0.0"


class CareerSeason(Contract):
    season: int = Field(description="The year it begins in: 2025 is 2025-26 where seasons cross the year (``crosses_year``).")
    crosses_year: bool | None = Field(default=None, description="Whether that season of the competition ends in another year than it begins in (UX-566): to say 2025-26 or 2025. Null: "
                                                        "nobody told its dates.")
    competition: str | None = Field(description="Null: nobody told its name.")
    competition_id: int | None = Field(description="PrediGol's competition, for its page; null in the ones it does not follow.")
    competition_country: str | None = Field(description=COMPETITION_COUNTRY)
    friendly: bool = Field(description="Friendly matches: apart from a total of the season.")
    national: bool = Field(description="With his national side, not with a club.")
    team: str | None
    team_id: int | None = Field(description="PrediGol's team, for its page; null for a club it does not hold.")
    team_logo: str | None
    appearances: int | None
    starts: int | None
    minutes: int | None
    goals: int | None
    assists: int | None
    yellow_cards: int | None
    red_cards: int | None
    penalties_scored: int | None
    goals_conceded: int | None = Field(description="For who keeps goal; null when not recorded.")
    saves: int | None = Field(description="For who keeps goal; null when not recorded.")
    rating: Decimal | None = Field(description="The mean of his marks in the season, from 1 to 10. Null: none given.")


class PlayerCareerOut(Contract):
    player_id: int
    seasons: list[CareerSeason] = Field(description="The newest season first; in it the club before the national side, a competition before friendlies, and the one with most "
                                                    "matches first.")
    missing: list[int] = Field(description="Seasons in which he is known to have had a club and no figure is held: not read yet, or not recorded anywhere. Newest first.")
    updated_at: datetime | None = Field(description="When the newest of these figures was read; null without any.")
