"""The ideas a match can give, ``ideas-v1`` (IA-635). Data and nothing else: what each idea says, what holds it up, which markets say it, what it needs.

An idea is a sentence about how the match will be: «Braga es superior», «partido abierto». The first version has the ones of the result and of the goals; the
corners, the cards and the shots come with the seventh axis' last delivery, on the same rules.

Every number below was written down before a pick was measured with it (28-dic-2026). A new idea, layer, threshold or order of markets is a new version, never
an edit: what was said with one is measured apart from what is said with the next.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal
from typing import Final, Literal, get_args

VERSION: Final = "ideas-v1"

Side = Literal["home", "away"]
SIDES: Final[tuple[Side, Side]] = ("home", "away")
Layer = Literal["formato", "en_juego", "llegada", "estadistica", "noticias"]
LAYERS: Final[tuple[Layer, ...]] = get_args(Layer)
"""The layers of the reading a reason can come from (the owner's ten points in six: the sixth is the market, which is a condition and no reason). Two facts
of one layer are one reason: ten matches of form and a run without defeat are the same matches told twice."""

IdeaKey = Literal["superior", "abierto", "cerrado"]
Family = Literal["resultado", "goles"]
Axis = Literal["result", "goals"]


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
BY_NAME: Final[dict[str, Idea]] = {i.name: i for i in IDEAS}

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

# ── what a price needs ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────

MIN_HOUSES: Final = 3
"""Decision n.º 7 of the owner (16-nov-2026)."""
FRESH: Final = timedelta(hours=3)
FRESH_FAR: Final = timedelta(hours=12)
NEAR: Final = timedelta(hours=24)
"""How old a price may be: three hours on the day before the match (the same limit as the parlays' gate) and twelve while it is further away, when the prices of
the houses are read a few times a day."""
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
"""Two picks of a match at most, and of different families (his first decision)."""
FRONT: Final = 5
"""The ones of the day on the front page (his second); there is no least number."""
HORIZON: Final = timedelta(hours=48)
"""How far ahead a match is read: the prices of the ones further away are read too seldom to be one to take."""

EXPECTED_FROM: Final = 0.55
"""From here the chronicle's «Qué puede esperarse» leans to a side of the goals or of both sides scoring (``fbi.narrative.job.OUTLOOK_LEAN``: a test holds the two
equal): no pick says the contrary of what that paragraph leans to."""

WhyNot = Literal["amistoso", "sin_estadistica", "sin_buscar", "sin_razones", "en_contra", "sin_cifra", "cifra_en_contra", "contra_cronica", "sin_cuota",
                 "pocas_casas", "cuota_vieja", "cuota_atipica", "cuota_baja", "precio_corto", "condiciones", "en_estudio", "en_duda", "otra_idea"]
"""Why an idea gives no pick, a closed list, in the order it is asked: a friendly; a league without match statistics; fewer than three layers to look at; one
layer or none for it; as much against it as for it; no figure of the page, or one that does not agree; a chronicle that leans the other way; no price in force,
too few houses, an old one, one house's mistake, one under 1,30, one that pays less than fair («lectura clara, sin pick»); the five conditions of 2,20 to 3,00;
over 3,00; a goalkeeper or a scorer in doubt that the idea hangs on, until the official line-ups are in; and another idea of the same family with more behind it."""


def band_of(odds: Decimal) -> Band:
    """The owner's band of a price."""
    return "baja" if odds < LOWEST else "prioridad" if odds <= PRIORITY_TO else "alta" if odds <= HIGHEST else "estudio"
