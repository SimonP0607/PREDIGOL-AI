"""C-20, the account of a match (IA-672; the owner's eighth axis, his eight decisions of 31-dic-2026): what was expected and what happened, once the match is over.

``GET /api/v1/admin/intelligence/matches/{fixture_id}/account`` (``require_admin``). For the owner alone until he has looked at a sample of twenty (his third decision): it has no public
projection yet (``PRIVATE_ONLY``), and what a reader sees of a finished match does not change.

It comes at two moments and says which (``stage``): ``provisional`` about an hour after the end, ``firme`` the next day, when everything has been read again; and ``corregida`` when
what is known of the match changes later. ``changes`` says what is not as it was in the one before, and ``changed`` says it in whole sentences.

HOW TO DRAW IT, block by block, in the order of the answer

* ``happened``: the facts. Score, every figure of the two sides the provider gives, minutes ahead, everything with a minute, what each man did.
* ``expected``: each thing the page tells by its name, with its own words written (``label``, ``found``): what the page gave it, the houses beside, whether it happened, and how often
  one like it does (``like_it``): of who wins, the number the page says beside the forecast. Under it, what the match had of it (``seen``) and what is usually seen (``usual``, IA-704):
  «Las ocasiones daban para 2,13 goles entre los dos, con 8 tiros al arco: entraron unos dos más de los que daban». Two whole sentences, and the second never without the first.
* ``lines``: every market of the match, with how many of its likelier sides happened beside how many were to be expected; and inside, each selection with how it was settled. The names
  of the selections are the ones of «Mercados» (C-14: its ``key`` is ``code`` here; ``selection`` and ``line`` are the same).
* ``reading``, ``picks``, ``chronicle``, ``played``: what the reading saw, what was picked, how the chronicle had been made and how much of it held, who was expected and who played.
  ``gave_a_pick`` is of the idea, whenever its pick was given; an idea that was only looked into for its price («en estudio») is in no pick.
  Of who plays, the chronicle is judged on what it had said before the official line-ups were in (``men``, ``men_text``): after them nobody can be wrong. And the eleven of ``played`` was
  worked out earlier, most often the day before (``as_of``): of a man of it the page said was out, both are told (``said``).
* ``surprise``: whether something happened that the page gave 20 in 100 or less; the owner's eight questions, asked and answered in words already written; and APART, below them, the
  hypotheses. The two are never drawn in one block. ``unproven`` closes the second, always.

Labels (``label``, ``found``) come as part of a sentence, in small letters: «gana Preston», «15 córners». Texts (``text``, ``ask``, ``seen``, ``usual``) are whole sentences.

No sentence here says why a match ended as it did, and the web writes none that does: the words that would are in ``fbi.api.services.aftermath.say.causal``.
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
    UtcDatetime,
    _absent,
)
from fbi.api.contracts.intelligence.idea_picks import Houses, IdeaKey, Layer, Match, Side, Words
from fbi.api.contracts.intelligence.vocab import SettlementResult

ACCOUNT_VERSION: Final = r"^account-v\d+$"
QUESTIONS: Final = 8

Stage = Literal["provisional", "firme", "corregida"]
StatKey = Literal["shots", "on_target", "off_target", "blocked", "in_box", "xg", "possession", "passes", "passes_ok", "corners", "fouls", "offsides", "yellow", "red", "saves"]
"""1.4.0 (IA-721) brings ``off_target``, ``blocked``, ``in_box`` (from inside the box), ``passes`` and ``passes_ok`` (the ones that arrived): a figure nobody told is not in the list."""
EventKind = Literal["goal", "own_goal", "penalty_goal", "penalty_missed", "red", "second_yellow", "sub", "var_goal_cancelled", "var_goal_confirmed", "var_penalty_awarded",
                    "var_penalty_cancelled", "var_card_upgraded", "var_card_cancelled"]
Told = Literal["1X2", "OU", "BTTS", "corners", "cards", "goals_1h"]
How = Literal["se_dio", "se_dio_a_medias", "devuelta", "fallo_a_medias", "no_se_dio", "sin_datos"]
"""How a selection was settled; ``a_medias``: a quarter line, by half; ``devuelta``: the stake comes back."""
Fate = Literal["titular", "entro", "suplente", "no_convocado", "no_se_sabe"]
Answer = Literal["si", "no", "a_medias", "no_se_sabe"]
QuestionKey = Literal["expulsiones", "bajas", "gol_temprano", "domino", "pocas_ocasiones", "senales", "cifra_inflada", "variable"]
HypothesisKey = Literal["favourite_sent_off", "early_goal_against", "fewer_chances", "rival_over_its_chances", "favourite_under_its_chances", "scored_with_few_on_target"]
WrittenBy = Literal["modelo", "codigo"]


class Score(IntelligenceModel):
    home: int = Field(ge=0)
    away: int = Field(ge=0)


class Person(IntelligenceModel):
    id: int | None = Field(description="The provider's number of the player, the one of ``/players/by-provider``; null when a list names nobody.")
    name: str | None


# ── what happened ─────────────────────────────────────────────────────────────────────────────────

class MatchResult(IntelligenceModel):
    score: Score = Field(description="Of the ninety minutes: what everything here is measured on.")
    winner: Literal["home", "away", "draw"]
    half_time: Score | Missing
    decided_by: Literal["regulation", "extra_time", "penalties"]
    after_extra_time: Score | None = Field(default=None, description="With the extra time, when there was one.")
    shootout: Score | None = None


class Figure(IntelligenceModel):
    key: StatKey
    home: float | Missing
    away: float | Missing


class Moment(IntelligenceModel):
    minute: int = Field(ge=0)
    side: Side


class Story(IntelligenceModel):
    home_ahead: int = Field(ge=0, description="Minutes the home side was ahead.")
    level: int = Field(ge=0)
    away_ahead: int = Field(ge=0)
    first_goal: Moment | Missing


class Happening(IntelligenceModel):
    kind: EventKind
    minute: int = Field(ge=0)
    extra: int | None = Field(description="The minute of the stoppage time: 90 and 3.")
    side: Side = Field(description="Whose it is; of a goal, the side it counts for - an own goal too.")
    player: Person = Field(description="The scorer, the one sent off, or the one who came on.")
    other: Person | None = Field(description="Who gave the goal, or who went off for the one who came on.")
    score: Score = Field(description="As it stood after it.")


class Man(IntelligenceModel):
    player: Person
    started: bool
    minutes: int = Field(ge=0)
    goals: int | None = None
    assists: int | None = None
    shots: int | None = None
    on_target: int | None = None
    fouls: int | None = None
    yellow: int | None = None
    red: int | None = None
    saves: int | None = None
    rating: float | None = None
    passes: int | None = Field(default=None, exclude_if=_absent, description="1.4.0 (IA-721), like the five below: absent when the provider does not say it of him.")
    key_passes: int | None = Field(default=None, exclude_if=_absent, description="The ones that left a team-mate to shoot.")
    tackles: int | None = Field(default=None, exclude_if=_absent)
    duels: int | None = Field(default=None, exclude_if=_absent)
    duels_won: int | None = Field(default=None, exclude_if=_absent)
    dribbles: int | None = Field(default=None, exclude_if=_absent, description="The ones that came off.")


class Happened(IntelligenceModel):
    result: MatchResult
    figures: ItemList[Figure]
    story: Story | Missing
    events: ItemList[Happening]
    home_men: ItemList[Man]
    away_men: ItemList[Man]


# ── what was expected ─────────────────────────────────────────────────────────────────────────────

class LikeIt(IntelligenceModel):
    """How often one like it happens, off the record of «Cómo le va a PrediGol» and read as the page reads it beside a forecast (IA-693)."""

    matches: int = Field(ge=1, description="How many times the page gave something in the same ten points.")
    pct: int = Field(ge=0, le=100)


class Expected(IntelligenceModel):
    market: Told
    label: Words = Field(description="What the page saw likelier: «gana West Brom», «más de 9,5 córners».")
    pct: int = Field(ge=0, le=100, description="What the page gave it at the last look before the kick-off.")
    houses: Houses | Missing
    happened: bool | Missing
    found: Words | Missing = Field(description="What there was: «ganó Preston», «15 córners».")
    in_chronicle: bool = Field(description="«Qué puede esperarse» said it.")
    like_it: LikeIt | Missing
    seen: Words | None = Field(default=None, exclude_if=_absent, description=(
        "1.1.0 (IA-704). What the match had of it, with its figures: of the goals, what the chances were worth and the shots on target; of the corners, the shots; of the cards, the fouls. "
        "Absent when its figures did not come, or nobody gives them, as of the goals before half-time."))
    usual: Words | None = Field(default=None, exclude_if=_absent, description=(
        "1.1.0 (IA-704). What is usually seen of the same when it comes true and when it does not, with the matches it was measured in. Given only beside ``seen``."))

    @model_validator(mode="after")
    def _beside(self) -> Expected:
        if self.seen is None and self.usual is not None:
            raise ValueError("what is usually seen is only told beside what was seen")
        return self


class Settled(IntelligenceModel):
    selection: str = Field(min_length=1)
    line: float
    pct: int | Missing = Field(description="The page's figure beside that price.")
    houses_pct: int | Missing
    how: How


class Market(IntelligenceModel):
    code: str = Field(min_length=1, description="The ``key`` of the market in C-14.")
    unit: str = Field(min_length=1)
    told: int = Field(ge=0, description="Its lines with a figure that could be settled, the likelier side of each.")
    happened: int = Field(ge=0)
    expected: float = Field(ge=0, description="How many were to be expected: the sum of their figures.")
    rows: list[Settled]


class Lines(IntelligenceModel):
    """The lines of a match go together - more than 1.5, 2.5 and 3.5 goals are the same goals -: a match that beats what was expected, or falls short of it, proves nothing alone."""

    told: int = Field(ge=0)
    happened: int = Field(ge=0)
    expected: float = Field(ge=0)
    markets: ItemList[Market]


# ── the reading, the picks and the chronicle ───────────────────────────────────────────────────

class Fact(IntelligenceModel):
    layer: Layer
    text: Words
    came_true: bool | Missing = Field(description="Whether it was seen in the match; or, for what a match does not measure, whether it ended where it pointed.")


class IdeaAccount(IntelligenceModel):
    key: IdeaKey
    side: Side | None
    label: Words
    gave_a_pick: bool
    held: bool | Missing = Field(description="Whether the match ended where the idea pointed.")
    reasons: ItemList[Fact]
    against: ItemList[Fact]


class PickAccount(IntelligenceModel):
    id: int
    label: Words
    odds: float = Field(gt=1)
    pct: int = Field(ge=0, le=100)
    stands: bool = Field(description="Whether it stood at the kick-off: given and neither changed nor withdrawn.")
    result: SettlementResult | Missing
    profit_units: float | Missing
    closing_value_pct: float | Missing


class Kept(IntelligenceModel):
    """So many, of so many that can be told."""

    so: int = Field(ge=0)
    of: int = Field(ge=0)


class ManTold(IntelligenceModel):
    """A man the chronicle had out, or back, before the official line-ups, and it was not so."""

    side: Side
    player: Person
    said: Literal["baja", "vuelve"]
    firm: bool = Field(description="False: it told it in the mouth of the outlet that said so, and not as its own word; he is not counted in ``men``.")
    fate: Fate


class ChronicleAccount(IntelligenceModel):
    """How the chronicle that was on the page had been made, and how much of what it said held."""

    written_by: WrittenBy
    written_at: UtcDatetime
    hours_before: float = Field(description="Hours before the kick-off.")
    sentences: int = Field(ge=0)
    with_news: int = Field(ge=0, description="Sentences that rest on a piece of news.")
    outlets: int = Field(ge=0)
    with_line_ups: bool = Field(description="Whether it was written with the two official line-ups in.")
    versions: int = Field(ge=0, description="How many were written of the match before it began: each time something changed.")
    refused: int = Field(ge=0, description="How many the checks refused whole.")
    sentences_refused: int = Field(ge=0)
    announced: Kept = Field(description="Of what «Qué puede esperarse» announced, how much happened.")
    men: Kept = Field(description=(
        "Of the men it had out or back as certain just before the official line-ups were in, of how many it was so (IA-718). Once they are in the page reads it off them, and there is "
        "nothing to be right or wrong about."))
    men_text: Words | None = Field(default=None, exclude_if=_absent, description=(
        "1.3.0 (IA-718): the same in whole sentences, with the name of each man it got wrong and what his match was; absent when it had nobody out nor back, and when no line-up came."))
    men_wrong: ItemList[ManTold] | None = Field(default=None, exclude_if=_absent, description="1.3.0 (IA-718): those men, one by one; absent when ``men_text`` is.")


# ── who played ───────────────────────────────────────────────────────────────────────────────────

class Missed(IntelligenceModel):
    player: Person
    pct: int = Field(ge=0, le=100, description="How surely he was seen in the eleven.")
    fate: Fate
    said: Literal["baja", "duda", "vuelve"] | None = Field(default=None, exclude_if=_absent, description=(
        "1.3.0 (IA-718): what the page said of him at its last look before the match. Told beside ``pct``, for the two are of different moments; absent when it said nothing of him."))


class Eleven(IntelligenceModel):
    """The eleven PrediGol had worked out, and no page shows: from twenty-four to twelve hours before the match, and again some minutes before it when the official one is not in."""

    right: int = Field(ge=0, le=11, description="How many of the eleven expected started.")
    missed: ItemList[Missed]
    instead: ItemList[Person]
    as_of: UtcDatetime | None = Field(default=None, exclude_if=_absent, description="1.3.0 (IA-718): when that eleven was worked out; absent when nobody knows.")


class Change(IntelligenceModel):
    minute: int = Field(ge=0)
    extra: int | None
    on: Person
    off: Person | None
    score: Score


class SideAccount(IntelligenceModel):
    official: bool = Field(description="Whether its official line-up is known.")
    eleven: Eleven | Missing
    unannounced: ItemList[Missed] = Field(description="Regulars who were not in the squad, and nobody had said so.")
    changes: ItemList[Change]


class AbsenceAccount(IntelligenceModel):
    side: Side
    player: Person
    said: Literal["baja", "duda", "vuelve"]
    by: list[Literal["informe", "noticias"]]
    firm: bool
    weighs: bool = Field(description="One of the men who weigh in his side.")
    in_chronicle: bool
    fate: Fate
    held: bool | Missing = Field(description="Whether what was said of him was so; of a doubt nothing is said.")


class LateGoal(IntelligenceModel):
    side: Side
    player: Person
    minute: int = Field(ge=0)
    extra: int | None = Field(default=None, ge=0, exclude_if=_absent, description=(
        "1.2.0 (IA-716). The minutes of added time of the goal, as its event has them: 90 and 6 is «90+6». Absent when it was not scored in added time."))
    came_on: int = Field(ge=0, description="The minute he came on.")


class Played(IntelligenceModel):
    home: SideAccount
    away: SideAccount
    absences: ItemList[AbsenceAccount]
    goals_by_substitutes: ItemList[LateGoal]


# ── what was not expected ──────────────────────────────────────────────────────────────────────────

class Least(IntelligenceModel):
    label: Words = Field(description="Of what happened, what the page gave least.")
    pct: int = Field(ge=0, le=100)


class Favourite(IntelligenceModel):
    side: Side
    pct: int = Field(ge=0, le=100)
    houses_pct: int | Missing


class Question(IntelligenceModel):
    key: QuestionKey
    ask: Words
    answer: Answer
    text: Words = Field(description="A fact, or that it is not known.")


class Seen(IntelligenceModel):
    seen: int = Field(ge=0)
    of: int = Field(ge=0)


class Hypothesis(IntelligenceModel):
    key: HypothesisKey
    text: Words = Field(description="What was seen, and how often the same is seen among the matches of a favourite that ended so and among the ones it won.")
    won: Seen
    drew: Seen
    lost: Seen


class Surprise(IntelligenceModel):
    version: str = Field(pattern=r"^unexpected-v\d+$")
    unexpected: bool | Missing = Field(description="``sin_datos``: the page stated no calibrated figure of the match.")
    at_most_pct: int = Field(description="The rule: something happened that the page gave this much or less.")
    least: Least | Missing
    favourite: Favourite | Missing
    about: Side = Field(description="The side the questions are asked of: the one expected to win.")
    questions: list[Question] = Field(min_length=QUESTIONS, max_length=QUESTIONS)
    hypotheses: ItemList[Hypothesis]
    unproven: Words

    @model_validator(mode="after")
    def _apart(self) -> Surprise:
        if self.hypotheses.items and self.unexpected is not True:
            raise ValueError("hypotheses are only put forward of a match that was not expected")
        return self


# ── the sheet ────────────────────────────────────────────────────────────────────────────────────

class Sealed(IntelligenceModel):
    """What was said before, kept at the last look before the kick-off and never touched afterwards."""

    at: UtcDatetime
    complete: bool


class Correction(IntelligenceModel):
    """What this account says that the one before did not, or said otherwise."""

    what: str = Field(pattern=r"^[a-z][A-Za-z0-9_.]*$", description="``result.home``, ``stats.shots.home``, ``expected.corners``…")
    was: str | float | bool | None
    now: str | float | bool | None


class MatchAccount(IntelligenceContract):
    """C-20, private projection."""

    CONTRACT_ID: ClassVar[str] = "C-20"
    CONTRACT_VERSION: ClassVar[str] = "1.4.0"
    PRIVATE_ONLY: ClassVar[bool] = True

    match: Match
    stage: Stage
    version: str = Field(pattern=ACCOUNT_VERSION)
    made_at: UtcDatetime
    data_at: UtcDatetime = Field(description="When what is told of the match was last read.")
    firm_at: UtcDatetime | None = Field(description="Of a provisional one, when the firm one is due at the latest.")
    seal: Sealed | Missing = Field(description="``sin_datos``: nothing was kept before this match, and there is only what happened.")
    happened: Happened
    expected: ItemList[Expected]
    lines: Lines | Missing
    reading: ItemList[IdeaAccount]
    picks: ItemList[PickAccount]
    chronicle: ChronicleAccount | Missing
    played: Played
    surprise: Surprise | Missing
    changes: ItemList[Correction]
    changed: ItemList[Words] | None = Field(default=None, exclude_if=_absent, description=(
        "1.3.0 (IA-718): ``changes`` in whole sentences, one a thing that moved and ready to be drawn: «Tiros: 14-12; en la cuenta anterior, 13-12.»; absent when nothing did."))

    @model_validator(mode="after")
    def _said_before(self) -> MatchAccount:
        if isinstance(self.seal, Missing) and (self.expected.items or not isinstance(self.surprise, Missing)):
            raise ValueError("without a seal nothing is told of before the match")
        if (self.stage == "provisional") != (self.firm_at is not None):
            raise ValueError("firm_at is given exactly when the account is provisional")
        return self


__all__ = ["CODE_PATTERN", "MatchAccount"]
