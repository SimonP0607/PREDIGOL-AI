"""C-19, the picks that are born from the reading of their match (IA-635; the owner's seventh axis, his nine decisions of 28-dic-2026): what the page needs for two
things - THE PICK'S OWN SHEET and THE PICK AT THE END OF THE CHRONICLE - from one answer.

* ``picks``: each with its idea, its market and line, the page's own figure, the price it was given at, the least one it is worth and the one of now, the
  justification of four to six sentences (``text``), the ten answers (``answers``), what speaks for it and against it, what it depends on, its more prudent and its
  riskier way, the news that touch it, and its whole life (``life``: given, confirmed, changed or withdrawn, with its hour and why). After the match, how it ended.
* ``front``: the ones with most behind them, five at most, in the order they are shown. It is the order of the reasons, never of the value; there is no least number.
* ``reading`` (one match only): what the reading said of each idea and, when it gave no pick, why - «lectura clara, sin pick» among them.
* ``studied`` (private): over 3,00, the owner's «en estudio». A reader never gets them.

At the end of the chronicle go the picks of ``picks`` that stand (``stands`` = ``a_la_espera`` or ``confirmado``): their first sentence of ``text`` and their
``selection``; the rest is their own sheet. The words come written in the two languages; the web translates codes, never writes reasons.

One figure: ``selection.figure`` is C-14's of that moment, and ``now.pct`` the one of the last look. «N puntos más que las casas» is not said of these picks (the
owner's sixth decision): ``houses`` travels to be read beside it.

No reader is shown any (the owner's ninth decision): the private routes serve it today; the public projection is written so that it can be drawn, and has no route.
"""

from __future__ import annotations

from typing import ClassVar, Final, Literal

from pydantic import Field, model_validator

from fbi.api.contracts.intelligence.base import (
    CODE_PATTERN,
    IntelligenceContract,
    IntelligenceModel,
    ItemList,
    Missing,
    Probability,
    UtcDatetime,
    private,
)
from fbi.api.contracts.intelligence.stats_profile import Ref
from fbi.api.contracts.intelligence.vocab import SettlementResult

CATALOGUE_PATTERN: Final = r"^ideas-v\d+$"
FRONT_MAX: Final = 5
ANSWERS: Final = 10

Side = Literal["home", "away"]
IdeaKey = Literal["superior", "abierto", "cerrado", "muchos_corners", "pocos_corners", "mas_corners", "muchas_tarjetas", "pocas_tarjetas", "muchos_tiros", "pocos_tiros"]
"""A side is the better one; a match with goals; one of few; and, apart (IA-636), many corners or few, a side that takes more of them, many cards or few, many shots or few."""
Family = Literal["resultado", "goles", "corners", "tarjetas", "tiros"]
"""Two picks of a match are never of one family."""
Stands = Literal["a_la_espera", "confirmado", "cambiado", "retirado"]
"""How a pick stands: given and waiting for the official line-ups; looked at with them and confirmed; changed for another; withdrawn."""
Layer = Literal["formato", "en_juego", "llegada", "estadistica", "noticias"]
Band = Literal["prioridad", "alta"]
"""Its odds: 1,30 to 2,20, or 2,20 to 3,00 (more risk, and the owner's five conditions met)."""
Evidence = Literal["alta", "media", "justa"]
Role = Literal["idea", "reason", "against", "figure", "depends"]
Question = Literal["market", "why_market", "data", "news", "against", "probability", "risk", "changes", "when", "unknown"]
Event = Literal["publicado", "confirmado", "cambiado", "retirado"]
MovedBy = Literal["pase", "noticia", "alineacion", "cuota", "dato"]
"""What made it be looked at: a routine pass, news of who plays, the official line-ups, its price, the data."""
Level = Literal["confirmada", "probable"]
"""How firm a piece of news is. A rumour is never one of a pick."""
Outcome = Literal["pick", "sin_pick"]
WhyNot = Literal["amistoso", "sin_estadistica", "sin_buscar", "sin_razones", "en_contra", "razones_ajenas", "sin_cifra", "cifra_en_contra", "contra_cronica", "sin_cuota", "pocas_casas",
                 "cuota_vieja", "cuota_atipica", "cuota_baja", "precio_corto", "cifra_atrasada", "condiciones", "en_estudio", "en_duda", "otra_idea"]
"""Why an idea gave no pick, in the order it is asked (``fbi.picks.ideas.catalogue.WhyNot``: a test holds the two equal). ``precio_corto`` is «lectura clara, sin pick»:
the reading holds, and the price already has it. ``cifra_atrasada`` (1.1.0, IA-712): it holds, but the houses came down after the page's figure was made, and the price only seems to
pay its worth; it is asked again with the next figure."""


class Words(IntelligenceModel):
    es: str = Field(min_length=1)
    en: str = Field(min_length=1)


