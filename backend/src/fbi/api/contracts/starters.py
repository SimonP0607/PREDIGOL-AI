"""What each man of the official line-ups will do in the match (IA-600): the chance that he scores, gives an assist, has shots on target, commits fouls or sees a
card, as PrediGol said it before the kick-off (IA-584). No price: today one house alone prices the players, and the owner's rule asks for three."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

StarterStat = Literal["goals", "assists", "shots_on", "fouls", "cards"]


class StarterLine(BaseModel):
    model_config = ConfigDict(frozen=True)

    stat: StarterStat = Field(description="goals, assists, shots_on (shots on target), fouls (the ones he commits) or cards (a yellow or a red).")
    at_least: int = Field(ge=1, le=9, description="How many he has to reach: 1 is «one or more», 2 «two or more».")
    probability: float = Field(ge=0, le=1)
    pct: int = Field(ge=0, le=100, description="The same, as a whole percentage. Under half a point it is 0: the page says «<1 %».")


class StarterChances(BaseModel):
    model_config = ConfigDict(frozen=True)

    provider_player_id: int = Field(description="The same number his line-up entry carries (GET /matches/{id}/center): what the page joins them by.")
    player_id: int | None = Field(description="core.players id when the player is known to us.")
    name: str
    position: Literal["G", "D", "M", "F"] | None = None
    lines: list[StarterLine] = Field(description="Only the lines that passed their test against matches already played, in a fixed order: goals, assists, shots on "
                                                 "target, fouls, cards; the lower number first.")


class MatchStarters(BaseModel):
    model_config = ConfigDict(frozen=True)

    fixture_id: int
    said_at: datetime | None = Field(default=None, description="When it was said, always before the kick-off. A corrected line-up is said again.")
    home: list[StarterChances] = Field(default_factory=list)
    away: list[StarterChances] = Field(default_factory=list)
