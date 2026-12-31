"""C-23, the learning report of each Monday (IA-674; the owner's fifth decision of 31-dic-2026). For him alone: it has no public projection (``PRIVATE_ONLY``).

``GET /api/v1/admin/intelligence/learning``              the newest report
``GET /api/v1/admin/intelligence/learning?week=DATE``    the one of that Monday

HOW TO DRAW IT: ``head`` (the week and how many matches were unexpected), the conclusions in the order they come - five at most, each with the name of its rung, its sentence, its sample
and what comes next -, and ``moving``, one line. Every word comes written. ``questions`` is a table: the owner's eight questions, counted among the unexpected matches and among the others.
``unexpected`` is the list of those matches, the least likely first; each one opens its account (C-20 of the same ``fixture_id``). ``figures`` is the table behind the conclusions: of
everything the page said over the last four weeks, band by band and league by league, what it said and what happened, whether it kept its word (``away`` false) or not.

THE RUNGS (``rung``): ``observacion`` · ``se_repite`` / ``no_se_repite`` (looked at once more in new matches) · ``hipotesis`` · ``prueba`` · ``adelante`` · ``su_si`` · ``publicado`` ·
``seguimiento``. None of it moves a probability, a threshold or a pick.
"""

from __future__ import annotations

from datetime import date
from typing import ClassVar, Final, Literal

from pydantic import Field

from fbi.api.contracts.intelligence.base import (
    IntelligenceContract,
    IntelligenceModel,
    ItemList,
    UtcDatetime,
)
from fbi.api.contracts.intelligence.idea_picks import Match, Words
from fbi.api.contracts.intelligence.match_account import Score

Rung = Literal["observacion", "se_repite", "no_se_repite", "hipotesis", "prueba", "adelante", "su_si", "publicado", "seguimiento"]
QuestionKey = Literal["expulsiones", "bajas", "gol_temprano", "domino", "pocas_ocasiones", "senales", "cifra_inflada", "variable"]
Answer = Literal["dice_mas", "no_anade", "al_reves", "sin_respuesta"]
About = Literal["tramo", "liga", "idea", "once", "cronica", "inesperado"]
MOST: Final = 5


class Conclusion(IntelligenceModel):
    key: str = Field(description="What it is about; the same one while it moves up the ladder.")
    rung: Rung
    rung_text: Words
    text: Words
    sample: Words
    next: Words = Field(description="What comes next.")


class QuestionCount(IntelligenceModel):
    """How a question was answered on one side: of the matches in which it could be answered, how many said yes."""

    answered: int = Field(ge=0)
    yes: int = Field(ge=0)


class QuestionRow(IntelligenceModel):
    key: QuestionKey
    question: Words
    unexpected: QuestionCount
    others: QuestionCount


class FigureRow(IntelligenceModel):
    """A group of the things the page had said before their matches, over the last four weeks. None with fewer than 50 matches."""

    key: str
    about: About
    name: Words = Field(description="«Resultado, entre 60 y 70 %», the league by its name.")
    matches: int = Field(ge=0)
    said_pct: float
    happened_pct: float
    away: bool = Field(description="The difference is more than chance gives, once paid for every row that was looked at.")


class UnexpectedMatch(IntelligenceModel):
    """A match of the week in which something happened that the page had given 20 % or less."""

    match: Match
    score: Score = Field(description="Of the ninety minutes.")
    what: Words = Field(description="Of what happened, what the page gave least: «gana Preston».")
    pct: int = Field(ge=0, le=100, description="What the page gave it.")
    yes: list[QuestionKey] = Field(description="Which of the eight questions were answered with a yes. Facts of the match, never its cause.")


class FactRow(IntelligenceModel):
    """A kind of fact the reading uses for an idea: what the page gave to where it points, and how often it happened."""

    key: str
    name: Words
    answer: Answer
    answer_text: Words
    matches: int = Field(ge=0)
    said_pct: float
    happened_pct: float


class FactsLook(IntelligenceModel):
    """The two looks of ``SA-IA675-HECHOS`` at which facts of the reading say something the page's figure does not. Only in the report of the Monday that made one."""

    look: Literal[1, 2]
    matches: int = Field(ge=0)
    rows: list[FactRow]


class LearningReport(IntelligenceContract):
    """C-23, private projection."""

    CONTRACT_ID: ClassVar[str] = "C-23"
    CONTRACT_VERSION: ClassVar[str] = "1.0.0"
    PRIVATE_ONLY: ClassVar[bool] = True

    version: str = Field(pattern=r"^learning-report-v\d+$")
    week: date = Field(description="The Monday.")
    since: UtcDatetime
    until: UtcDatetime
    made_at: UtcDatetime
    head: Words
    conclusions: ItemList[Conclusion] = Field(description="Five at most.")
    moving: Words | None
    questions: list[QuestionRow]
    unexpected: ItemList[UnexpectedMatch] = Field(description="The matches of the week nobody expected, the least likely first.")
    figures: ItemList[FigureRow] = Field(description="The six questions in their order: by band, by league, the reading, the elevens, the chronicle and the unexpected. Empty while no group has 50 matches.")
    facts: FactsLook | None
    weeks: list[date] = Field(description="Every Monday that has a report, the newest first.")


__all__ = ["MOST", "LearningReport"]
