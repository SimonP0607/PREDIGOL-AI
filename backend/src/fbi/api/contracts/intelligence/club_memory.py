"""C-21 and C-22, the memory of a club (IA-673; the owner's fourth decision of 31-dic-2026). For him alone: neither has a public projection (``PRIVATE_ONLY``).

``GET /api/v1/admin/intelligence/teams/{team_id}/memory``       C-21, the sheets of a club: one a competition, of the season it is playing
``GET /api/v1/admin/intelligence/matches/{fixture_id}/memory``  C-22, what the memory of the two sides leaves for the chronicle of a match: their last match, their tendencies and,
                                                               counted as they are, the lines that touch this one

HOW TO DRAW A SHEET: its eight blocks in the order they come, each a table of its lines: ``label``, ``told`` (what was counted), ``usual`` (the same in its league), ``sample`` and
``tag_text``. Every word comes written.

THE FOUR WORDS (``tag``). ``tendencia`` is said only of a kind of line that was proved to go on - today the chances a club makes and the ones it allows -, and ``proven`` says how much
of it stays. ``indicio``: it stands apart from its league, and that kind of line does not go on, or one half of its matches does not say so: it is told as it was counted and never
called a tendency. ``normal`` and ``sin_muestra``. Null: a line that is only counted. None of it moves a probability.
"""

from __future__ import annotations

from typing import ClassVar, Final, Literal

from pydantic import Field, model_validator

from fbi.api.contracts.intelligence.base import (
    IntelligenceContract,
    IntelligenceModel,
    ItemList,
    Missing,
    UtcDatetime,
    _absent,
)
from fbi.api.contracts.intelligence.idea_picks import Competition, Match, Words
from fbi.api.contracts.intelligence.stats_profile import Ref

BlockKey = Literal["rivales", "casa_fuera", "mercados", "condiciones", "tecnico", "ataque_defensa", "ausencias", "lo_esperado"]
Tag = Literal["tendencia", "indicio", "normal", "sin_muestra"]
SentenceKind = Literal["ultimo_partido", "tendencia", "conteo"]
BLOCKS: Final = 8


class MemoryLine(IntelligenceModel):
    code: str = Field(pattern=r"^[a-z][a-z0-9_]*$", description="Which line it is; the same one of every club.")
    label: Words
    told: Words = Field(description="What was counted, in a sentence.")
    usual: Words | Missing = Field(description="The same thing in its league, over the same days.")
    sample: int = Field(ge=0, description="Matches behind it.")
    tag: Tag | None
    tag_text: Words | None
    proven: Words | None = Field(description="Of a tendency: how much of what stands out stays in the next ten matches of a club.")

    @model_validator(mode="after")
    def _a_tendency_is_proved(self) -> MemoryLine:
        if (self.tag == "tendencia") != (self.proven is not None):
            raise ValueError("a line is called a tendency exactly when its kind was proved to go on")
        return self


class MemoryBlock(IntelligenceModel):
    key: BlockKey
    title: Words
    note: Words | None
    lines: ItemList[MemoryLine]


class SeasonBefore(IntelligenceModel):
    season: int
    matches: int = Field(ge=0)
    counts: bool = Field(description="Whether it is behind the words of this sheet, weighed by how long ago it was. The counts are of this season; a block that takes both says so in its note.")
    text: Words | None = Field(description="Why it does not count, when it had matches and does not.")


class ClubSheet(IntelligenceModel):
    competition: Competition
    season: int
    version: str = Field(pattern=r"^club-sheet-v\d+$")
    as_of: UtcDatetime = Field(description="The kick-off of the last match of the competition it knows.")
    made_at: UtcDatetime
    matches: int = Field(ge=0)
    record: Words
    before: SeasonBefore
    blocks: list[MemoryBlock] = Field(min_length=BLOCKS, max_length=BLOCKS)


class ClubMemory(IntelligenceContract):
    """C-21, private projection."""

    CONTRACT_ID: ClassVar[str] = "C-21"
    CONTRACT_VERSION: ClassVar[str] = "1.0.0"
    PRIVATE_ONLY: ClassVar[bool] = True

    team: Ref
    sheets: ItemList[ClubSheet] = Field(description="The competition with most matches first.")


class LastMatch(IntelligenceModel):
    fixture_id: int
    kickoff_at: UtcDatetime
    competition: str
    rival: Ref
    at_home: bool
    own: int = Field(ge=0, description="Its goals, extra time included.")
    theirs: int = Field(ge=0)
    unexpected: bool | Missing = Field(description="Whether something the page gave 20 % or less happened in it; missing when the match has no account.")


class MemorySentence(IntelligenceModel):
    kind: SentenceKind
    text: Words


class SideMemory(IntelligenceModel):
    team: Ref
    last: LastMatch | Missing = Field(description="Its last match of any competition, when it was in the last forty-five days.")
    sentences: ItemList[MemorySentence]


class Meeting(IntelligenceModel):
    """The last time the two met (IA-705), whoever was at home then: how it ended and, when it has its account, what the page had seen before it and what the two did in it."""

    fixture_id: int
    kickoff_at: UtcDatetime
    competition: str
    home: Ref = Field(description="Who was at home then.")
    away: Ref
    home_goals: int = Field(ge=0, description="Extra time included.")
    away_goals: int = Field(ge=0)
    unexpected: bool | Missing = Field(description="Whether something the page gave 20 % or less happened in it; missing when the match has no account.")
    sentences: list[Words] = Field(min_length=1, description="Facts, in order: how it ended; whom the page saw as the favourite; what was not expected of it; what the chances of each were worth.")


class MatchMemory(IntelligenceContract):
    """C-22, private projection."""

    CONTRACT_ID: ClassVar[str] = "C-22"
    CONTRACT_VERSION: ClassVar[str] = "1.1.0"
    PRIVATE_ONLY: ClassVar[bool] = True

    match: Match
    between: Meeting | None = Field(default=None, exclude_if=_absent, description=(
        "1.1.0 (IA-705). The last time the two met - a friendly only when they met in nothing else -; absent when it was not in the last year. When it is also the last match of a side, that side does not tell it again among its "
        "``sentences``; its ``last`` still names it."))
    home: SideMemory
    away: SideMemory


__all__ = ["ClubMemory", "MatchMemory"]