class Competition(Ref):
    country: str | None = Field(description="Whose it is, as the page's cards have it: «Primera División» is of several countries. Null when it is of none.")
    flag_url: str | None


class Match(IntelligenceModel):
    fixture_id: int
    kickoff_at: UtcDatetime
    competition: Competition
    home: Ref
    away: Ref


class Idea(IntelligenceModel):
    key: IdeaKey
    family: Family
    side: Side | None = Field(description="Whose the idea is; null when it is about the goals, the corners, the cards or the shots of the two.")
    apart: bool = Field(description="A corner, a card or a shot (the owner's seventh decision): in evaluation even when one house alone prices it, and measured apart from the "
                                    "result and the goals. Never in ``front``.")
    label: Words = Field(description="«Braga es superior», «partido con goles», «partido de pocos goles»: the goals as the chronicle names them.")


class Houses(IntelligenceModel):
    """What the houses together say of the same selection, without their margin."""

    pct: int = Field(ge=0, le=100)
    books: int = Field(ge=1, description="How many are in it.")


class Selection(IntelligenceModel):
    """What was picked, as it was given: it never changes afterwards."""

    market_key: str = Field(min_length=1)
    selection: str = Field(min_length=1)
    line: float
    label: Words = Field(description="«gana Braga», «Braga gana por dos goles o más», «más de 2,5 goles».")
    figure: Probability = Field(description="The page's own figure of it at that moment (C-14).")
    houses: Houses | Missing
    odds: float = Field(gt=1)
    bookmaker: str = Field(min_length=1)
    books: int = Field(ge=1, description="The houses that priced it.")
    price_at: UtcDatetime
    least_odds: float = Field(gt=1, description="«Cuota mínima»: under it, it no longer pays what the figure is worth.")


class SelectionPrivate(Selection):
    second_odds: float | Missing = private(description="What the second best house paid.")


class Now(IntelligenceModel):
    """The same selection at the last look, a quarter of an hour ago at most while the match is still to come."""

    at: UtcDatetime
    pct: int | Missing = Field(description="The page's figure.")
    odds: float | Missing = Field(description="The best price; ``sin_datos``: nobody prices it now.")
    bookmaker: str | Missing
    pays: bool = Field(description="Whether it still pays its least odds.")


class Reason(IntelligenceModel):
    """A fact of the reading that speaks for the pick, or against it."""

    layer: Layer
    text: Words
    confirmed: bool = Field(description="A fact of this very match (who is missing), and not of the ones before it.")
    came_true: bool | Missing = Field(description="After the match: whether the fact was seen in it - who made more chances did, who was out did not play - or, for one a match does "
                                                  "not measure (how a side arrived, what it played for), whether it ended where the fact pointed. ``sin_datos`` until then, and when "
                                                  "the match has no statistics to say it.")


class Risk(IntelligenceModel):
    """What the pick depends on or can go wrong with it: a doubt, little rest, a cup match in four days, houses that see it less likely. The seventh answer tells each."""

    code: str = Field(pattern=CODE_PATTERN)
    text: Words


class News(IntelligenceModel):
    id: str = Field(min_length=1, description="The item's own in the news of its match (``GET /matches/{id}/news``), of the moment the pick was given: it leads to its page while "
                                              "that item is there.")
    level: Level
    side: Side | None
    text: Words = Field(description="PrediGol's own sentence, never the source's.")
    outlet: str | Missing
    seen_at: UtcDatetime


class Alternative(IntelligenceModel):
    """The same idea said another way, with its own figure. Never a pick of its own. The second answer tells them in words."""

    role: Literal["prudente", "arriesgada"]
    label: Words
    pct: int = Field(ge=0, le=100)
    odds: float = Field(gt=1)


class Sentence(IntelligenceModel):
    role: Role = Field(description="idea (it leads), reason, against (what can go wrong: apart), figure, depends (the last one: what it still waits for and, once it has been "
                                   "looked at again, how that look ended).")
    es: str = Field(min_length=1)
    en: str = Field(min_length=1)
    refs: list[str] = Field(description="What it rests on; empty for a sentence that says that nothing was found.")


class Answer(IntelligenceModel):
    """One of the owner's ten questions, answered in one line or several."""

    n: int = Field(ge=1, le=ANSWERS)
    key: Question
    lines: list[Words] = Field(min_length=1)


class Step(IntelligenceModel):
    """A step of its life."""

    at: UtcDatetime
    event: Event
    moved_by: MovedBy
    text: Words = Field(description="«Confirmado con la alineación oficial: Mario Soto (Puerto Azul) es titular», «Retirado: la cuota bajó a 1,70 y lo justo es 1,82».")
    pct: int | Missing
    odds: float | Missing


class Times(IntelligenceModel):
    """The ninth answer: when it was given and of when each thing it was given with is."""

    given_at: UtcDatetime
    data_at: UtcDatetime
    figure_at: UtcDatetime
    price_at: UtcDatetime


