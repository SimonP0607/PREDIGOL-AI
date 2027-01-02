"""C-23, the learning report of each Monday (IA-674; the owner's fifth decision of 31-dic-2026). For him alone: it has no public projection (``PRIVATE_ONLY``).

``GET /api/v1/admin/intelligence/learning``              the newest report
``GET /api/v1/admin/intelligence/learning?week=DATE``    the one of that Monday

HOW TO DRAW IT: ``head`` (the week and how many matches were unexpected), the conclusions in the order they come - five at most, each with the name of its rung, its sentence, its sample
and what comes next -, and ``moving``, one line. Every word comes written. ``questions`` is a table: the owner's eight questions, counted among the unexpected matches and among the others.
``unexpected`` is the list of those matches, the least likely first; each one opens its account (C-20 of the same ``fixture_id``). ``figures`` is the table behind the conclusions: of
everything the page said over the last four weeks, band by band and league by league, what it said and what happened, whether it kept its word (``away`` false) or not.

SINCE 1.1.0 (IA-724), two tables more. ``tests`` comes every Monday: the tests that wait for a sample, each with how many it has of the ones it asks for, and what it answered once it has;
none says how it is going while it waits. ``risks`` comes in the first report of each month, from February to July of 2027: the twenty-two risks of a pick measured in new matches. Draw it
as a table in the order it comes, grouped by ``about``: the name, what it takes of every hundred staked with its two ends, how many times more the houses move, how the unit counts it
(``counted``) and the words of its answer. The ones with ``answer`` ``quita`` or ``suma``, or with ``moves_more``, are the news of the table.

SINCE 1.2.0 (IA-727), ``lab`` comes every Monday: the parlay laboratory. Its sixteen questions, each with what it supposed, where it stands and how far it is - none says how it is going while
it waits -; and a table of how each kind of combination went in the last sixty days, grouped by ``by``: how many selections, what they pay, which markets, one day or several. Of each, what the
houses expected to be won, what was won, and of every hundred staked what was lost beside what the odds announced. A row without ``enough`` is to be dimmed: it is only an observation.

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
    _absent,
)
from fbi.api.contracts.intelligence.idea_picks import Match, Words
from fbi.api.contracts.intelligence.match_account import Score

Rung = Literal["observacion", "se_repite", "no_se_repite", "hipotesis", "prueba", "adelante", "su_si", "publicado", "seguimiento"]
QuestionKey = Literal["expulsiones", "bajas", "gol_temprano", "domino", "pocas_ocasiones", "senales", "cifra_inflada", "variable"]
Answer = Literal["dice_mas", "no_anade", "al_reves", "sin_respuesta"]
About = Literal["tramo", "liga", "idea", "once", "cronica", "inesperado"]
Stands = Literal["en_marcha", "pasa", "no_pasa", "sin_respuesta", "contestada"]
Risk = Literal["data_grade", "few_stats", "season_start", "old_figure", "few_houses", "houses_apart", "high_margin", "price_rising", "over_houses", "models_apart", "league_missing",
               "own_absence", "rival_absence", "rumours", "gaps", "doubts", "next_match", "short_rest", "cup", "low_league", "long_odds", "league_losing"]
Weighs = Literal["quita", "suma", "no_pesa", "sin_respuesta"]
LabState = Literal["en_marcha", "sustentada", "al_reves", "no_sustentada", "sin_un_lado"]
LabBy = Literal["selecciones", "cuota", "mercado", "dias"]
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


class ForwardTest(IntelligenceModel):
    """A test that only matches still to be played can answer: how many it has, and what it answered once it had them."""

    code: str = Field(description="Its protocol, in lower case; the same one every Monday.")
    name: Words
    state: Stands
    state_text: Words
    have: int = Field(ge=0)
    asked: int = Field(ge=1, description="What its next look asks for, or what its last one asked.")
    have_text: Words = Field(description="«116 de 400 partidos»; of one that has them and not its days yet, «1.240 partidos, en 9 de los 14 días que pide»; of one that answered, «400 partidos».")


class Ends(IntelligenceModel):
    """A measure with the two ends of its interval of 95 %."""

    value: float
    low: float
    high: float


class RiskRow(IntelligenceModel):
    """A risk of a pick: the selections that had it beside the ones that did not. A measure is null while there are fewer than sixty on a side."""

    code: Risk
    about: Words = Field(description="Which of his kinds of risk it is: «Mercado», «Noticias»…")
    name: Words
    with_it: int = Field(ge=0)
    without: int = Field(ge=0)
    takes: Ends | None = Field(description="Of every hundred staked, what the price ends up worth more (or less, under 0) than the unit already counted.")
    moves: Ends | None = Field(description="How many times as much that worth changes until the match: 1.5 is half as much again.")
    misses: Ends | None = Field(description="In points: how much more (or less, under 0) than we said it comes true. It is shown and decides nothing.")
    answer: Weighs
    answer_text: Words
    moves_more: bool = Field(description="For sure, what the houses say moves more with it.")
    counted: Words | None = Field(description="How the unit of a pick counts it today; null where it does not.")


class RisksLook(IntelligenceModel):
    """A monthly look at the risks of a pick. Only in the report that made one."""

    look: int = Field(ge=1)
    of: int = Field(ge=1)
    sample: Words = Field(description="«1.040 selecciones de 880 partidos».")
    rows: list[RiskRow]


class LabQuestion(IntelligenceModel):
    """A question of the parlay laboratory, written before the combinations that answer it were drawn."""

    code: str
    supposed: Words = Field(description="What it supposed: «los de 3 selecciones se ganan menos que los de 2».")
    state: LabState
    state_text: Words
    sides: Words | None = Field(description="What came on each side, the one it asks about first: «Se ganó el 9,4 %, contra el 18,0 %». Null while it is not answered.")
    have_text: Words = Field(description="«116 y 204 de 200 de cada lado, en 19 de 28 días».")


class LabRow(IntelligenceModel):
    """How a kind of combination went, over the ones of it that share no match and could be won or lost and nothing else."""

    code: str
    by: LabBy
    name: Words
    combinations: int = Field(ge=1)
    days: int = Field(ge=1)
    enough: bool = Field(description="It has the combinations and the days a question asks for. Without them it is only an observation.")
    houses_pct: float = Field(description="What the houses expected to be won.")
    won_pct: float
    lost: Ends = Field(description="Of every hundred staked, what was lost; under 0, what was won.")
    announced: float = Field(description="Of every hundred staked, what the odds said would be lost.")


class LabLook(IntelligenceModel):
    """Where the questions of the parlay laboratory stand, and how each kind of combination went in the last sixty days."""

    until: date = Field(description="The last day looked at: six days on, every match of its combinations is known.")
    questions: list[LabQuestion]
    rows: list[LabRow]


class LearningReport(IntelligenceContract):
    """C-23, private projection."""

    CONTRACT_ID: ClassVar[str] = "C-23"
    CONTRACT_VERSION: ClassVar[str] = "1.2.0"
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
    tests: list[ForwardTest] | None = Field(default=None, exclude_if=_absent, description="1.1.0 (IA-724): the tests that wait for a sample; absent in the reports of before.")
    risks: RisksLook | None = Field(default=None, exclude_if=_absent, description="1.1.0 (IA-724): the risks of a pick measured again; absent when the report made no look.")
    lab: LabLook | None = Field(default=None, exclude_if=_absent, description="1.2.0 (IA-727): the parlay laboratory; absent in the reports of before and where it could not be read.")
    weeks: list[date] = Field(description="Every Monday that has a report, the newest first.")


__all__ = ["MOST", "LearningReport"]
