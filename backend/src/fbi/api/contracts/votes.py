"""«¿Quién gana?» (UX-527): a reader's vote in a match and, once they voted, what the others think."""

from __future__ import annotations

from pydantic import Field

from fbi.api.contracts.common import Contract
from fbi.customer.votes import Choice


class VoteSplit(Contract):
    """Of 1, how much goes to each result at ninety minutes."""

    home: float = Field(ge=0, le=1)
    draw: float = Field(ge=0, le=1)
    away: float = Field(ge=0, le=1)


class VoteReaders(Contract):
    total: int
    split: VoteSplit | None = Field(description="Null with fewer votes than ``needed``: a share of a handful says nothing.")
    needed: int


class VoteViews(Contract):
    readers: VoteReaders
    predigol: VoteSplit | None = Field(description="Its forecast as the page shows it - once the match started, the last one before. Null without one.")
    houses: VoteSplit | None = Field(description="What their prices imply, without the margin. Only before the match, and never to a reader who "
                                                 "chose to see no prices.")


class VoteDuel(Contract):
    """The reader against PrediGol, in the matches both said something of."""

    votes: int = Field(description="The matches the reader voted in, finished or not.")
    compared: int = Field(description="Finished, and with a forecast of PrediGol's when they started.")
    reader: int = Field(description="Of those, how many the reader got right.")
    predigol: int = Field(description="And how many its likeliest result was the one.")
    needed: int = Field(description="From how many compared it is told.")


class MatchVote(Contract):
    fixture_id: int
    open: bool = Field(description="It has not started: it takes votes.")
    mine: Choice | None
    views: VoteViews | None = Field(description="Null while the reader could still vote and has not: nobody copies.")
    result: Choice | None = Field(description="At ninety minutes, once it finished.")
    predigol: Choice | None = Field(description="PrediGol's likeliest result when it started, once it finished.")
    duel: VoteDuel


class VoteIn(Contract):
    choice: Choice


__all__ = ["MatchVote", "VoteDuel", "VoteIn", "VoteReaders", "VoteSplit", "VoteViews"]
