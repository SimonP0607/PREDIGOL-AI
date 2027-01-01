"""The champion of a competition (UX-629): who won its last final, and how."""

from __future__ import annotations

from datetime import datetime

from pydantic import Field

from fbi.api.contracts.center import TieDecidedBy
from fbi.api.contracts.common import Contract, TeamRef
from fbi.api.contracts.player_leaders import LeadersCompetition
from fbi.api.contracts.round_recap import RecapMatch, RecapNext


class FinalScore(Contract):
    champion: int
    runner_up: int


class ChampionOut(Contract):
    """The last final that gave a title in the competition. Football and nothing else: no price and no pick."""

    version: str
    competition: LeadersCompetition
    season: int
    round: str = Field(description="The final's label, as its matches carry it: «Clausura - Final» is the title of a tournament of the season.")
    champion: TeamRef
    runner_up: TeamRef
    decided_by: TieDecidedBy
    goals: FinalScore | None = Field(
        description="The goals of the whole final, extra time in and the shoot-out out. Null where nothing is added up: a replay, a series.")
    shootout: FinalScore | None = Field(description="Only when it was decided by it.")
    matches: list[RecapMatch] = Field(description="Its matches, in the order they were played, each with the forecast it had.")
    next: RecapNext | None = Field(description="The round that comes, the first of the competition still to be played.")


__all__ = ["ChampionOut", "FinalScore"]
