"""«La polla» (UX-563): a reader's groups, the scores they say, the table of each group and what each one said of a match that started."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import Field

from fbi.api.contracts.common import Contract, RoundName
from fbi.api.contracts.product import CompetitionBadge, TeamBadge
from fbi.customer.pools import LONGEST, SHORTEST, State
from fbi.statmath.score_game import MOST_GOALS, Move

MatchState = Literal["ahead", "closed", "live", "finished", "postponed", "void"]


class PoolScore(Contract):
    home: int = Field(ge=0, le=MOST_GOALS)
    away: int = Field(ge=0, le=MOST_GOALS)


class PoolHead(Contract):
    id: int
    name: str
    official: bool = Field(description="PrediGol's own, open to every reader: the page writes its name in the reader's language.")
    mine: bool = Field(description="The reader made it: they may name it again, put somebody out and close it.")
    competition: CompetitionBadge
    tournament: str | None = Field(description="Of a season with two champions, the one it follows («Apertura»).")
    round: str | None = Field(description="The only round it follows, as its competition labels it; null when it goes to the end.")
    round_name: RoundName | None = None
    state: State = Field(description="open; ended: its last match was played; closed: whoever made it ended it before.")
    predigol: bool = Field(description="PrediGol plays in it.")
    people: int = Field(description="The readers in it.")
    players: int = Field(description="The rows of its table: the readers and PrediGol.")


class PoolCard(PoolHead):
    place: int | None = Field(description="The reader's, once a match of it ended.")
    missing: int = Field(description="Its matches of the next seven days without a score of the reader's.")


class PoolMissing(Contract):
    count: int = Field(description="The matches of the next seven days, each once, without a score of the reader's in the groups they are in.")
    first_at: datetime = Field(description="When the first of them starts: until then it takes a score.")
    pool_id: int = Field(description="A group it counts in.")
    round: str | None = Field(description="Its round, for the page that opens there.")


class PoolOffer(PoolHead):
    code: str


class Pools(Contract):
    seen_as: str = Field(description="The name the others of a group see of the reader.")
    must_name: bool = Field(description="It says part of their address, or is one nobody may take: they choose another before they make a group or enter one.")
    missing: PoolMissing | None
    pools: list[PoolCard]
    official: PoolOffer | None = Field(description="PrediGol's own while it is going, for a reader who is not in it.")


class PoolTeams(Contract):
    home: TeamBadge
    away: TeamBadge


class PoolMatch(PoolTeams):
    fixture_id: int
    kickoff_at: datetime
    state: MatchState = Field(description="ahead: it takes scores. closed: its time came and it has not started. void: not decided on the pitch, "
                                          "worth nothing to anybody.")
    said: PoolScore | None = Field(description="The reader's.")
    score: PoolScore | None = Field(description="At ninety minutes once it finished; the goals so far while it is played.")
    points: int | None = Field(description="What the reader's was worth, once it finished.")


class PoolRound(Contract):
    round: str
    round_name: RoundName | None = None
    starts_at: datetime
    ends_at: datetime
    matches: int
    missing: int = Field(description="Still to start, without a score of the reader's.")
    finished: int


class PoolSheet(Contract):
    pool: PoolHead
    code: str = Field(description="What its link carries: /polla/i/{code}.")
    rounds: list[PoolRound]
    round: str | None = Field(description="The one the matches are of; null while it has no match.")
    matches: list[PoolMatch]


class PoolRow(Contract):
    place: int
    name: str
    me: bool
    predigol: bool
    points: int
    exact: int
    move: Move | None = Field(description="Against the table before the last round; null while there was none.")


class PoolLast(Contract):
    """The reader in the last round with a match that ended."""

    round: str
    round_name: RoundName | None = None
    points: int
    exact: int
    place: int


class PoolTable(Contract):
    pool: PoolHead
    code: str
    rounds: int = Field(description="With a match that ended, so far.")
    players: int
    rows: list[PoolRow] = Field(description="The first ones; the whole table in a group of readers.")
    me: PoolRow | None = Field(description="The reader's own row when it is not among them.")
    last: PoolLast | None


class PoolSaid(Contract):
    name: str
    me: bool
    predigol: bool
    said: PoolScore | None
    points: int | None


class PoolSplit(Contract):
    home: int
    draw: int
    away: int


class PoolGame(Contract):
    pool: PoolHead
    match: PoolMatch
    rows: list[PoolSaid]
    split: PoolSplit = Field(description="How many said each result, of the whole group.")


class PoolPerson(Contract):
    member: int
    name: str
    me: bool
    owner: bool
    out: bool = Field(description="Put out by whoever made the group: only they are told.")


class PoolPeople(Contract):
    pool: PoolHead
    code: str
    most: int | None = Field(description="How many fit; null in PrediGol's own.")
    people: list[PoolPerson] = Field(description="Empty in PrediGol's own.")


class PoolOption(Contract):
    competition: CompetitionBadge
    tournament: str | None
    round: str | None = Field(description="The next one to be played.")
    round_name: RoundName | None = None
    starts_at: datetime
    followed: bool = Field(description="One of the reader's competitions - or of the ones suggested, while they follow none.")


class PoolOptions(Contract):
    seen_as: str
    must_name: bool
    options: list[PoolOption]


class PoolInvite(Contract):
    name: str
    official: bool
    competition: CompetitionBadge
    tournament: str | None
    round: str | None
    round_name: RoundName | None = None
    state: State
    people: int
    predigol: bool
    full: bool
    teams: list[TeamBadge] = Field(description="Of its next matches, for the picture.")


class PoolIn(Contract):
    name: str = Field(min_length=1, max_length=200)
    competition_id: int = Field(ge=1, le=2**62)
    only_round: bool = Field(description="True: the next round to be played alone. False: to the end of the tournament.")
    predigol: bool = True


class PoolName(Contract):
    name: str = Field(min_length=1, max_length=200)


class PoolOut(Contract):
    out: bool


class PoolMade(Contract):
    id: int


class PoolGuess(Contract):
    fixture_id: int
    said: PoolScore


NAME_LENGTH = (SHORTEST, LONGEST)

__all__ = ["MatchState", "PoolCard", "PoolGame", "PoolGuess", "PoolHead", "PoolIn", "PoolInvite", "PoolLast", "PoolMade", "PoolMatch", "PoolMissing", "PoolName",
           "PoolOffer", "PoolOption", "PoolOptions", "PoolOut", "PoolPeople", "PoolPerson", "PoolRound", "PoolRow", "PoolSaid", "PoolScore",
           "PoolSheet", "PoolSplit", "PoolTable", "Pools"]
