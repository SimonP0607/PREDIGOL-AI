"""The explanation of a PARLAY: why these selections may be combined and what the combination risks (finding of the captures of 1-Dec-2026;
``parlay-explanation-v1``).

A parlay's card showed the odds, a percentage and a result. The owner's brief asks that it say what each selection is, why the selections may
go together, and what the joint risk is. This module is the pure part, written only from the parlay as it was stored and from the explanation
of each of its picks (``fbi.chronicle.pick_explanation``) - no model, no free text:

    CHECKS      ten conditions, each ``cumple`` (met), ``no_cumple`` (not met) or ``sin_medir`` (there is nothing to measure it with, and the
                text says so instead of assuming it): every selection can be explained; every price is valid and was in force; the matches are
                distinct and no team repeats; the dependence between selections (distinct matches are ASSUMED independent: nobody measured
                it for this parlay); the joint probability is the product of the selections' lower probabilities (the one stored, never a
                better-looking one); the combined odds are the product of the odds; every conflict of a selection is shown; the settlement
                agrees with the legs; and a parlay of evaluation is never presented as a recommendation
    JOINT RISK  the probability that every selection wins as «1 in N», the weakest selection, and what each selection does to the whole: the
                probability and the odds the parlay would have without it

``verdict``: ``combinable`` when no check fails, ``no_combinable`` when one does (a repeated match, odds that are not the product, a settlement that
contradicts the legs). A check that cannot be measured does not make it fail, and is said. The same inputs give the same explanation.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Final

VERSION: Final = "parlay-explanation-v1"
CHECKS: Final = ("selecciones_explicables", "precios_vigentes", "partidos_distintos", "dependencia", "probabilidad_conjunta", "cuota_combinada",
                 "conflictos_visibles", "liquidacion", "no_es_recomendacion")
MAX_PRICE_AGE: Final = timedelta(hours=3)
"""The same age from which the decision calls a price stale (``fbi.intel.decision.MAX_PRICE_AGE``)."""
MAX_PER_COMPETITION: Final = 2
"""The builder lets at most two legs of one competition in (``fbi.parlays.builder``)."""
PROB_TOLERANCE: Final = 0.002
ODDS_TOLERANCE: Final = 0.005
"""The stored probability is kept to six decimals and the odds to two: a product that differs by less is the same figure."""

CUMPLE, NO_CUMPLE, SIN_MEDIR = "cumple", "no_cumple", "sin_medir"
COMBINABLE, NO_COMBINABLE = "combinable", "no_combinable"
ES, EN = "es", "en"


@dataclass(frozen=True, slots=True)
class LegIn:
    leg_no: int
    fixture_id: int
    home_team_id: int
    away_team_id: int
    competition_id: int
    odds: float
    p_low: float
    price_at: datetime | None
    status: str
    """``PENDING``, ``WIN``, ``LOSS`` or another settled state, as the leg was stored."""
    verdict: str | None
    """The verdict of the pick's explanation; None when it was not built."""
    qualified: bool
    conflicts: tuple[str, ...] = ()
    why: Mapping[str, Any] | None = None
    """IA-270 (C-02): the short why of the leg's pick (``pick_explanation.why_short_of``), the same sentence Picks and Inicio show; None
    when the pick's explanation was not built or nothing backs it."""


@dataclass(frozen=True, slots=True)
class ParlayIn:
    parlay_id: int
    source: str
    """``qualified`` (a recommendation that passed its gates) or ``evaluation`` (the owner's preview)."""
    combined_odds: float
    p_all_low: float
    ready_at: datetime
    legs: tuple[LegIn, ...]
    settled_at: datetime | None = None
    profit_units: float | None = None


@dataclass(frozen=True, slots=True)
class Check:
    code: str
    state: str
    params: dict[str, Any]
    es: str
    en: str

    def as_json(self) -> dict[str, Any]:
        return {"code": self.code, "state": self.state, "params": dict(self.params), "es": self.es, "en": self.en}


