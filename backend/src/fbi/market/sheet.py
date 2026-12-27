"""The sheet of a match (sixth axis, IA-559, ``sheet-v1``): every market, line and selection with what the owner asked to see together. Pure.

THE OWNER'S POINT 9.3 (24 Dec 2026). For each evaluation: PrediGol's probability, the probability implied by the odds, the market's probability
without the margin, the uncertainty of the estimate, the quality and coverage of the data, the state of calibration and the risks of the market.
Each of the seven lived in its own module (the review of the axis, 25 Dec: «no están en un solo sitio»), and a selection our houses do not price had
none of them. His answer of 25 Dec adds the other half: «calcular la probabilidad de todo», priced by our houses or not, and for what they do not
price the odds PrediGol itself would set - so that a pick can say «no la veo en nuestras casas; si usted la encuentra a tanto o más, tiene valor».

WHAT A ROW SAYS. One selection of one line of one market of one match:

    price ........ what our houses say now: the best odds and whose they are, how many houses price it, the probability the best odds imply
                   (``1 / odds``, margin included) and the market's probability without the margin (the consensus of the houses that price the
                   whole line, ``fbi.market.in_force.implied``), with the age of the price
    estimate ..... PrediGol's figure: the probability that the selection wins and that the stake comes back, the model's own number beside the
                   sealed one, what it rests on (a champion calibrator, a line verified against results, or the model alone and why), where it
                   came from, and the error MEASURED for that kind of figure against matches already played (``error``; None: nobody measured it)
    own_odds ..... the odds at which the bet breaks even on PrediGol's figure
    min_odds ..... the lowest odds with value: break-even on the CAUTIOUS figure (``cautious``)
    verdict ...... which of the six classes of point 9.4 the row belongs to, and why it is not in the ones it is not

ONE FOOTING FOR EVERY LINE (``decided``). A whole line can return the stake and a quarter line is half the stake on each neighbouring line; the
model's figure keeps those matches in and a price does not. Everything here is on the terms of a bet that is decided: ``win / (1 - push)``. For a
quarter line ``win`` and ``push`` are the averages of its two legs (``fbi.models.lines``) and the same expression is exactly the break-even of the
split stake, so one formula serves every line and the odds of a row can be set beside its price.

THE CAUTIOUS FIGURE (``cautious``). The measured error is taken off PrediGol's figure; and where our houses give a consensus, the figure is first
brought down to the consensus when it stands above it. Why: PrediGol has not shown that it beats the market. Measured in production on 25 Dec 2026,
every champion calibrator in force (eleven, the five core markets) scores the same as the market's own consensus or a little worse (log loss
0.5844 against 0.5838 for the result, 0.6267 against 0.6259 for the goals...), and each of them weighs the model NEGATIVELY (-0.15 to -0.27) next
to a market weight above one: a sealed figure is the market's, pushed away from what the model says. So a sealed figure four points above the
consensus is not four points of value - it is where the model disagrees most with the houses - and the owner's 9.3 says it in his own words: «no
quiero que se vuelva a presentar una diferencia frente a la cuota como si por sí sola demostrara valor real». With no consensus to lean on (a
selection our houses do not price) the figure is PrediGol's alone, less its error.

THE SIX CLASSES OF 9.4. Three steps one after the other, two flags, and what is left out:

    1  disponible ............ at least one of our houses prices it now
    2  con datos suficientes . PrediGol has a figure for it, its market has a settlement rule and the competition's data is fit for a model
    3  calibrada ............. that figure is sealed: a validated calibrator applied, or a line verified against results and signed
    4  merece investigación .. a sealed figure priced by ``MIN_BOOKS`` houses with a consensus and no outlier, with at least one OBJECTIVE reason to
                               spend research on it (``REASONS``, IA-583): best odds at or above ``min_odds``; a consensus that has moved
                               ``MOVED_POINTS`` or more in a day; a side known to be without ``MEN_OUT`` of its usual minutes; or a change on a bench told
                               by a source that counts - each in the markets it bears on. A difference between our figure and the market is never one
    5  elegible .............. a sealed figure in a market the catalogue holds ``evaluable`` (decision n.º 7 of 16 Nov 2026), priced by
                               ``MIN_BOOKS`` houses with a consensus, a fresh price and no outlier: it may be CONSIDERED for a pick. Which
                               of them becomes one, and with what argument, belongs to the seventh axis
    6  no recomendar ......... the market can never be evaluated (no settlement rule, out of scope, no results to settle it with), or the
                               competition's data is not fit. That our houses do not price a market is NOT this class

``klass`` is the one a row is listed under: 6, else 5, else 4, else the last of 1-2-3 it passes; ``passed`` has every class it belongs to. A row
our houses do not price skips class 1 and can be «calibrada, sin precio en nuestras casas»: it carries ``own_odds`` and ``min_odds`` and nothing
to compare them with. Nothing here publishes anything: the sheet is the owner's (the report ``scripts/ia_market_sheet.py``); what a reader sees
keeps its own rules (``fbi.api.services.forecast``, IA-394), and what a pick reads is the seventh axis'.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass, replace
from decimal import Decimal
from typing import Final

VERSION: Final = "sheet-v1"

AVAILABLE: Final = 1
WITH_DATA: Final = 2
CALIBRATED: Final = 3
RESEARCH: Final = 4
ELIGIBLE: Final = 5
NOT_RECOMMENDED: Final = 6
CLASS_NAMES: Final = {AVAILABLE: "disponible", WITH_DATA: "con_datos", CALIBRATED: "calibrada", RESEARCH: "investigar",
                      ELIGIBLE: "elegible", NOT_RECOMMENDED: "no_recomendar"}

MIN_BOOKS: Final = 3
"""The houses a consensus needs (``fbi.api.services.market_status.MIN_BOOKS``, decision n.º 7; a test holds the two equal)."""
FRESH_MINUTES: Final = 180
"""A price older than this parks a selection (``fbi.intel.decision.MAX_PRICE_AGE``, 3 hours; a test holds the two equal)."""
OUTLIER_EDGE: Final = 0.25
"""Best odds this far above the consensus are one house's stale or mistaken quote (``fbi.userdata.records.OUTLIER_EDGE``; a test holds the two
equal): never a reason to research, let alone a pick."""
MIN_P: Final = 0.01
"""No odds are set for a probability under one in a hundred once the error is taken off: the figure says nothing there."""

NO_OFFER: Final = "no_ofrecer"
EVALUABLE: Final = "evaluable"

BY_PRICE: Final = "cuota_con_valor"
BY_MOVE: Final = "cuota_movida"
BY_MEN: Final = "faltan_habituales"
BY_BENCH: Final = "cambio_de_entrenador"
REASONS: Final = (BY_PRICE, BY_MOVE, BY_MEN, BY_BENCH)
"""Why a row is worth research (class 4), in the order they are said."""
MOVED_POINTS: Final = 3.0
"""How far the consensus of a line has to have moved in a day, in points. Measured on 17,642 lines of corners and cards of 3,718 matches (Oct to Dec 2026):
one line in ten moves this much, and then what happened went 5.7 points further that way than the houses said a day before; under it the price of a
day before is as good as the last one. Something was learnt in between: that is what research is for."""
MEN_OUT: Final = 0.18
"""The part of the usual minutes of a side that has to be known to be missing: two men who always play. One match in seven of those with a list of absences
has as much a day before; in their official sheets a quarter of the minutes was missing in the end, against a sixth in the others (1,116 matches). Until those
sheets are in, no figure knows it (IA-578)."""
BEARS_ON: Final[Mapping[str, frozenset[str]]] = {
    BY_MEN: frozenset({"result", "goals", "goals_half", "corners", "shots"}),
    BY_BENCH: frozenset({"result", "goals", "goals_half"}),
}
"""The families of markets a reason of the whole match bears on: who plays, the counts it was measured to move (IA-578: not the cards nor the fouls), the
result and the goals; who leads a team, the result and the goals."""
NO_PRICES: Final = "sin_cuotas"
"""The one reason of ``no_ofrecer`` that speaks of our houses and not of the market: nobody priced it in the catalogue's window
(``fbi.api.services.market_status.REASONS``). The owner's answer of 25 Dec 2026 is about exactly those markets - a probability and PrediGol's
own odds for what our houses do not carry - so it does not stop a row; every other reason does (no settlement rule, out of scope, no
results to settle it with)."""

# why a row is not in a class (stable codes: the report and, later, the contract translate them)
WHY_NOT_OFFERED: Final = "no_se_ofrece"
WHY_DATA_NOT_FIT: Final = "datos_de_la_competicion"
WHY_NO_FIGURE: Final = "sin_cifra_propia"
WHY_NO_RULE: Final = "sin_regla_de_liquidacion"
WHY_UNSEALED: Final = "sin_calibrar"
WHY_NO_PRICE: Final = "sin_precio_en_nuestras_casas"
WHY_FEW_BOOKS: Final = "menos_de_tres_casas"
WHY_NO_CONSENSUS: Final = "sin_consenso_de_las_casas"
WHY_NO_ERROR: Final = "error_sin_medir"
WHY_BELOW_MIN: Final = "cuota_bajo_la_minima"
WHY_OUTLIER: Final = "precio_atipico"
WHY_STATE: Final = "mercado_no_evaluable"
WHY_STALE: Final = "precio_viejo"
WHY_NOTHING: Final = "sin_precio_ni_cifra"

# the risks of a row (9.3: «riesgos particulares del mercado»)
RISK_PUSH: Final = "puede_devolver"
RISK_QUARTER: Final = "linea_de_cuarto"
RISK_FEW_BOOKS: Final = "pocas_casas"
RISK_STALE: Final = "precio_viejo"
RISK_OUTLIER: Final = "precio_atipico"
RISK_UNSEALED: Final = "sin_calibrar"
RISK_NO_ERROR: Final = "error_sin_medir"
RISK_FROM_MATRIX: Final = "linea_no_guardada"
DERIVED_SOURCES: Final = frozenset({"matrix", "ladder"})
"""The sources of a figure nobody stored for its own line: read off the goal model's score matrix, or off the half lines beside it (a whole
or a quarter line of a count). The arithmetic is exact; the figure was never scored against results on that very line."""
RISK_ABOVE_MARKET: Final = "por_encima_del_mercado"
"""PrediGol's figure stands above the consensus by more than its measured error: where the model disagrees most with the houses, not value."""


