"""«Qué le sirve» (UX-532): where a club can end the round by what it does in its match, and what it needs of the others. Points and places: no
price, no forecast and no probability."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import Field

from fbi.api.contracts.center import TableRow
from fbi.api.contracts.common import Contract, RoundName
from fbi.api.contracts.product import CompetitionBadge, TeamBadge


class NeedsMatch(Contract):
    fixture_id: int
    kickoff_at: datetime
    status_group: str = Field(description="scheduled or live: a match that is over is in the table already.")
    home: TeamBadge
    away: TeamBadge


class NeedsWish(Contract):
    """What the club needs of another match to end as high as it can."""

    fixture_id: int = Field(description="One of ``others``.")
    results: list[Literal["home", "draw", "away"]] = Field(min_length=1, max_length=2, description="Any of these serves.")


class NeedsReach(Contract):
    """Where one result of its match leaves the club when the round is over, whatever the goals are."""

    points: int
    best: int = Field(ge=1)
    worst: int = Field(ge=1)
    wishes: list[NeedsWish] = Field(description="What takes it to ``best``; empty when no other match changes its place.")
    level: list[int] = Field(description="At ``best``, the clubs (``rows``) it would be level with on points: the tie-break decides.")


class TeamNeeds(Contract):
    team: TeamBadge
    competition: CompetitionBadge
    round: str | None = Field(description="The provider's label of the round, as every match carries it.")
    round_name: RoundName | None = Field(default=None, description="Its name when the label is not it, as in ``MatchSummary``.")
    match: NeedsMatch
    rank: int = Field(ge=1, description="Its place today.")
    rows: list[TableRow] = Field(description="Its table, with the points of every match that is over.")
    zones_reviewed: bool = Field(description="As in ``StandingsTable``.")
    win: NeedsReach
    draw: NeedsReach
    loss: NeedsReach
    others: list[NeedsMatch] = Field(description="The matches a wish names, in the order they are played.")


class MatchNeeds(Contract):
    """The same for the two clubs of a match; null for one that has no table, or nothing to tell yet."""

    fixture_id: int
    home: TeamNeeds | None
    away: TeamNeeds | None