@dataclass(frozen=True, slots=True)
class Effect:
    """What a selection does to the whole: the parlay without it."""

    leg_no: int
    p_without: float
    odds_without: float

    def as_json(self) -> dict[str, Any]:
        return {"leg_no": self.leg_no, "p_without": round(self.p_without, 4), "odds_without": round(self.odds_without, 2)}


@dataclass(frozen=True, slots=True)
class Explanation:
    parlay_id: int
    verdict: str
    checks: tuple[Check, ...]
    one_in: int | None
    weakest: int | None
    effects: tuple[Effect, ...]
    risk_es: str
    risk_en: str
    version: str = VERSION
    legs: tuple[tuple[int, Mapping[str, Any] | None], ...] = ()
    """IA-270 (C-02): each leg's number and its short why, in order."""

    def check(self, code: str) -> Check:
        return next(c for c in self.checks if c.code == code)

    def failed(self) -> tuple[str, ...]:
        return tuple(c.code for c in self.checks if c.state == NO_CUMPLE)

    def unmeasured(self) -> tuple[str, ...]:
        return tuple(c.code for c in self.checks if c.state == SIN_MEDIR)

    def as_json(self) -> dict[str, Any]:
        return {"version": self.version, "parlay_id": self.parlay_id, "verdict": self.verdict, "one_in": self.one_in, "weakest": self.weakest,
                "risk": {"es": self.risk_es, "en": self.risk_en}, "checks": [c.as_json() for c in self.checks],
                "effects": [e.as_json() for e in self.effects],
                "legs": [{"leg_no": n, "why_short": None if w is None else dict(w)} for n, w in self.legs]}


def _product(values: Sequence[float]) -> float:
    out = 1.0
    for v in values:
        out *= v
    return out


def _check(code: str, state: str, es: str, en: str, **params: Any) -> Check:
    return Check(code, state, params, es, en)


def _listed(nos: Sequence[int]) -> str:
    return ", ".join(str(n) for n in nos)


def _explicables(p: ParlayIn) -> Check:
    missing = [leg.leg_no for leg in p.legs if leg.verdict is None]
    unbacked = [leg.leg_no for leg in p.legs if leg.verdict == "sin_respaldo"]
    if unbacked:
        return _check(CHECKS[0], NO_CUMPLE, f"Ningún dato estadístico respalda la selección {_listed(unbacked)}: no se puede explicar.",
                      f"No statistic backs selection {_listed(unbacked)}: it cannot be explained.", legs=unbacked)
    if missing:
        return _check(CHECKS[0], SIN_MEDIR, f"No se construyó la explicación de la selección {_listed(missing)}.",
                      f"The explanation of selection {_listed(missing)} was not built.", legs=missing)
    return _check(CHECKS[0], CUMPLE, "Cada selección tiene datos estadísticos que la respaldan.", "Every selection has statistics that back it.")


def _prices(p: ParlayIn) -> Check:
    bad = [leg.leg_no for leg in p.legs if leg.odds <= 1.0]
    unknown = [leg.leg_no for leg in p.legs if leg.price_at is None]
    old = [leg.leg_no for leg in p.legs if leg.price_at is not None and p.ready_at - leg.price_at > MAX_PRICE_AGE]
    if bad or old:
        both = sorted(set(bad) | set(old))
        return _check(CHECKS[1], NO_CUMPLE, f"El precio de la selección {_listed(both)} no es válido o es de más de tres horas al armarse.",
                      f"The price of selection {_listed(both)} is not valid or was more than three hours old when assembled.", legs=both)
    if unknown:
        return _check(CHECKS[1], SIN_MEDIR, f"No se guardó cuándo se tomó el precio de la selección {_listed(unknown)}.",
                      f"When the price of selection {_listed(unknown)} was taken was not stored.", legs=unknown)
    return _check(CHECKS[1], CUMPLE, "Cada precio es válido y estaba vigente al armarse.", "Every price is valid and was in force when assembled.")


