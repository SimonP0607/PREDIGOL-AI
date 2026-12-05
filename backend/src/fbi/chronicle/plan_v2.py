"""The content plan of SIX QUESTIONS of a match, made by CODE (plan RP-7.1, finding H34): ``content-plan-v2``.

WHY. The approved audit asks for a narrative in two levels - a quick reading of four lines written by a template and a full analysis of six short
sections - and both are written FROM this plan: for one match at one moment it says which facts answer each of the six questions. No language
model chooses a fact, a figure or a conclusion: it is handed the plan. ``content-plan-v1`` (``fbi.chronicle.plan``, eight sections) is not
touched and stays the plan of ``chronicle-v4`` until the comparison of RP-7.4.

THE SIX QUESTIONS, in their one order (``QUESTIONS``):

    que_observamos        two or three STATISTICAL facts with their sample and the league's reference (``fbi.stats.facts``, RP-6.2): the trends
                          of the two teams that depart from their league by at least ``MIN_WEIGHT`` standard errors. With a focus, the ones in
                          its favour; without one, the ones of most weight. A trend of a team is told once, by its heaviest reading. The
                          caller hands over the facts of the documents that apply to the match (which periods and venues is its rule).
                          Three different silences have three different words: no statistical fact reached the plan
                          (``NO_STATISTICS``); there are statistics and none departs from its league (``EMPTY``); trends do depart and
                          none is in the focus's favour (``NO_FAVOUR``)
    por_que_importa       what each side plays for and who is missing: the context facts ``content-plan-v1`` already admits (the scenarios
                          engine, the table, the tie, the absences BY STATE - never a diagnosis -, the news by reference)
    que_lo_respalda       the source, the date and the sample of every fact the other answers cite, of the figure and of the price
    que_puede_salir_mal   the statistical fact of most weight AGAINST the focus - mandatory whenever one exists -, the doubts, the rumours
                          (called rumours, and never at the quick level), what is not known yet, and the complementary probability
    que_precio_existe     the market's reference for the focus: the consensus without margin, the fair odds (only with ``MIN_BOOKS`` houses,
                          RP-10.1), how many houses and how old. Never «value»: the plan has no word for it
    que_conclusion        the CODE of a template, by the state of the decision (none, for the informative analysis) and the level of evidence

THE FOCUS is the selection the reading is about (a market, a selection, a line) and it is an INPUT: which selection a match's reading is about
is a product rule this module does not make. Its figure is the single figure (``forecast-v2``) with the label of what it rests on
(``figure_base``); a figure that is the model's RAW number is never an argument - it is carried but not stated (``stated`` False), and then
neither is its complement. Without a focus the plan still describes the match: it observes, says why it matters and what backs it.

A TREND AND THE FOCUS (``RELATION``): a trend of a team is in favour of the focus, against it or unrelated by a written table - the home
side winning more than its league is in favour of «Home» and against «Draw» and «Away»; «over 2.5» more often than the league is in favour of
«Over 2.5» and against «Under 2.5». The sign of the fact's weight (RP-6.2: its distance to the league's reference in standard errors) times
the table's sign says which. A trend the table does not relate to the focus is not an argument for it or against it.

THE LEVEL OF EVIDENCE (``evidence-level-v1``) is not defined by the plan's document: it is defined HERE, by code, before any data was looked
at. Four supports are counted - the heaviest statistical fact OBSERVED (with a focus, the heaviest in its favour) is at ``STRONG_WEIGHT``
standard errors or more; a context fact that is certain (``CERTAIN``: proved by the scenarios engine, a confirmed news item, an absence the
provider lists); a sufficient price reference that is not old; and a web search made for the match. ``alta``: the statistical support with
two or three of the others, and no contrary fact as heavy as the heaviest one observed - a reading that observes nothing strong is never
``alta``, whatever else is known. ``media``: two supports, whichever they are. ``baja`` otherwise. It grades how much the reading stands on.
It is not a probability, it does not say the selection is good, and it approves nothing.

WHAT NEVER ENTERS: what ``content-plan-v1`` already keeps out (a fact known after the plan's moment, a source no model may read, the reason of
an absence, «nothing at stake» without the engine); a statistical fact without its league reference or under the sample (RP-6.2 leaves them
out); a figure no reading backs. An answer with no fact is EMPTY and says so with its code (``EMPTY``): it is never filled.

Deterministic and pure: the same input gives the same plan and the same ``hash``. No database, no clock, no model.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final

from fbi.chronicle import plan as v1
from fbi.stats import facts as stat_facts

VERSION: Final = "content-plan-v2"
LEVEL_VERSION: Final = "evidence-level-v1"

QUESTIONS: Final[tuple[str, ...]] = ("que_observamos", "por_que_importa", "que_lo_respalda", "que_puede_salir_mal", "que_precio_existe",
                                     "que_conclusion")
EMPTY: Final[dict[str, str]] = {"que_observamos": "SIN_DESVIO_DE_LA_LIGA", "por_que_importa": "SIN_CONTEXTO", "que_lo_respalda": "SIN_HECHOS",
                                "que_puede_salir_mal": "SIN_DATO_CONTRARIO", "que_precio_existe": "SIN_PRECIO",
                                "que_conclusion": "SIN_SELECCION"}
"""What an answer with nothing to say says: said, never filled."""
NO_STATISTICS: Final = "SIN_ESTADISTICAS"
"""``que_observamos`` when no statistical fact reached the plan at all (no document, no league reference, small samples)."""
NO_FAVOUR: Final = "SIN_HECHO_A_FAVOR"
"""``que_observamos`` with a focus when trends do depart from their league and none of them is in the focus's favour: they are against it
(and then the heaviest is told in ``que_puede_salir_mal``) or the table does not relate them to it."""
NO_REFERENCE: Final = "REFERENCIA_INSUFICIENTE"
"""``que_precio_existe`` when houses price the focus but fewer than ``MIN_BOOKS`` of them: no consensus is called a reference."""

MIN_WEIGHT: Final = 1.0
"""Standard errors a trend must be from its league's reference to be an observation: nearer, the team does what its league does."""
STRONG_WEIGHT: Final = 2.0
"""Standard errors from which a fact in favour counts as a support of the level of evidence."""
MAX_OBSERVED: Final = 3
MAX_PER_TEAM: Final = 2
"""Two or three statistical facts, and never the three of one team."""
MAX_STAKES: Final = 2
MAX_PEOPLE: Final = 3
MAX_RISKS: Final = 3
MIN_BOOKS: Final = 3
"""Houses from which the consensus is a reference with its fair odds (RP-10.1, ``fbi.market.reader_odds``; a test keeps them equal)."""
MAX_PRICE_AGE_MINUTES: Final = 180
"""The age from which ``decision-v1`` calls a price stale (``fbi.intel.decision.MAX_PRICE_AGE``, three hours; a test keeps them equal). An
older reference still travels with its age, and it is not a support of the level of evidence."""

