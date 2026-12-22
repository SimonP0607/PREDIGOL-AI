"""The leaders of a competition season computed from the match sheets (fase 0 del módulo Jugadores; BE-127).

Version 1.0.0: ``GET /competitions/{id}/player-leaders`` answers it while ``FBI_PROFILES`` is on. Shots, shots on target, key passes,
dribbles and the provider's mean rating, each in total and per 90 minutes. Every sheet is read with PrediGol's rule for the provider's NULL
(``fbi.people.player_sheet``, BE-125). A rate per 90 or a mean rating needs ``min_minutes`` minutes, so a substitute with 30 minutes does
not top the list. Nothing here is a forecast.

Version 1.1.0 (UX-373, lámina J01): goals, assists and yellow cards too, in total the ones of the competition's page - counted over every
match of the season, sheet or no sheet (IA-503) -; the player's photo (decision of the owner of 21-dic-2026) and, beside a rate, the total it
comes from; the leaders of one team, one position or one nationality; and how many matches the season has beside the ones with statistics. A
season with statistics of fewer than four in five of its matches is not given: its leaders would not be the season's.
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from fbi.api.contracts.common import Contract, TeamRef
from fbi.api.contracts.player_matches import RATING_ES, RULE_ES, SOURCE_ES

PLAYER_LEADERS_VERSION = "1.1.0"

LeaderMetric = Literal["goals", "assists", "shots_total", "shots_on_target", "passes_key", "dribbles_success", "yellow_cards", "rating"]
LeaderMode = Literal["total", "per90", "mean"]
PlayerPosition = Literal["Goalkeeper", "Defender", "Midfielder", "Attacker"]


class LeadersCompetition(Contract):
    id: int
    name: str
    country: str | None


class LeaderEntry(Contract):
    rank: int = Field(description="Its place; equal values share it (1, 2, 2, 4).")
    player_id: int | None = Field(description="Null: PrediGol has no page of him (only in the goals, assists and yellow cards).")
    player_name: str
    photo_url: str | None = Field(default=None, description="The provider's photo. Null: not stored.")
    team: TeamRef | None = Field(description="The team of his latest appearance in the season.")
    value: float = Field(description="The total, the rate per 90 (3 decimals) or the mean rating (2 decimals).")
    total: int | None = Field(default=None, description="The total behind a rate per 90 (and a total itself). Null for the rating.")
    matches_with_data: int | None = Field(description="His appearances that measure the figure (for the rating, the rated ones). Null: a goal, "
                                                      "an assist or a card of a man none of whose matches has player statistics.")
    minutes_with_data: int | None


class LeaderList(Contract):
    metric: LeaderMetric
    mode: LeaderMode = Field(description="`total` and `per90` for the counts; `mean` for the provider's rating.")
    min_minutes: int = Field(description="0 for a total; `min_minutes` of the answer for a rate or a mean.")
    entries: list[LeaderEntry]


class PlayerLeadersOut(Contract):
    version: Literal["player-leaders-v1"]
    competition: LeadersCompetition
    season: int
    matches: int = Field(description="Matches of the season with player statistics.")
    played: int = Field(description="All its finished matches.")
    unnamed: int = Field(description="The goals of the season nobody is named for, when its scorers are counted over every match.")
    lists: list[LeaderList] = Field(description="Each count in total and per 90, then the mean rating. A 0 has no place.")
    min_minutes: int
    rule: str = Field(description="«" + RULE_ES + "»")
    rating_label: str = Field(description="«" + RATING_ES + "»")
    source: str = Field(description="«" + SOURCE_ES + "»")