@dataclass(frozen=True, slots=True)
class Price:
    """What our houses say of a selection now. ``p_market`` is on the terms of a decided bet (each house's prices of the line normalised to
    their total, then the mean over the houses that price the whole line); None when no house prices the whole line."""

    best_odds: float
    house: str
    books: int
    p_market: float | None
    market_books: int
    age_minutes: int

    @property
    def p_implied(self) -> float:
        """The probability the best odds imply, margin included."""
        return 1.0 / self.best_odds


@dataclass(frozen=True, slots=True)
class Estimate:
    """PrediGol's figure for a selection. ``win`` is the stated figure (the sealed one where a calibrator applies) and ``win_model`` the model's
    own; ``error`` is the error measured for this kind of figure against results, as a probability, over ``error_n`` settled figures."""

    win: float
    push: float
    win_model: float
    sealed: bool
    basis: str
    origin: str
    model: str
    source: str
    error: float | None = None
    error_n: int | None = None
    error_source: str | None = None

    @property
    def p(self) -> float | None:
        """The figure on the terms of a decided bet."""
        return decided(self.win, self.push)

    @property
    def p_model(self) -> float | None:
        return decided(self.win_model, self.push)


@dataclass(frozen=True, slots=True)
class Verdict:
    """The classes of a row: ``klass`` is the one it is listed under and ``passed`` every one it belongs to. ``why`` says why it is not
    eligible (None when it is) and ``research_why`` why there is no objective reason to research it (None when there is one)."""

    klass: int
    passed: frozenset[int]
    why: str | None
    detail: str | None = None
    research_why: str | None = None
    reasons: tuple[str, ...] = ()
    """The objective reasons to research it, in the order of ``REASONS``; none, no research."""

    @property
    def name(self) -> str:
        return CLASS_NAMES[self.klass]

    @property
    def research(self) -> bool:
        return RESEARCH in self.passed

    @property
    def eligible(self) -> bool:
        return ELIGIBLE in self.passed


