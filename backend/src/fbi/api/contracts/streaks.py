"""Rachas (UX-522): what the teams that play soon have been repeating. Counts of what already happened: no price and no forecast."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import Field

from fbi.api.contracts.common import Contract
from fbi.api.contracts.product import CompetitionBadge, TeamBadge
from fbi.statmath.streaks import Family, Key

StreakWindow = Literal["today", "tomorrow", "week"]


class StreakCompetition(CompetitionBadge):
    provider_league_id: int
    priority_group: int = Field(ge=1, le=4, description="As in the list of competitions (``CompetitionRef.priority_group``): 1 the most followed.")


class StreakLine(Contract):
    """One thing a team has been repeating. The web words it from ``key`` (streaks.kind.<key>)."""

    key: Key
    family: Family
    count: int = Field(ge=1, description="How many matches in a row, up to its last one.")
    open_ended: bool = Field(description="It goes back as far as what is read: «más de N».")
    last: str = Field(max_length=10, pattern=r"^[10-]*$",
                      description="Its last ten official matches, the oldest first: ``1`` it happened, ``0`` it did not, ``-`` not known.")
    league_rate: float | None = Field(default=None, ge=0, le=1,
                                      description="How often it happens in its league over the last year; null with few matches or no league.")


class StreakAlso(Contract):
    """Another run of the same team: said when the first is opened."""

    key: Key
    count: int
    open_ended: bool


class StreakNext(Contract):
    fixture_id: int
    kickoff_at: datetime
    home: bool = Field(description="The team plays at home.")
    rival: TeamBadge
    competition_id: int = Field(description="One of the board's ``leagues``.")


class StreakTeam(Contract):
    team: TeamBadge
    league_id: int | None = Field(description="Its league, one of the board's ``leagues``; null for a national side.")
    next: StreakNext
    main: StreakLine = Field(description="The one least seen in its league.")
    more: list[StreakAlso] = Field(description="The others it arrives with, in the same order.")


class StreakEnded(Contract):
    """A run its last match put an end to."""

    team: TeamBadge
    key: Key
    count: int
    open_ended: bool
    fixture_id: int
    kickoff_at: datetime
    rival: TeamBadge
    scored: int = Field(description="At ninety minutes, the team first.")
    conceded: int


class StreakBoard(Contract):
    window: StreakWindow
    today: int = Field(description="Teams with a run that play today, in the reader's time zone.")
    tomorrow: int
    week: int = Field(description="In the next seven days, today included.")
    teams: list[StreakTeam] = Field(description="The longest run first.")
    leagues: list[StreakCompetition] = Field(description="The competitions those teams play in, named once.")
    ended: list[StreakEnded] = Field(description="The ones that ended in the last day and a half, of the leagues most followed first and the "
                                                 "longest of each; at most eight.")


class StreakMatch(Contract):
    """One of its last matches, at ninety minutes."""

    fixture_id: int
    kickoff_at: datetime
    home: bool
    rival: TeamBadge
    scored: int
    conceded: int
    scored_first: int | None = Field(description="At half time; null when it is not known.")
    conceded_first: int | None
    corners: int | None = Field(description="Of the two teams.")
    happened: bool | None = Field(description="Whether the run's thing happened in it.")


class StreakDetail(Contract):
    """The matches of a team's run, the newest first, and the one in which it did not happen."""

    team: TeamBadge
    key: Key
    count: int
    open_ended: bool
    matches: list[StreakMatch] = Field(description="The run's, eleven at most, and the last one before it.")


class StreakSide(Contract):
    team: TeamBadge
    lines: list[StreakLine] = Field(description="The one least seen first; empty when it repeats nothing.")


class MatchStreaks(Contract):
    fixture_id: int
    home: StreakSide
    away: StreakSide


class StreakHighlight(Contract):
    """Inicio's line: one team that plays today with a run - the reader's if there is one - and how many more there are."""

    team: StreakTeam | None
    mine: bool
    today: int


__all__ = ["MatchStreaks", "StreakAlso", "StreakBoard", "StreakCompetition", "StreakDetail", "StreakEnded", "StreakHighlight", "StreakLine", "StreakMatch",
           "StreakNext", "StreakSide", "StreakTeam", "StreakWindow"]
