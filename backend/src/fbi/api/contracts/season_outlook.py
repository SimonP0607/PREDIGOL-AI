"""How the season of a competition ends (UX-635): in how many of a hundred seasons played out from here each club ends in each line of its table."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import Field

from fbi.api.contracts.common import Contract, TeamRef
from fbi.api.contracts.player_leaders import LeadersCompetition

LineKind = Literal["champion", "next_phase", "playoff_place", "promotion", "continental", "relegation_playoff", "relegation", "eliminated"]
DecidedBy = Literal["table", "split", "knockout"]


class LineLabel(Contract):
    es: str
    en: str


class OutlookLine(Contract):
    """What a place of the table gives: one column of it."""

    kind: LineKind
    label: LineLabel
    first: int | None = Field(description="The first place that gives it; null where a play-off after the table decides it.")
    last: int | None
    conditional: bool = Field(description="The place gives it unless something outside the table moves it: who wins a cup, a condition of the regulation.")
    by: DecidedBy = Field(description="What decides it: the table, the table at the end of a league that splits into groups, or the knock-outs after it.")


class OutlookShare(Contract):
    share: float | None = Field(description="From 0 to 1. Null: nothing is said of it.")
    decided: Literal["in", "out"] | None = Field(description="Proved by the results, whatever happens next. A share of 1 or 0 proves nothing.")


class OutlookPoints(Contract):
    low: int = Field(description="It ends between ``low`` and ``high`` eight times of ten.")
    mid: int
    high: int


class OutlookNext(Contract):
    """Its next match, and the shares of the same lines after each result of it."""

    match_id: int
    kickoff_at: datetime
    home: bool
    rival: TeamRef
    win: list[float | None] | None = Field(description="In the order of the table's lines. Null: that result almost never comes out.")
    draw: list[float | None] | None
    loss: list[float | None] | None


class OutlookTeam(Contract):
    team: TeamRef
    place: int | None = Field(description="Null before its first match.")
    points: int
    played: int
    left: int
    second_team: bool = Field(description="A club's second team, which cannot go up: its place passes to the next one.")
    lines: list[OutlookShare] = Field(description="In the order of the table's lines.")
    places: list[float] | None = Field(description="The share of each place, from the first to the last.")
    ends_with: OutlookPoints | None
    next: OutlookNext | None


class RaceClub(Contract):
    team_id: int
    shares: list[float | None] = Field(description="Of being champion, one for each day of the race.")


class OutlookRace(Contract):
    days: list[date]
    clubs: list[RaceClub]


class OutlookRecord(Contract):
    """The measure of what the page says of its first club: of every club given about as much in seasons the count had not seen, how many did it."""

    low: int
    high: int
    happened: float = Field(description="Of a hundred.")
    seasons: int
    leagues: int


class OutlookTable(Contract):
    key: str
    name: str
    group: str | None
    has_split: bool = Field(description="A league that splits into groups, already split.")
    played: int
    left: int
    lines: list[OutlookLine]
    teams: list[OutlookTeam] = Field(description="By their place now.")
    race: OutlookRace | None = Field(description="The line of the season of the clubs with most of the title; null with fewer than two days, or no share of it.")
    record: OutlookRecord | None


class SeasonOutlookOut(Contract):
    version: str
    competition: LeadersCompetition
    season: int
    as_of: datetime = Field(description="What was known then.")
    seasons_played: int = Field(description="How many times the matches left were played out.")
    tables: list[OutlookTable]