RAW: Final = "raw"
"""``figure_base`` of the model's own number: carried, never stated."""
BASES: Final = ("raw", "calibrated_no_market", "calibrated_with_market")

FAVOUR: Final = "a_favor"
AGAINST: Final = "en_contra"

STAKES: Final = frozenset({"scenario.no_objective", "scenario.secured", "scenario.lost", "scenario.open", "scenario.result_effect",
                           "tie.first_leg", "tie.outlook", "table.position", "table.gap", "table.pressure", "match.kind"})
"""The kinds of ``content-plan-v1`` that say what a side plays for."""
PEOPLE: Final = frozenset({"absence.out", "news.confirmed", "news.probable"})
"""The kinds that say who is missing or what is new: an absence is its state, a news item its reference."""
RISKS: Final = frozenset({"absence.doubtful", "news.rumour", "unknown.lineups", "unknown.rules", "unknown.scenarios"})
"""The kinds that say what may go wrong or is not known."""
NOT_QUICK: Final = frozenset({"news.rumour"})
"""Kinds that never reach the quick reading: a rumour is told only in the full analysis, called a rumour."""
CERTAIN: Final = frozenset({"scenario.no_objective", "scenario.secured", "scenario.lost", "scenario.result_effect", "tie.outlook",
                            "news.confirmed", "absence.out"})
