"""El reto del día (UX-526): a hidden player, told by his clubs. What is still closed is never sent: only that it is, and what opens it."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import Field

from fbi.api.contracts.common import Contract

ChallengeState = Literal["open", "solved", "lost"]
ChallengeOpens = Literal["miss", "last"]


class ChallengeClub(Contract):
    id: int | None = Field(description="PrediGol's team; null when it is not one of them.")
    name: str
    logo_url: str | None


class ChallengeStop(Contract):
    """A club he was at, in order: the first one at the top, today's at the end."""

    since: int | None = Field(description="The year he arrived; null when he was already there as far back as it is known.")
    club: ChallengeClub | None = Field(description="Null while it is closed.")
    opens: ChallengeOpens | None = Field(description="What opens it: a miss, or the last one (``last``: his club today). Null once open.")


class ChallengePlayer(Contract):
    id: int
    name: str
    country: str | None
    photo_url: str | None


class ChallengeName(Contract):
    """A player to say: his name and what tells him from another of the same one."""

    id: int
    name: str
    country: str | None
    born: int | None = Field(description="The year.")


class ChallengeMiss(Contract):
    id: int
    name: str


class ChallengeRecord(Contract):
    """The games the reader played to the end."""

    streak: int = Field(description="Days in a row, up to today or, while today's is still to play, to yesterday.")
    played: int
    solved: int
    mean_tries: float | None = Field(description="Of the ones solved; null with none.")


class Challenge(Contract):
    number: int = Field(ge=1, description="1 the first day there was one.")
    day: date = Field(description="Colombia's.")
    next_at: datetime = Field(description="When the next one comes out: Colombia's midnight.")
    tries: int
    state: ChallengeState
    position: str
    age: int
    country: str | None = Field(description="Null until the first miss.")
    stops: list[ChallengeStop]
    missed: list[ChallengeMiss] = Field(description="The players the reader said that were not him, in order.")
    tries_used: int
    answer: ChallengePlayer | None = Field(description="Who he was: only once the game ended.")
    record: ChallengeRecord


class ChallengeGuess(Contract):
    day: date = Field(description="The day of the game on the screen: one left open past midnight is not the new day's.")
    player_id: int = Field(ge=1, le=2**62)


__all__ = ["Challenge", "ChallengeClub", "ChallengeGuess", "ChallengeMiss", "ChallengeName", "ChallengeOpens", "ChallengePlayer", "ChallengeRecord",
           "ChallengeState", "ChallengeStop"]