def decided(win: float, push: float) -> float | None:
    """The probability that a bet which is decided is won: what wins over what does not come back. None when nothing can be decided."""
    rest = 1.0 - push
    if rest <= 0 or win < 0:
        return None
    return min(1.0, win / rest)


def odds_of(p: float | None) -> float | None:
    """The odds at which a bet of probability ``p`` breaks even, to three places; None when there is nothing to price."""
    if p is None or p < MIN_P or p > 1.0:
        return None
    return round(1.0 / p, 3)


def own_odds(e: Estimate | None) -> float | None:
    """The odds PrediGol would set: break-even on its own figure."""
    return None if e is None else odds_of(e.p)


def cautious(e: Estimate | None, price: Price | None = None) -> float | None:
    """The figure the lowest odds with value are set on: PrediGol's - brought down to the houses' consensus where it stands above one - with
    its measured error taken off. None while the error is not measured, or when nothing is left to say."""
    if e is None or e.error is None:
        return None
    p = e.p
    if p is None:
        return None
    if price is not None and price.p_market is not None:
        p = min(p, price.p_market)
    low = p - e.error
    return low if low >= MIN_P else None


def min_odds(e: Estimate | None, price: Price | None = None) -> float | None:
    """The lowest odds with value: break-even on the cautious figure."""
    return odds_of(cautious(e, price))