"""Context facts that are certain: proved by the scenarios engine, confirmed, or listed by the provider."""

RELATION: Final[Mapping[tuple[str, str], Mapping[tuple[str, str], int]]] = {
    ("1X2", "Home"): {("home", "win"): 1, ("home", "draw"): -1, ("home", "loss"): -1, ("away", "loss"): 1, ("away", "draw"): -1, ("away", "win"): -1},
    ("1X2", "Away"): {("away", "win"): 1, ("away", "draw"): -1, ("away", "loss"): -1, ("home", "loss"): 1, ("home", "draw"): -1, ("home", "win"): -1},
    ("1X2", "Draw"): {("home", "draw"): 1, ("away", "draw"): 1, ("home", "win"): -1, ("home", "loss"): -1, ("away", "win"): -1, ("away", "loss"): -1},
    ("BTTS", "Yes"): {("home", "btts"): 1, ("away", "btts"): 1},
    ("BTTS", "No"): {("home", "btts"): -1, ("away", "btts"): -1},
    # IA-286 (second audit C-01/C-18): double chance - a side not losing; «12» - somebody wins. Measured 4/5-dic-2026: every DC selection
    # was «sin_respaldo» because this table had no row for the market, not because nothing backed it.
    ("DC", "1X"): {("home", "win"): 1, ("home", "draw"): 1, ("home", "loss"): -1, ("away", "loss"): 1, ("away", "draw"): 1, ("away", "win"): -1},
    ("DC", "X2"): {("away", "win"): 1, ("away", "draw"): 1, ("away", "loss"): -1, ("home", "loss"): 1, ("home", "draw"): 1, ("home", "win"): -1},
    ("DC", "12"): {("home", "win"): 1, ("home", "loss"): 1, ("away", "win"): 1, ("away", "loss"): 1, ("home", "draw"): -1, ("away", "draw"): -1},
}
"""For a focus without a line: what a trend going UP (the team does it more than its league) says of it. +1 in favour, -1 against."""
OVER_KEYS: Final[Mapping[float, str]] = {1.5: "over_1_5", 2.5: "over_2_5", 3.5: "over_3_5"}
"""The goals lines the documents count a trend for (``fbi.stats.team.TRENDS``). A line they count is argued only by the trend of the SAME
line; IA-286: a line they do not count (2.25, 2.75, 3.0...) by the counted line nearest to it within ``NEAR_LINE`` - for an over, the one
above on a tie, for an under the one below - the fact keeps saying its own line («más de 2,5 goles»). Further than that, nothing."""
NEAR_LINE: Final = 0.5


def over_key(selection: str, line: float) -> str | None:
    """The trend that argues a total of ``line`` (see ``OVER_KEYS``), or None. Pure."""
    if line in OVER_KEYS:
        return OVER_KEYS[line]
    near = sorted((abs(x - line), (x < line) if selection == "Over" else (x > line), x) for x in OVER_KEYS if abs(x - line) <= NEAR_LINE)
    return OVER_KEYS[near[0][2]] if near else None


