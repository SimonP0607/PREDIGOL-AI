"""The ideas a match can give, ``ideas-v2`` (IA-635, IA-712) and ``counts-v1`` (IA-636). Data and nothing else: what each idea says, what holds it up, which markets say it,
what it needs.

An idea is a sentence about how the match will be: «Braga es superior», «partido con goles». ``ideas-v2`` has the ones of the result and of the goals. ``counts-v1`` has
the ones of the corners, the cards and the shots, on the same rules and with two differences the owner decided (his seventh decision, 28-dic-2026): one house is enough
to price them, because hardly anybody else does, and they are measured apart. A catalogue is measured by itself: a count never takes the place of a pick of the other.

Every number below was written down before a pick was measured with it (28-dic-2026). A new idea, layer, threshold or order of markets is a new version, never
an edit: what was said with one is measured apart from what is said with the next.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal
from typing import Final, Literal, get_args

VERSION: Final = "ideas-v2"
FIRST: Final = "ideas-v1"
"""The rule of 30 and 31 December 2026 and of the first hours of 1 January 2027. It gave a pick with the page's figure of hours before and the price of now (IA-712): when the houses
came down on a selection its price went up, its figure did not, and it seemed to pay its worth. What it gave keeps its life and its result, and is counted apart."""
OF_THE_IDEAS: Final = (FIRST, VERSION)
"""The versions of the catalogue of the result and the goals, the one in force last."""
COUNTS_VERSION: Final = "counts-v1"
VERSIONS: Final = (VERSION, COUNTS_VERSION)
"""The two catalogues in force, the one that comes first when a match has room for one pick more."""
GIVEN: Final = (*OF_THE_IDEAS, COUNTS_VERSION)
"""The ones whose picks are still on a page: a pick goes on being looked at, told and settled whatever the rule that gave it."""

Side = Literal["home", "away"]
SIDES: Final[tuple[Side, Side]] = ("home", "away")
Layer = Literal["formato", "en_juego", "llegada", "estadistica", "noticias"]
LAYERS: Final[tuple[Layer, ...]] = get_args(Layer)
"""The layers of the reading a reason can come from (the owner's ten points in six: the sixth is the market, which is a condition and no reason). Two facts
of one layer are one reason: ten matches of form and a run without defeat are the same matches told twice."""

IdeaKey = Literal["superior", "abierto", "cerrado", "muchos_corners", "pocos_corners", "mas_corners", "muchas_tarjetas", "pocas_tarjetas", "muchos_tiros", "pocos_tiros"]
Family = Literal["resultado", "goles", "corners", "tarjetas", "tiros"]
Count = Literal["corners", "cards", "shots"]
"""What is counted of the two sides together, by the name the packet gives it (``fbi.ai.count_form``)."""
COUNTS: Final[tuple[Count, ...]] = get_args(Count)
Axis = Literal["result", "goals", "corners", "cards", "shots", "corner_side"]
"""What a fact is about: ``corner_side`` is which of the two takes more corners."""


def other(side: Side) -> Side:
    return "away" if side == "home" else "home"


@dataclass(frozen=True, slots=True)
class Idea:
    key: IdeaKey
    family: Family
    axis: Axis
    points: str
    """Where a fact has to point for it to speak for the idea: to one of the sides, or to more or fewer goals (``fbi.picks.ideas.reasons``)."""
    against: tuple[str, ...]
    """And where, for it to speak against it."""
    side: Side | None = None
    version: str = VERSION
    """The catalogue it belongs to."""

    @property
    def count(self) -> Count | None:
        """What it counts of the two sides together; None for the result, the goals and who takes more corners."""
        return self.axis if self.axis in COUNTS else None

    @property
    def apart(self) -> bool:
        """Whether it is measured apart: a corner, a card or a shot, which one house alone may price."""
        return self.version == COUNTS_VERSION

    @property
    def name(self) -> str:
        return self.key if self.side is None else f"{self.key}:{self.side}"

    def opposite(self, idea: Idea) -> bool:
        """Whether the two say the contrary of one another: a match never gives both."""
        return idea.axis == self.axis and idea.points in self.against


HOME_BETTER: Final = Idea("superior", "resultado", "result", "home", ("away", "draw"), "home")
AWAY_BETTER: Final = Idea("superior", "resultado", "result", "away", ("home", "draw"), "away")
OPEN: Final = Idea("abierto", "goles", "goals", "open", ("closed",))
CLOSED: Final = Idea("cerrado", "goles", "goals", "closed", ("open",))
IDEAS: Final[tuple[Idea, ...]] = (HOME_BETTER, AWAY_BETTER, OPEN, CLOSED)
"""What is asked of every match, in this order."""


def _counted(key: IdeaKey, family: Family, axis: Axis, points: str, against: str, side: Side | None = None) -> Idea:
    return Idea(key, family, axis, points, (against,), side, COUNTS_VERSION)


COUNT_IDEAS: Final[tuple[Idea, ...]] = (
    _counted("muchos_corners", "corners", "corners", "more", "fewer"), _counted("pocos_corners", "corners", "corners", "fewer", "more"),
    _counted("mas_corners", "corners", "corner_side", "home", "away", "home"), _counted("mas_corners", "corners", "corner_side", "away", "home", "away"),
    _counted("muchas_tarjetas", "tarjetas", "cards", "more", "fewer"), _counted("pocas_tarjetas", "tarjetas", "cards", "fewer", "more"),
    _counted("muchos_tiros", "tiros", "shots", "more", "fewer"), _counted("pocos_tiros", "tiros", "shots", "fewer", "more"))
"""And what is asked of the corners, the cards and the shots."""
EVERY: Final = (*IDEAS, *COUNT_IDEAS)
BY_NAME: Final[dict[str, Idea]] = {i.name: i for i in EVERY}

# ── what makes a reason ────────────────────────────────────────────────────────────────────────────────────────────────────────────────
# A reason weighs one, and two when it is past the second figure. The figures are per match and of the matches the fact names.

FORM_MATCHES: Final = 5
FORM_GOOD: Final = (2.0, 2.5)
FORM_BAD: Final = (0.8, 0.5)
"""Points a match of a side's last six: twelve of eighteen or more, four or fewer."""
GROUND_MATCHES: Final = 5
GROUND_GOOD: Final[dict[Side, tuple[float, float]]] = {"home": (0.6, 0.75), "away": (0.5, 0.65)}
GROUND_BAD: Final[dict[Side, tuple[float, float]]] = {"home": (0.25, 0.0), "away": (0.15, 0.0)}
"""The matches a side has won of the ones of the season on the side of the fixture list it plays today: away from home fewer are won, and fewer are asked for."""
UNBEATEN: Final = (6, 10)
WINLESS: Final = (5, 8)
SIMILAR_MATCHES: Final = 5
SIMILAR_GOOD: Final = (2.0, 2.4)
SIMILAR_BAD: Final = (0.8, 0.5)
"""Points a match against the sides of the third of the table where its rival is."""
TABLE_MATCHES: Final = 8
TABLE_GAP: Final = (0.6, 1.0)
"""Points a match of difference between the two sides in one table."""
CHANCES_MATCHES: Final = 5
CHANCES_AHEAD: Final = (0.6, 1.2)
"""Expected goals a match, for less against, of one side over those of the other."""
SHOTS_MATCHES: Final = 6
SHOTS_AHEAD: Final = (2.0, 4.0)
"""The same in shots on target, where nobody counts expected goals."""
MET_MATCHES: Final = 5
MET_YEARS: Final = 5
MET_SHARE: Final = (0.6, 0.75)
"""Of the meetings of the last five years, the ones a side has won."""
ABSENT_STARTERS: Final = 3
"""The usual starters missing that weigh as much as the goalkeeper or the scorer."""

GOALS_OF: Final = 10
GOALS_MANY: Final = (13, 15)
GOALS_FEW: Final = (7, 5)
GOALS_EACH: Final = 5
"""The matches of three goals or more among the last ten of each side - twenty in all -, and what each of the two must have at least (or at most)."""
GOALS_APART: Final = 10
"""How many of a hundred that has to be from what is usual in the competition: seven of ten is what happens every week in some leagues."""
CHANCES_MANY: Final = (3.0, 3.4)
CHANCES_FEW: Final = (2.2, 1.9)
"""Expected goals of the match, from what each side makes and allows."""
SHOTS_MANY: Final = (10.0, 11.5)
SHOTS_FEW: Final = (7.0, 6.0)
MET_GOALS: Final = (0.7, 0.3)
MARGIN_GOALS: Final = 1.0
"""Goals a match, for less against, of one side over the other: what a handicap of one goal and a half asks for besides the reasons to win."""

# ── what makes a reason of a count (``counts-v1``) ─────────────────────────────────────────────────────────────
# Each count is set against the half line that parts the matches of its competition in two (``count_form.line``): 9,5 corners in one league, 10,5 in another.

COUNT_MANY: Final = (14, 16)
COUNT_FEW: Final = (6, 4)
"""The matches over that line among the last ten of each side, twenty in all; and the two of them have to point the same way (``count_form.way``)."""
SHOTS_FOR_CORNERS: Final = (3.0, 5.0)
"""The shots a match of the two sides' last ten over (or under) the line of the competition: where more is shot, more corners are taken."""
COUNT_CHANCES_MANY: Final = CHANCES_MANY
COUNT_CHANCES_FEW: Final = CHANCES_FEW
"""And the chances of the two, for the shots: the same figures the goals are read with."""
REFEREE_MATCHES: Final = 10
REFEREE_MORE: Final = (1.0, 1.75)
REFEREE_FEWER: Final = (1.0, 1.75)
"""The cards a match of the referee named, over (or under) the line of the competition, of ten matches of his or more."""
CORNERS_AHEAD: Final = (2.5, 4.5)
"""Corners a match, for less against, of one side over those of the other, in the last ten of each."""
CORNERS_GROUND: Final = (2.0, 3.5)
GROUND_WITH_STATS: Final = 5
"""The corners one takes at home less the ones the other takes away from it, in the last five of each there."""

# ── what an idea needs ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────

MIN_LAYERS: Final = 2
"""The layers for it an idea needs (the owner's analysis, step 2, rule 1)."""
MIN_LOOKED: Final = 3
"""The layers that had something to look at: a pick with nothing against it and nowhere to look for it is no pick (rule 5)."""
MIN_WITH_STATS: Final = 5
"""The matches with statistics each side has, of its last ten: a league without them keeps its chronicle and its probabilities and gives no pick (the owner's
fourth decision)."""
PAGE_BETTER: Final = 0.45
PAGE_AHEAD: Final = 0.10
"""The page agrees that a side is the better one: it wins 45 times of a hundred or more, and ten more than the other."""
PAGE_GOALS: Final = 0.50
"""The page agrees that a match is open (or closed): what the idea bets on is likelier than not."""

COUNT_STEP: Final[dict[Count, float]] = {"corners": 1.0, "cards": 1.0, "shots": 2.0}
"""How far from the line of the competition the one a count is said with may be, when nobody prices that one."""

# ── what a price needs ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────

MIN_HOUSES: Final = 3
"""Decision n.º 7 of the owner (16-nov-2026)."""
MIN_HOUSES_APART: Final = 1
"""A corner, a card or a shot in evaluation: «aunque los cotice una sola casa» (his seventh decision of 28-dic-2026). A reader is given none until three do."""
FRESH: Final = timedelta(hours=3)
FRESH_FAR: Final = timedelta(hours=12)
NEAR: Final = timedelta(hours=24)
"""How old a price may be: three hours on the day before the match (the same limit as the parlays' gate) and twelve while it is further away, when the prices of
the houses are read a few times a day."""
BEHIND: Final = 0.015
"""How far the houses may have come down on a selection since the page's figure of it was made: a point and a half (IA-712). The figure is made again some twenty-four, twelve, six and
three hours before the match, with what the houses say then; the prices are asked every three hours and, in the last six, every hour. In the 3,560 matches since 23 October 2026 where they moved as much in between, the page
had said 46.1 % and 42.1 % came true; with its next figure, 43.3 %. Of the ones that would have been a pick at the best price, it said 59.7 % and 54.7 % came true."""
MAX_OVER_HOUSES: Final = 0.25
"""A best price this far over what the houses together say is one house's mistake (the same limit as the parlays')."""
LOWEST: Final = Decimal("1.30")
PRIORITY_TO: Final = Decimal("2.20")
HIGHEST: Final = Decimal("3.00")
"""The owner's bands (seventh axis, 10.1 to 10.3): 1,30 to 2,20 first; to 3,00 with his five conditions; over it, to study; under 1,30, no pick by itself."""
Band = Literal["baja", "prioridad", "alta", "estudio"]
BAND_MATCHES: Final = 8
BAND_OVER_HOUSES: Final = 0.03
BAND_OVER_FAIR: Final = 0.02
"""His five conditions from 2,20 to 3,00: a confirmed fact of this match among the reasons, eight matches of each side, reasons of what the market measures,
something against written, and the page three points or more over the houses with the price two per cent over fair."""

# ── how many ───────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

PER_MATCH: Final = 2
"""Two picks of a match at most, and of different families (his first decision). The counts take the room the others leave, never theirs: what is measured of the
result and the goals does not depend on them."""
FRONT: Final = 5
"""The ones of the day on the front page (his second); there is no least number."""
HORIZON: Final = timedelta(hours=48)
"""How far ahead a match is read: the prices of the ones further away are read too seldom to be one to take."""

EXPECTED_FROM: Final = 0.55
"""From here the chronicle's «Qué puede esperarse» leans to a side of the goals or of both sides scoring (``fbi.narrative.job.OUTLOOK_LEAN``: a test holds the two
equal): no pick says the contrary of what that paragraph leans to."""

WhyNot = Literal["amistoso", "sin_estadistica", "sin_buscar", "sin_razones", "en_contra", "razones_ajenas", "sin_cifra", "cifra_en_contra", "contra_cronica", "sin_cuota",
                 "pocas_casas", "cuota_vieja", "cuota_atipica", "cuota_baja", "precio_corto", "cifra_atrasada", "condiciones", "en_estudio", "en_duda", "otra_idea"]
"""Why an idea gives no pick, a closed list, in the order it is asked: a friendly; a league without match statistics; fewer than three layers to look at; one
layer or none for it; as much against it as for it; reasons that do not speak of what the market counts (a corner asks for corners) or, of a side that is the better one, only of what is wrong with the other; no figure of the page, or one that does not agree; a chronicle that leans the other way; no price in force,
too few houses, an old one, one house's mistake, one under 1,30, one that pays less than fair («lectura clara, sin pick»); a figure of the page made before the houses came down (``BEHIND``); the five conditions of 2,20 to 3,00;
over 3,00; a goalkeeper or a scorer in doubt that the idea hangs on, until the official line-ups are in; and another idea of the same family with more behind it."""


def band_of(odds: Decimal) -> Band:
    """The owner's band of a price."""
    return "baja" if odds < LOWEST else "prioridad" if odds <= PRIORITY_TO else "alta" if odds <= HIGHEST else "estudio"
