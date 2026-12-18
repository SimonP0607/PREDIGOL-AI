"""The leaders of a competition season that the provider does not list, computed from the match sheets (fase 0 del módulo Jugadores;
BE-127).

Version 1.0.0: ``GET /competitions/{id}/player-leaders`` answers it while ``FBI_PROFILES`` is on. Shots, shots on target, key passes,
dribbles and the provider's mean rating, each in total and per 90 minutes. Goals, assists and cards are the provider's own lists
(``/players/topscorers``…, the competition's page): not repeated here. Every sheet is read with PrediGol's rule for the provider's NULL
(``fbi.people.player_sheet``, BE-125). A rate per 90 or a mean rating needs ``min_minutes`` minutes, so a substitute with 30 minutes does
not top the list. Nothing here is a forecast.
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from fbi.api.contracts.common import Contract, TeamRef
from fbi.api.contracts.player_matches import RATING_ES, RULE_ES, SOURCE_ES

PLAYER_LEADERS_VERSION = "1.0.0"

LeaderMetric = Literal["shots_total", "shots_on_target", "passes_key", "dribbles_success", "rating"]
LeaderMode = Literal["total", "per90", "mean"]


class LeadersCompetition(Contract):
    id: int
    name: str
    country: str | None


class LeaderEntry(Contract):
    rank: int = Field(description="Its place; equal values share it (1, 2, 2, 4).")
    player_id: int
    player_name: str
    team: TeamRef | None = Field(description="The team of his latest appearance in the season.")
    value: float = Field(description="The total, the rate per 90 (3 decimals) or the mean rating (2 decimals).")
    matches_with_data: int = Field(description="His appearances that measure the figure (for the rating, the rated ones).")
    minutes_with_data: int


class LeaderList(Contract):
    metric: LeaderMetric
    mode: LeaderMode = Field(description="`total` and `per90` for the counts; `mean` for the provider's rating.")
    min_minutes: int = Field(description="0 for a total; `min_minutes` of the answer for a rate or a mean.")
    entries: list[LeaderEntry]


class PlayerLeadersOut(Contract):
    version: Literal["player-leaders-v1"]
    competition: LeadersCompetition
    season: int
    matches: int = Field(description="Matches of the season with player statistics read.")
    lists: list[LeaderList] = Field(description="Shots, shots on target, key passes and dribbles in total and per 90, then the mean rating.")
    min_minutes: int
    rule: str = Field(description="«" + RULE_ES + "»")
    rating_label: str = Field(description="«" + RATING_ES + "»")
    source: str = Field(description="«" + SOURCE_ES + "»")