def handicap_relation(selection: str, line: float) -> Mapping[tuple[str, str], int]:
    """IA-286: an Asian handicap on ``selection``'s side (the line is that side's, ``fbi.picks.settlement``): its side winning more than its
    league is in its favour and losing more against, the other side the reverse; a side drawing more is against a handicap the side gives
    (line < 0) and in favour of one it receives (line > 0); level (0) it says nothing. Pure."""
    side = {"Home": "home", "Away": "away"}.get(selection)
    if side is None:
        return {}
    other = "away" if side == "home" else "home"
    table = {(side, "win"): 1, (side, "loss"): -1, (other, "win"): -1, (other, "loss"): 1}
    if line != 0:
        sign = -1 if line < 0 else 1
        table.update({(side, "draw"): sign, (other, "draw"): sign})
    return table

SUPPORTS: Final = ("estadistica", "contexto", "precio", "busqueda")
LEVELS: Final = ("alta", "media", "baja")
STATES: Final = ("informativo", "recomendada", "cautela", "en_estudio", "rechazada", "abstencion")
"""The states a conclusion's template is written for. ``informativo``: no decision is given - the reading recommends nothing."""
STATE_OF: Final[Mapping[str, str]] = {
    "APROBADO": "recomendada", "RECOMMENDED": "recomendada", "CAUTELA": "cautela", "CAUTION": "cautela", "INVESTIGACION": "en_estudio",
    "WATCH": "en_estudio", "RECHAZADO": "rechazada", "REJECTED": "rechazada", "ABSTAIN": "abstencion"}
"""The words of ``decision-v1`` and of ``state-v2`` (``fbi.decision``) as the states of a conclusion. An unknown word is ``en_estudio``."""

COVERED: Final = "con_busqueda"
NOT_COVERED: Final = "sin_busqueda"
NO_RECORD: Final = "sin_registro"
COVERAGE: Final = (COVERED, NOT_COVERED, NO_RECORD)
"""Whether the web was searched for the match: yes, no, or nobody recorded it - which is said as such, never as a search."""


# ── what the plan is made from ──────────────────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class Focus:
    """The selection the reading is about, with the single figure of it when there is one."""

    market: str
    selection: str
    line: float = 0.0
    p: float | None = None
    """The single figure's probability (``forecast-v2``); None when the models do not cover the selection."""
    base: str | None = None
    """What the figure rests on (``figure_base``): ``raw``, ``calibrated_no_market`` or ``calibrated_with_market``."""
    reading_id: str | None = None
    chosen_by: str = "pedido"
    """How it came to be the focus (the caller's rule, written with the plan so a reader of the plan can tell)."""

    @property
    def stated(self) -> bool:
        """Whether its figure may be told: there is one, a reading backs it, and it is not the model's raw number."""
        return self.p is not None and self.reading_id is not None and self.base in BASES and self.base != RAW

    def as_json(self) -> dict[str, Any]:
        return {"market": self.market, "selection": self.selection, "line": self.line, "p": self.p, "base": self.base,
                "reading_id": self.reading_id, "chosen_by": self.chosen_by, "stated": self.stated}


@dataclass(frozen=True, slots=True)
class PriceIn:
    """The market's reference for the focus as the prices board states it (C-14, ``fbi.api.services.market_probs``)."""

    books: int
    consensus: float | None = None
    """The consensus without margin (``implied.value``)."""
    fair_odds: float | None = None
    """The fair odds of the consensus (``implied.fair_odds``): the board gives them with ``MIN_BOOKS`` houses only."""
    as_of: datetime | None = None
    age_minutes: int | None = None
    best_odds: float | None = None
    bookmaker: str | None = None


@dataclass(frozen=True, slots=True)
class CoverageIn:
    """What the register of the research's coverage says of the match (RP-5.3). The plan does not read the register: its caller hands this over."""

    searched: bool
    searched_at: datetime | None = None
    passes: int = 0
    new_facts: int = 0


@dataclass(frozen=True, slots=True)
class DecisionIn:
    """A decision about the focus, for the owner's private reading only. The informative analysis is given none."""

    state: str
    engine: str