class Result(IntelligenceModel):
    result: SettlementResult
    profit_units: float | Missing = Field(description="At the odds it was given, one unit staked; ``sin_datos`` while it is pending.")
    score: str | Missing = Field(description="After ninety minutes: «2-1».")
    settled_at: UtcDatetime | Missing


class IdeaPick(IntelligenceModel):
    id: int = Field(ge=1_000_000_000_000, description="Never an id of ``picks.picks``.")
    match: Match
    idea: Idea
    stands: Stands
    band: Band
    evidence: Evidence
    selection: Selection
    now: Now | Missing = Field(description="``sin_datos`` once the match has started.")
    text: list[Sentence] = Field(min_length=4, max_length=6, description="Its justification, as it stands now.")
    answers: list[Answer] = Field(min_length=ANSWERS, max_length=ANSWERS, description="Of the moment it was given; once it has been looked at with the official line-ups, without "
                                                                                        "what they settled: who was in doubt, who might be missing.")
    reasons: list[Reason] = Field(min_length=2)
    against: ItemList[Reason] = Field(description="Empty: the layers that were looked at have nothing against it (``sin_datos``), as the fifth answer says.")
    risks: ItemList[Risk]
    news: ItemList[News]
    alternatives: ItemList[Alternative]
    times: Times
    life: list[Step] = Field(min_length=1)
    replaced_by: int | Missing = Field(description="The pick that took its place, when it was changed.")
    related: ItemList[int] = Field(description="The other picks of the same match. The two are not independent of one another: a parlay never joins them as if they were.")
    result: Result | Missing = Field(description="``sin_datos`` until the match ends.")

    @model_validator(mode="after")
    def _whole(self) -> IdeaPick:
        if [a.n for a in self.answers] != list(range(1, ANSWERS + 1)):
            raise ValueError("the ten answers go in their order")
        if len({r.layer for r in self.reasons}) < 2:
            raise ValueError("a pick rests on reasons of two layers at least")
        if self.life[0].event != "publicado" or [s.at for s in self.life] != sorted(s.at for s in self.life):
            raise ValueError("a life begins when the pick is given and goes on in order")
        return self


class IdeaPickPrivate(IdeaPick):
    selection: SelectionPrivate
    strength: int = private(description="What the picks are put in order by; never the value.")
    layers_for: list[Layer] = private(description="The layers that speak for it, more than against it.")
    layers_against: list[Layer] = private(description="And the ones that speak against it.")
    closing_value_pct: float | Missing = private(description="The price taken against the last one of the houses together, in per cent: the earliest sign that a pick knew something.")


class IdeaRead(IntelligenceModel):
    """What the reading of the match said of one idea."""

    idea: Idea
    outcome: Outcome
    why_not: WhyNot | None = Field(description="Null when it gave a pick.")
    why_text: Words | None = Field(description="The same in words: «Lectura clara, sin pick: la cuota paga 1,72 y lo justo sería 1,82».")
    reasons: int = Field(ge=0, description="How many facts speak for it.")
    contrary: int = Field(ge=0, description="And how many against it.")

    @model_validator(mode="after")
    def _one_or_the_other(self) -> IdeaRead:
        if (self.outcome == "pick") != (self.why_not is None) or (self.why_not is None) != (self.why_text is None):
            raise ValueError("an idea gave a pick, or says why it gave none")
        return self


class MatchReading(IntelligenceModel):
    read_at: UtcDatetime
    ideas: list[IdeaRead] = Field(min_length=1)


class IdeaPicks(IntelligenceContract):
    """C-19, public projection."""

    CONTRACT_ID: ClassVar[str] = "C-19"
    CONTRACT_VERSION: ClassVar[str] = "1.1.0"

    catalogue: str = Field(pattern=CATALOGUE_PATTERN, description="The version of the ideas and of their rules.")
    picks: ItemList[IdeaPick]
    front: list[int] = Field(max_length=FRONT_MAX, description="The ids to show first, in order.")
    reading: MatchReading | Missing = Field(description="Of one match only; ``sin_datos`` in a list and while the match has not been read.")

    @model_validator(mode="after")
    def _front_is_of_the_picks(self) -> IdeaPicks:
        if not set(self.front) <= {p.id for p in self.picks.items}:
            raise ValueError("front names a pick that is not in the answer")
        return self


class IdeaPicksPrivate(IdeaPicks):
    """C-19, private projection: with the order's own number, what each price was worth at the close, and the ones over 3,00 kept to be studied."""

    picks: ItemList[IdeaPickPrivate]  # type: ignore[assignment]  # the private variant of each pick
    studied: ItemList[IdeaPickPrivate] = private(description="Over 3,00: a hypothesis and its result, for the owner alone.")