def _distinct(p: ParlayIn) -> Check:
    fixtures = Counter(leg.fixture_id for leg in p.legs)
    teams = Counter(t for f in fixtures for t in {x for leg in p.legs if leg.fixture_id == f for x in (leg.home_team_id, leg.away_team_id)})
    comps = Counter(leg.competition_id for leg in p.legs)
    repeated = sorted(f for f, n in fixtures.items() if n > 1)
    shared = sorted(t for t, n in teams.items() if n > 1)
    crowded = sorted(c for c, n in comps.items() if n > MAX_PER_COMPETITION)
    if repeated or shared or crowded:
        return _check(CHECKS[2], NO_CUMPLE, "Hay selecciones del mismo partido, un equipo repetido o más de dos de una misma competición.",
                      "There are selections of one match, a team twice or more than two of one competition.",
                      fixtures=repeated, teams=shared, competitions=crowded)
    return _check(CHECKS[2], CUMPLE, "Cada selección es de un partido distinto y ningún equipo se repite.",
                  "Each selection is of a different match and no team repeats.")


def _dependence(p: ParlayIn) -> Check:
    if len({leg.fixture_id for leg in p.legs}) < len(p.legs):
        return _check(CHECKS[3], NO_CUMPLE, "Dos selecciones del mismo partido no son independientes y su probabilidad conjunta no es el producto.",
                      "Two selections of one match are not independent and their joint probability is not the product.")
    return _check(CHECKS[3], SIN_MEDIR, "Se supone que partidos distintos son independientes: no hay una medida de la dependencia de este parlay.",
                  "Different matches are assumed independent: there is no measure of this parlay's dependence.")


def _joint(p: ParlayIn) -> Check:
    product = _product([leg.p_low for leg in p.legs])
    if abs(product - p.p_all_low) > PROB_TOLERANCE:
        return _check(CHECKS[4], NO_CUMPLE, "La probabilidad mostrada no es el producto de las probabilidades de las selecciones.",
                      "The probability shown is not the product of the selections' probabilities.", product=round(product, 4), stored=p.p_all_low)
    return _check(CHECKS[4], CUMPLE, "La probabilidad conjunta es el producto de las probabilidades bajas de cada selección: una cota prudente, no una promesa.",
                  "The joint probability is the product of each selection's lower probability: a cautious bound, not a promise.",
                  product=round(product, 4), stored=p.p_all_low)


def _odds(p: ParlayIn) -> Check:
    product = _product([leg.odds for leg in p.legs])
    if abs(product - p.combined_odds) > ODDS_TOLERANCE * p.combined_odds:
        return _check(CHECKS[5], NO_CUMPLE, "La cuota combinada no es el producto de las cuotas de las selecciones.",
                      "The combined odds are not the product of the selections' odds.", product=round(product, 2), stored=p.combined_odds)
    return _check(CHECKS[5], CUMPLE, "La cuota combinada es el producto de las cuotas de las selecciones.",
                  "The combined odds are the product of the selections' odds.", product=round(product, 2), stored=p.combined_odds)


def _conflicts(p: ParlayIn) -> Check:
    found = {leg.leg_no: leg.conflicts for leg in p.legs if leg.conflicts}
    if found:
        return _check(CHECKS[6], CUMPLE, f"Las selecciones con datos en contra o en conflicto ({_listed(sorted(found))}) lo muestran en su análisis.",
                      f"The selections with data against them or in conflict ({_listed(sorted(found))}) show it in their analysis.", legs=sorted(found))
    return _check(CHECKS[6], CUMPLE, "Ninguna selección tiene un conflicto que mostrar.", "No selection has a conflict to show.", legs=[])