@dataclass(frozen=True, slots=True)
class Input:
    context: v1.ContentPlan
    """The match's ``content-plan-v1``: its identity, its moment and the context facts that passed its rules."""
    home_team_id: int | None = None
    away_team_id: int | None = None
    stats: tuple[stat_facts.Fact, ...] = ()
    """The citable statistical facts of the two teams (``fbi.stats.facts.facts_of`` of their documents in force at the plan's moment)."""
    focus: Focus | None = None
    price: PriceIn | None = None
    coverage: CoverageIn | None = None
    """None: nobody recorded whether the match was searched."""
    decision: DecisionIn | None = None


# ── what the plan is ───────────────────────────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class Item:
    """One fact of the plan: citable, with where it comes from, when it was known and how much it stands on."""

    id: str
    kind: str
    side: str | None
    params: Mapping[str, Any]
    source: str
    known_at: datetime | None
    sample: int | None = None
    quick: bool = True
    """It may be told at the quick level."""
    weight: float | None = None
    relation: str | None = None
    """A statistical fact and the focus: ``a_favor``, ``en_contra`` or None (unrelated, or no focus)."""

    def as_json(self) -> dict[str, Any]:
        return {"id": self.id, "kind": self.kind, "side": self.side, "params": dict(self.params), "source": self.source,
                "known_at": None if self.known_at is None else self.known_at.isoformat(), "sample": self.sample, "quick": self.quick,
                "weight": None if self.weight is None else round(self.weight, 3), "relation": self.relation}


@dataclass(frozen=True, slots=True)
class Answer:
    code: str
    facts: tuple[str, ...] = ()
    mandatory: tuple[str, ...] = ()
    """The facts the answer must tell (the contrary fact of most weight)."""
    abstention: str | None = None
    block: Mapping[str, Any] = field(default_factory=dict)
    """What the answer says besides its facts: the citations, the complement, the price, the conclusion."""

    def as_json(self) -> dict[str, Any]:
        return {"code": self.code, "facts": list(self.facts), "mandatory": list(self.mandatory), "abstention": self.abstention,
                "block": dict(self.block)}


@dataclass(frozen=True, slots=True)
class Plan:
    fixture_id: int
    at: datetime
    home: str
    away: str
    competition: str
    focus: Focus | None
    items: tuple[Item, ...]
    answers: tuple[Answer, ...]
    coverage: str
    level: str
    supports: tuple[str, ...]
    contradicted: bool
    context_hash: str
    """The ``hash`` of the ``content-plan-v1`` it was built on."""
    version: str = VERSION
    level_version: str = LEVEL_VERSION

    def answer(self, code: str) -> Answer:
        return next(a for a in self.answers if a.code == code)

    def by_id(self) -> dict[str, Item]:
        return {i.id: i for i in self.items}

    def quick(self, code: str) -> tuple[Item, ...]:
        """The facts of an answer that the quick reading may tell, in the answer's order."""
        by = self.by_id()
        return tuple(by[i] for i in self.answer(code).facts if by[i].quick)

    def as_json(self) -> dict[str, Any]:
        return {"version": self.version, "level_version": self.level_version, "fixture_id": self.fixture_id, "at": self.at.isoformat(),
                "match": {"home": self.home, "away": self.away, "competition": self.competition},
                "focus": None if self.focus is None else self.focus.as_json(), "coverage": self.coverage, "level": self.level,
                "supports": list(self.supports), "contradicted": self.contradicted, "context_hash": self.context_hash,
                "answers": [a.as_json() for a in self.answers], "items": [i.as_json() for i in self.items]}

    @property
    def hash(self) -> str:
        """The identity of the plan: the same facts, answers and blocks give the same hash, whatever the clock said."""
        body = {k: v for k, v in self.as_json().items() if k != "at"}
        return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()


# ── a trend and the focus ───────────────────────────────────────────────────────────────────────────────────