def quarter_line(line: Decimal) -> bool:
    """A line that splits the stake between its two neighbours (-0.25, 2.75)."""
    return abs(line * 4) % 2 == 1


def whole_line(line: Decimal) -> bool:
    return line == line.to_integral_value()


def outlier(price: Price) -> bool:
    """The best odds sit more than ``OUTLIER_EDGE`` above the consensus of the houses."""
    return price.p_market is not None and price.best_odds * price.p_market - 1.0 > OUTLIER_EDGE


def never_offered(state: str, state_reason: str | None) -> bool:
    """The catalogue holds the market ``no_ofrecer`` for a reason that is not the lack of prices in our houses."""
    return state == NO_OFFER and state_reason != NO_PRICES


def _consensus_why(price: Price | None) -> tuple[str, str | None] | None:
    """Why the houses give nothing to lean on for this selection, or None when they do."""
    if price is None:
        return WHY_NO_PRICE, None
    if price.books < MIN_BOOKS:
        return WHY_FEW_BOOKS, str(price.books)
    if price.p_market is None:
        return WHY_NO_CONSENSUS, None
    if outlier(price):
        return WHY_OUTLIER, None
    return None


def research_why(price: Price | None, estimate: Estimate) -> str | None:
    """Why a sealed figure has no objective reason to be researched; None when it has one: enough houses, a consensus, and best odds at or
    above the lowest odds with value."""
    found = _consensus_why(price)
    if found is not None:
        return found[0]
    assert price is not None
    floor = min_odds(estimate, price)
    if floor is None:
        return WHY_NO_ERROR
    return None if price.best_odds >= floor else WHY_BELOW_MIN


def eligible_why(price: Price | None, state: str) -> tuple[str, str | None] | None:
    """Why a sealed figure may not be considered for a pick; None when it may."""
    found = _consensus_why(price)
    if found is not None:
        return found
    assert price is not None
    if state != EVALUABLE:
        return WHY_STATE, state
    if price.age_minutes > FRESH_MINUTES:
        return WHY_STALE, str(price.age_minutes)
    return None


def classify(*, price: Price | None, estimate: Estimate | None, state: str, state_reason: str | None, has_rule: bool,
             data_fit: bool) -> Verdict:
    """The classes of a row. ``state`` is the catalogue's of its market (``market-states-v1``); ``has_rule``: its market has a settlement rule
    that can be checked; ``data_fit``: the competition's data is fit for a model and the match is not quarantined."""
    priced: frozenset[int] = frozenset({AVAILABLE}) if price is not None else frozenset()
    if price is None and estimate is None:
        return Verdict(NOT_RECOMMENDED, frozenset(), WHY_NOTHING, None, WHY_NOTHING)
    if never_offered(state, state_reason):
        return Verdict(NOT_RECOMMENDED, priced, WHY_NOT_OFFERED, state_reason, WHY_NOT_OFFERED)
    if not data_fit:
        return Verdict(NOT_RECOMMENDED, priced, WHY_DATA_NOT_FIT, None, WHY_DATA_NOT_FIT)
    passed = set(priced)

    def stop(why: str, detail: str | None = None) -> Verdict:
        """A row without a sealed figure: neither eligible nor worth research, for the one reason."""
        return Verdict(max(passed) if passed else NOT_RECOMMENDED, frozenset(passed), why, detail, why)

    if estimate is None:
        return stop(WHY_NO_FIGURE)
    if not has_rule:
        return stop(WHY_NO_RULE)
    passed.add(WITH_DATA)
    if not estimate.sealed:
        return stop(WHY_UNSEALED, estimate.basis)
    passed.add(CALIBRATED)
    no_research = research_why(price, estimate)
    if no_research is None:
        passed.add(RESEARCH)
    not_eligible = eligible_why(price, state)
    if not_eligible is None:
        passed.add(ELIGIBLE)
    why, detail = not_eligible if not_eligible is not None else (None, None)
    return Verdict(_listed(passed), frozenset(passed), why, detail, no_research, (BY_PRICE,) if no_research is None else ())