def _settlement(p: ParlayIn) -> Check:
    lost = [leg.leg_no for leg in p.legs if leg.status == "LOSS"]
    pending = [leg.leg_no for leg in p.legs if leg.status == "PENDING"]
    if p.settled_at is not None and pending:
        return _check(CHECKS[7], NO_CUMPLE, "El parlay figura liquidado con selecciones pendientes.", "The parlay is settled with pending selections.",
                      pending=pending)
    if p.settled_at is not None and p.profit_units is not None:
        if lost and p.profit_units > 0:
            return _check(CHECKS[7], NO_CUMPLE, "El parlay figura con ganancia aunque una selección falló.", "The parlay shows a profit though a selection lost.",
                          lost=lost)
        if not lost and not pending and p.profit_units < 0:
            return _check(CHECKS[7], NO_CUMPLE, "El parlay figura con pérdida aunque todas las selecciones acertaron.",
                          "The parlay shows a loss though every selection won.")
    if lost and pending:
        return _check(CHECKS[7], CUMPLE, f"Está perdido: la selección {_listed(lost)} falló y quedan pendientes {len(pending)}; ya no puede ganar.",
                      f"It is lost: selection {_listed(lost)} lost and {len(pending)} are pending; it can no longer win.", lost=lost, pending=pending)
    return _check(CHECKS[7], CUMPLE, "La liquidación coincide con el estado de las selecciones.", "The settlement agrees with the selections' states.",
                  lost=lost, pending=pending)


def _not_a_recommendation(p: ParlayIn) -> Check:
    if p.source == "evaluation" or any(not leg.qualified for leg in p.legs):
        return _check(CHECKS[8], CUMPLE, "Es un parlay de evaluación: se muestra para medirlo, no como recomendación.",
                      "It is an evaluation parlay: it is shown to measure it, not as a recommendation.", evaluation=True)
    return _check(CHECKS[8], CUMPLE, "Todas sus selecciones pasaron las puertas de publicación.", "Every selection passed the publication gates.", evaluation=False)


def _risk(p: ParlayIn) -> tuple[int | None, int | None, tuple[Effect, ...], str, str]:
    if not p.legs or p.p_all_low <= 0:
        return None, None, (), "No hay una probabilidad conjunta que expresar.", "There is no joint probability to express."
    one_in = max(1, round(1 / p.p_all_low))
    weakest = min(p.legs, key=lambda leg: leg.p_low)
    effects = tuple(Effect(leg.leg_no, _product([x.p_low for x in p.legs if x is not leg]), _product([x.odds for x in p.legs if x is not leg]))
                    for leg in p.legs) if len(p.legs) > 1 else ()
    es = (f"Acertar las {len(p.legs)} selecciones a la vez ocurre, a lo sumo, 1 de cada {one_in} veces; la más débil es la {weakest.leg_no}. "
          "Un solo fallo pierde el parlay entero.")
    en = (f"All {len(p.legs)} selections winning together happens, at most, 1 time in {one_in}; the weakest is {weakest.leg_no}. "
          "A single miss loses the whole parlay.")
    return one_in, weakest.leg_no, effects, es, en


def explain(p: ParlayIn) -> Explanation:
    """The explanation of a parlay as it was stored. Pure: the same inputs give the same explanation."""
    checks = (_explicables(p), _prices(p), _distinct(p), _dependence(p), _joint(p), _odds(p), _conflicts(p), _settlement(p), _not_a_recommendation(p))
    one_in, weakest, effects, es, en = _risk(p)
    verdict = NO_COMBINABLE if any(c.state == NO_CUMPLE for c in checks) else COMBINABLE
    return Explanation(p.parlay_id, verdict, checks, one_in, weakest, effects, es, en, legs=tuple((leg.leg_no, leg.why) for leg in p.legs))


__all__ = ["CHECKS", "COMBINABLE", "CUMPLE", "NO_COMBINABLE", "NO_CUMPLE", "SIN_MEDIR", "VERSION", "Check", "Effect", "Explanation", "LegIn", "ParlayIn",
           "explain"]