def relation_of(focus: Focus | None, side: str | None, key: str) -> int:
    """What the trend ``key`` of the team on ``side`` going UP says of the focus: +1 in favour, -1 against, 0 nothing. Pure."""
    if focus is None or side not in ("home", "away"):
        return 0
    if focus.market == "OU":
        if over_key(focus.selection, focus.line) != key:
            return 0
        return {"Over": 1, "Under": -1}.get(focus.selection, 0)
    if focus.market == "AH":
        return handicap_relation(focus.selection, focus.line).get((side, key), 0)
    return RELATION.get((focus.market, focus.selection), {}).get((side, key), 0)


def stat_id(f: stat_facts.Fact) -> str:
    """The id a statistical fact is cited by: its team, its trend and the period of its document."""
    return f"S:{f.team_id}:{f.key}:{f.scope}:{f.context}"


def stat_item(f: stat_facts.Fact, *, side: str | None, team: str | None, focus: Focus | None) -> Item:
    """A citable statistical fact as an item of the plan: its frequency, its sample, its league's reference and its interval."""
    sign = relation_of(focus, side, f.key) * (1 if f.weight > 0 else -1 if f.weight < 0 else 0)
    params = {"team": team, "key": f.key, "family": f.family, "line": f.line, "hits": f.hits, "n": f.n, "league_pct": f.league_pct,
              "wilson_pct": [f.wilson_low_pct, f.wilson_high_pct], "percentile": f.percentile, "scope": f.scope, "context": f.context,
              "direction": "mas_que_la_liga" if f.weight > 0 else "menos_que_la_liga"}
    return Item(stat_id(f), "stat.trend", side, {k: v for k, v in params.items() if v is not None}, f.document_id, f.computed_at, f.n,
                True, f.weight, FAVOUR if sign > 0 else AGAINST if sign < 0 else None)


def _stats(inp: Input) -> list[Item]:
    """The statistical facts of the two teams as items, the heaviest first (weight, then id: the same documents, the same order). A fact of a
    team that is not one of the two, or one computed after the plan's moment, is not read. A trend exactly at its league's rate IS a statistic:
    it is never an observation, and it is what tells «nothing departs from the league» from «there are no statistics»."""
    sides = {inp.home_team_id: ("home", inp.context.home), inp.away_team_id: ("away", inp.context.away)}
    out = []
    for f in inp.stats:
        if f.team_id not in sides or f.team_id is None:
            continue
        if f.computed_at is None or f.computed_at > inp.context.at:
            continue
        side, team = sides[f.team_id]
        out.append(stat_item(f, side=side, team=team, focus=inp.focus))
    return sorted(out, key=lambda i: (-abs(i.weight or 0.0), i.id))


def _take(items: Sequence[Item], most: int, per_team: int) -> list[Item]:
    """The first ``most`` of ``items`` (the heaviest first), at most ``per_team`` of one side, and one trend of a team once: the same trend
    read over another period (the season, the last five, at home) is the same observation, and only its heaviest reading is told."""
    taken: list[Item] = []
    for i in items:
        if len(taken) == most:
            break
        if any(t.side == i.side and t.params.get("key") == i.params.get("key") for t in taken):
            continue
        if sum(1 for t in taken if t.side == i.side) < per_team:
            taken.append(i)
    return taken


# ── the six answers ────────────────────────────────────────────────────────────────────────────────────────

def _observed(inp: Input, stats: Sequence[Item]) -> Answer:
    code = QUESTIONS[0]
    if not stats:
        return Answer(code, abstention=NO_STATISTICS)
    far = [i for i in stats if abs(i.weight or 0.0) >= MIN_WEIGHT]
    pool = [i for i in far if i.relation == FAVOUR] if inp.focus is not None else far
    chosen = _take(pool, MAX_OBSERVED, MAX_PER_TEAM)
    if chosen:
        return Answer(code, tuple(i.id for i in chosen))
    return Answer(code, abstention=NO_FAVOUR if far else EMPTY[code])


