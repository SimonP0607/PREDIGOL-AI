"""Every player of a competition season in one table, and the best rated of its latest round (UX-373; lámina J01, «Explorar» and
«Destacados», approved by the owner on 18-dic-2026).

``GET /competitions/{id}/season-players`` and ``GET /competitions/{id}/player-highlights`` answer them while ``FBI_PROFILES`` is on. The
figures are the season's sums of ``GET /competitions/{id}/player-leaders`` (BE-127), read with PrediGol's rule for the provider's NULL
(``fbi.people.player_sheet``, BE-125): null is a figure the season's sheets never measure, never a 0. The goals, the assists and the yellow
cards are the ones of the competition's page, counted over every match (IA-503). The rating is the provider's, shown as
it is: PrediGol neither computes it nor uses it. Nothing here is a forecast.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import Field

from fbi.api.contracts.common import Contract, TeamRef
from fbi.api.contracts.player_leaders import LeadersCompetition, PlayerPosition
from fbi.api.contracts.player_matches import RATING_ES, RULE_ES, SOURCE_ES

SEASON_PLAYERS_VERSION = "1.0.0"
PLAYER_HIGHLIGHTS_VERSION = "1.0.0"

SeasonSort = Literal["matches", "minutes", "goals", "assists", "shots_total", "shots_on_target", "shots_on_target_pct", "passes_key",
                     "dribbles_success", "yellow_cards", "rating"]


class SeasonPlayerRow(Contract):
    player_id: int
    name: str
    photo_url: str | None
    team: TeamRef | None = Field(description="The team of his latest appearance in the season.")
    position: PlayerPosition | None
    nationality: str | None = Field(description="The provider's English name of the country.")
    matches: int = Field(description="His appearances of the season (minutes > 0), of the matches with player statistics; so are his minutes and "
                                     "every figure but the goals, the assists and the yellow cards.")
    minutes: int
    goals: int | None = Field(description="Over every match of the season, as the competition's page counts them, when the season records them; "
                                          "so are the assists and the yellow cards.")
    assists: int | None
    shots_total: int | None
    shots_on_target: int | None
    shots_on_target_pct: float | None = Field(description="Of his shots, the share on target, over the matches that measure both (1 decimal).")
    passes_key: int | None
    dribbles_success: int | None
    yellow_cards: int | None
    rating: float | None = Field(description="The mean of the provider's ratings (2 decimals).")
    short_sample: bool = Field(description="Under `min_minutes` minutes: a share or a mean of his is drawn in grey.")


class NationalityChoice(Contract):
    name: str
    players: int


class SeasonPlayersOut(Contract):
    version: Literal["season-players-v1"]
    competition: LeadersCompetition
    season: int
    matches: int = Field(description="Matches of the season with player statistics.")
    played: int = Field(description="All its finished matches. Under four in five with player statistics there is no season to give: 404.")
    sort: SeasonSort
    rows: list[SeasonPlayerRow] = Field(description="The page asked; `meta.total` counts the players the filters keep.")
    teams: list[TeamRef] = Field(description="The season's teams, by name: the choices of the team filter.")
    nationalities: list[NationalityChoice] = Field(description="The nationalities of the season's players: the choices of that filter.")
    min_minutes: int
    rule: str = Field(description="«" + RULE_ES + "»")
    rating_label: str = Field(description="«" + RATING_ES + "»")
    source: str = Field(description="«" + SOURCE_ES + "»")


class PlayerHighlight(Contract):
    rank: int = Field(description="Its place by rating; equal ratings share it.")
    player_id: int
    name: str
    photo_url: str | None
    position: PlayerPosition | None
    team: TeamRef
    rating: float
    minutes: int
    fixture_id: int
    kickoff_at: datetime
    home: TeamRef
    away: TeamRef
    goals_home: int | None
    goals_away: int | None
    goals: int | None = Field(description="Of this match, as the provider wrote it; null: nothing written.")
    assists: int | None
    shots_total: int | None
    shots_on_target: int | None
    passes_key: int | None
    saves: int | None
    clean_sheet: bool = Field(description="A goalkeeper with 60 minutes or more in a match in which his rival did not score.")


class PlayerHighlightsOut(Contract):
    version: Literal["player-highlights-v1"]
    competition: LeadersCompetition
    season: int
    round: str | None = Field(description="The round, in the provider's words. Null: the provider names none.")
    matches: int = Field(description="Its matches already played with ratings.")
    entries: list[PlayerHighlight] = Field(description="The best rated of those matches, up to 22.")
    rating_label: str = Field(description="«" + RATING_ES + "»")
    source: str = Field(description="«" + SOURCE_ES + "»")
