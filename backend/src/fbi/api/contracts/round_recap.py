"""«Así quedó la fecha» (UX-625): what a match day of a league came to."""

from __future__ import annotations

from datetime import datetime

from pydantic import Field

from fbi.api.contracts.common import Contract, Score, TeamRef
from fbi.api.contracts.matches import ListForecast
from fbi.api.contracts.player_leaders import LeadersCompetition, PlayerPosition


class RecapMatch(Contract):
    """A match of the match day, with its result and what was said of it before. Football and nothing else: no price and no pick."""

    id: int
    kickoff_at: datetime
    home: TeamRef
    away: TeamRef
    score: Score
    forecast: ListForecast | None = Field(
        description="The result forecast it had before its kick-off, as the lists give it; null: there was none a reader may see.")


class RecapMove(Contract):
    """A club whose place in its table is not the one it had before the match day."""

    team: TeamRef
    before: int = Field(description="Its place with every result but the match day's.")
    after: int = Field(description="Its place with them.")


class RecapLead(Contract):
    """Who leads the table of the stage after the match day, and who led it before. Only where the stage has one table: with groups or
    conferences nobody leads them all."""

    leader: TeamRef
    points: int
    second: TeamRef
    gap: int = Field(description="Points between the first and the second; 0: level, and the regulation tells them apart.")
    before: TeamRef = Field(description="Who was first before the match day.")
    gap_before: int = Field(description="Points between the first and the second then.")
    stage_over: bool = Field(description="Every match of the stage is decided: nothing of its table can change.")
    champion: bool = Field(description="The stage is over and, by the regulation, its first place is the title.")


class RecapPlayer(Contract):
    player_id: int
    name: str
    photo_url: str | None
    position: PlayerPosition
    team: TeamRef
    rating: float = Field(description="The rating of his match, from 1 to 10, as it is stored: PrediGol does not compute it.")
    minutes: int
    goals: int | None
    assists: int | None
    fixture_id: int


class RecapEleven(Contract):
    """The best rated of the match day, a goalkeeper and ten more in the shape that adds up the highest ratings."""

    formation: str = Field(description="«4-3-3»: defenders, midfielders and forwards.")
    players: list[RecapPlayer] = Field(description="The goalkeeper first, then each line, the highest rated first.")


class RecapNext(Contract):
    round: str
    matchday: int | None
    first_at: datetime
    matches: int


class RoundRecapOut(Contract):
    version: str
    competition: LeadersCompetition
    season: int
    round: str = Field(description="The provider's label, as every match carries it.")
    matchday: int
    first_at: datetime
    last_at: datetime
    matches: list[RecapMatch] = Field(description="Its decided matches, in the order they were played.")
    moved: int = Field(description="Matches of the match day still to be played: put off to another week, or called off.")
    moves: list[RecapMove] | None = Field(
        description="The clubs that changed place with it, the biggest change first. Null: the table before it cannot be told (no regulation "
                    "on file for the season).")
    lead: RecapLead | None
    eleven: RecapEleven | None = Field(description="Null while too few of its matches have their ratings.")
    next: RecapNext | None = Field(description="The match day that comes: its first match still to be played.")