def _context_item(f: v1.PlanFact) -> Item:
    sample = f.params.get("n")
    return Item(f.id, f.kind, f.side, dict(f.params), f.source, f.known_at, sample if isinstance(sample, int) and not isinstance(sample, bool) else None,
                f.kind not in NOT_QUICK)


def _ranked(facts: Sequence[v1.PlanFact], kinds: frozenset[str], most: int) -> list[v1.PlanFact]:
    """The context facts of those kinds, the mandatory ones first, then by the score ``content-plan-v1`` gave them, then by id."""
    mine = sorted((f for f in facts if f.kind in kinds), key=lambda f: (not f.mandatory, -f.score, f.id))
    return mine[:most]


def _matters(inp: Input) -> tuple[Answer, list[Item]]:
    code = QUESTIONS[1]
    chosen = [*_ranked(inp.context.facts, STAKES, MAX_STAKES), *_ranked(inp.context.facts, PEOPLE, MAX_PEOPLE)]
    items = [_context_item(f) for f in chosen]
    return Answer(code, tuple(i.id for i in items), tuple(f.id for f in chosen if f.mandatory), None if items else EMPTY[code]), items


def _wrong(inp: Input, stats: Sequence[Item]) -> tuple[Answer, list[Item]]:
    code = QUESTIONS[3]
    contrary = next((i for i in stats if i.relation == AGAINST and abs(i.weight or 0.0) >= MIN_WEIGHT), None)
    risks = [_context_item(f) for f in _ranked(inp.context.facts, RISKS, MAX_RISKS)]
    block: dict[str, Any] = {"contrary": None if contrary is None else contrary.id}
    focus = inp.focus
    if focus is not None and focus.stated and focus.p is not None:
        block["complement"] = round(1.0 - focus.p, 6)
        block["reading_id"] = focus.reading_id
    elif focus is not None:
        block["complement_missing"] = "cifra_en_bruto" if focus.p is not None and focus.base == RAW else "sin_cifra"
    ids = (*((contrary.id,) if contrary is not None else ()), *(i.id for i in risks))
    return Answer(code, ids, (contrary.id,) if contrary is not None else (), None if ids or "complement" in block else EMPTY[code], block), risks


def _price(inp: Input) -> tuple[Answer, bool]:
    """The price block of the focus and whether it is a support of the level of evidence (a sufficient reference that is not old)."""
    code = QUESTIONS[4]
    p = inp.price
    if inp.focus is None or p is None or p.books < 1 or p.consensus is None:
        return Answer(code, abstention=EMPTY[code]), False
    block: dict[str, Any] = {"reference": "consenso_vigente", "consensus": round(p.consensus, 6), "books": p.books,
                             "as_of": None if p.as_of is None else p.as_of.isoformat(), "age_minutes": p.age_minutes}
    if p.best_odds is not None:
        block |= {"best_odds": p.best_odds, "bookmaker": p.bookmaker}
    if p.books < MIN_BOOKS or p.fair_odds is None:
        return Answer(code, abstention=NO_REFERENCE, block=block), False
    block["fair_odds"] = p.fair_odds
    fresh = p.age_minutes is not None and p.age_minutes <= MAX_PRICE_AGE_MINUTES
    return Answer(code, block=block), fresh


def coverage_of(c: CoverageIn | None) -> str:
    if c is None:
        return NO_RECORD
    return COVERED if c.searched else NOT_COVERED


def level_of(supports: Sequence[str], contradicted: bool) -> str:
    """``evidence-level-v1``: how much the reading stands on, from the supports it has and whether a contrary fact weighs as much. ``alta``
    needs the statistical support among three or more: what is known around a match does not make up for observing nothing strong. Pure."""
    held = set(supports) & set(SUPPORTS)
    if SUPPORTS[0] in held and len(held) >= 3 and not contradicted:
        return "alta"
    return "media" if len(held) >= 2 else "baja"


def state_of(decision: DecisionIn | None) -> str:
    if decision is None:
        return "informativo"
    return STATE_OF.get(decision.state.strip().upper(), "en_estudio")