def _listed(passed: Collection[int]) -> int:
    """The class a row with a sealed figure is listed under."""
    return ELIGIBLE if ELIGIBLE in passed else RESEARCH if RESEARCH in passed else CALIBRATED


def risks(*, line: Decimal, price: Price | None, estimate: Estimate | None, extra: Iterable[str] = ()) -> tuple[str, ...]:
    """What can go wrong with a row whatever its figure (9.3), in a fixed order; ``extra``: what the caller knows of its market (the
    settlement rule's own warning, a count that is not recorded after extra time)."""
    found: list[str] = []
    if estimate is not None and estimate.push > 0 and not quarter_line(line):
        found.append(RISK_PUSH)
    if quarter_line(line):
        found.append(RISK_QUARTER)
    if price is not None:
        if price.books < MIN_BOOKS:
            found.append(RISK_FEW_BOOKS)
        if price.age_minutes > FRESH_MINUTES:
            found.append(RISK_STALE)
        if outlier(price):
            found.append(RISK_OUTLIER)
    if estimate is not None:
        if not estimate.sealed:
            found.append(RISK_UNSEALED)
        if estimate.error is None:
            found.append(RISK_NO_ERROR)
        if estimate.source in DERIVED_SOURCES:
            found.append(RISK_FROM_MATRIX)
        p = estimate.p
        if (price is not None and price.p_market is not None and p is not None and estimate.error is not None
                and p - price.p_market > estimate.error):
            found.append(RISK_ABOVE_MARKET)
    return (*found, *(x for x in extra if x not in found))


@dataclass(frozen=True, slots=True)
class Row:
    """One selection of one line of one market of the sheet."""

    unit: str
    family: str
    period: str
    subject: str
    kind: str
    line: Decimal
    selection: str
    price: Price | None
    estimate: Estimate | None
    state: str
    state_reason: str | None
    rule_key: str | None
    verdict: Verdict
    risks: tuple[str, ...]

    @property
    def own_odds(self) -> float | None:
        return own_odds(self.estimate)

    @property
    def min_odds(self) -> float | None:
        return min_odds(self.estimate, self.price)

    @property
    def cautious(self) -> float | None:
        return cautious(self.estimate, self.price)

    @property
    def gap(self) -> float | None:
        """PrediGol's figure minus the market's, both on the terms of a decided bet; None without one of them."""
        if self.price is None or self.price.p_market is None or self.estimate is None or self.estimate.p is None:
            return None
        return self.estimate.p - self.price.p_market


def row(*, unit: str, family: str, period: str, subject: str, kind: str, line: Decimal, selection: str, price: Price | None,
        estimate: Estimate | None, state: str, state_reason: str | None, rule_key: str | None, data_fit: bool,
        market_risks: Iterable[str] = ()) -> Row:
    """A row with its verdict and its risks."""
    verdict = classify(price=price, estimate=estimate, state=state, state_reason=state_reason, has_rule=rule_key is not None,
                       data_fit=data_fit)
    return Row(unit, family, period, subject, kind, line, selection, price, estimate, state, state_reason, rule_key, verdict,
               risks(line=line, price=price, estimate=estimate, extra=market_risks))


def researched(r: Row, found: Collection[str]) -> Row:
    """The row with the reasons to research it that only its match says - the price moved, the men who are out, a new coach - beside the one its own price
    gives. A row with no sealed figure, or without houses enough to lean on, is worth no research whatever happened."""
    if CALIBRATED not in r.verdict.passed or _consensus_why(r.price) is not None:
        return r
    reasons = tuple(x for x in REASONS if x in found or x in r.verdict.reasons)
    if reasons == r.verdict.reasons:
        return r
    passed = r.verdict.passed | {RESEARCH}
    return replace(r, verdict=replace(r.verdict, klass=_listed(passed), passed=passed, research_why=None, reasons=reasons))


def count_by_class(rows: Iterable[Row]) -> dict[int, int]:
    """How many rows of a sheet BELONG to each class (every class present, zero included): a row counts in every class it passes, and in
    class 6 when it is listed there."""
    out = dict.fromkeys(CLASS_NAMES, 0)
    for r in rows:
        for k in r.verdict.passed:
            out[k] += 1
        if r.verdict.klass == NOT_RECOMMENDED:
            out[NOT_RECOMMENDED] += 1
    return out