def build(inp: Input) -> Plan:
    """The plan of six questions of a match. Pure."""
    ctx = inp.context
    stats = _stats(inp)
    observed = _observed(inp, stats)
    matters, context_items = _matters(inp)
    wrong, risk_items = _wrong(inp, stats)
    price, price_supports = _price(inp)
    coverage = coverage_of(inp.coverage)

    by = {i.id: i for i in stats}
    told = [by[i] for i in observed.facts] + context_items
    contrary = by.get(str(wrong.block.get("contrary")))
    told += ([contrary] if contrary is not None else []) + risk_items
    items = list({i.id: i for i in told}.values())

    seen = [by[i] for i in observed.facts]
    best = abs(seen[0].weight or 0.0) if seen else 0.0
    supports = [s for s, has in zip(SUPPORTS, (best >= STRONG_WEIGHT, any(i.kind in CERTAIN for i in context_items), price_supports,
                                               coverage == COVERED), strict=True) if has]
    contradicted = contrary is not None and abs(contrary.weight or 0.0) >= best
    level = level_of(supports, contradicted)

    cited = [{"id": i.id, "source": i.source, "known_at": None if i.known_at is None else i.known_at.isoformat(), "sample": i.sample}
             for i in items]
    focus = inp.focus
    if focus is not None and focus.stated:
        cited.append({"id": f"F:{focus.reading_id}", "source": "forecast-v2", "known_at": None, "sample": None, "base": focus.base})
    if "consensus" in price.block:
        cited.append({"id": "P:consenso_vigente", "source": "C-14", "known_at": price.block["as_of"], "sample": price.block["books"]})
    backs = Answer(QUESTIONS[2], tuple(i.id for i in items), abstention=None if cited else EMPTY[QUESTIONS[2]], block={"citations": cited})

    state = state_of(inp.decision)
    if focus is None:
        conclusion = Answer(QUESTIONS[5], abstention=EMPTY[QUESTIONS[5]], block={"template": "sin_seleccion", "level": level})
    else:
        conclusion = Answer(QUESTIONS[5], block={
            "template": f"{state}_{level}", "state": state, "level": level, "supports": list(supports),
            "missing": [s for s in SUPPORTS if s not in supports], "contradicted": contradicted, "coverage": coverage,
            "engine": None if inp.decision is None else inp.decision.engine})
    return Plan(ctx.fixture_id, ctx.at, ctx.home, ctx.away, ctx.competition, focus, tuple(items),
                (observed, matters, backs, wrong, price, conclusion), coverage, level, tuple(supports), contradicted, ctx.hash)


__all__ = [
    "AGAINST",
    "BASES",
    "CERTAIN",
    "COVERAGE",
    "COVERED",
    "EMPTY",
    "FAVOUR",
    "LEVELS",
    "LEVEL_VERSION",
    "MAX_OBSERVED",
    "MAX_PEOPLE",
    "MAX_PER_TEAM",
    "MAX_PRICE_AGE_MINUTES",
    "MAX_RISKS",
    "MAX_STAKES",
    "MIN_BOOKS",
    "MIN_WEIGHT",
    "NEAR_LINE",
    "NOT_COVERED",
    "NOT_QUICK",
    "NO_FAVOUR",
    "NO_RECORD",
    "NO_REFERENCE",
    "NO_STATISTICS",
    "OVER_KEYS",
    "PEOPLE",
    "QUESTIONS",
    "RAW",
    "RELATION",
    "RISKS",
    "STAKES",
    "STATES",
    "STATE_OF",
    "STRONG_WEIGHT",
    "SUPPORTS",
    "VERSION",
    "Answer",
    "CoverageIn",
    "DecisionIn",
    "Focus",
    "Input",
    "Item",
    "Plan",
    "PriceIn",
    "build",
    "coverage_of",
    "level_of",
    "relation_of",
    "stat_id",
    "stat_item",
    "state_of",
]
