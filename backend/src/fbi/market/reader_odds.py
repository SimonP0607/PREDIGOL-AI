"""The odds a reader finds at their own house, compared with the market's fair reference (plan RP-10.2, finding H22, ``reader-odds-v2``).

A pure calculation. Given the odds the reader reports, the fair probability of the market for that selection (the consensus without margin, ``fbi.market.consensus``)
and how many houses it comes from, it says three things - and, of the first of them, one caution (below) - and nothing else:

* the implied probability of the reader's odds (one over them: the margin of the house is inside);
* the distance to the equivalent fair odds, in percent of the fair odds (positive when the reader's odds are above the fair ones), and
* the margin the reader pays on this selection: the points of probability between the reader's odds and the fair reference.

It says whether the reader's house is among the ones the provider prices, using the list of licensed houses of Colombia (``fbi.market.local_operators``): a house
the provider does not quote has no reference of its own and the comparison is against the consensus of other houses, which the answer says.

WHAT IT NEVER DOES. It never says that a bet is worth making or not: no text of recommendation, no sign read as «value», no probability of PrediGol. PrediGol
never declares value on odds the reader has not confirmed having: these are the reader's own figure, taken as given, never stored and never tied to an account (the
function has no state, no clock and no database). A fair reference from fewer than three houses is not given: ``reference`` says ``insuficiente``.

ODDS FAR ABOVE THE FAIR ONES ARE SAID TO BE SO (``reader-odds-v2``, IA-236). The whole product holds a price more than 25 % above its fair price to be an
outlier - one house's stale or mistaken quote: the value gate refuses it, Cuotas flags it and Mi parlay does not take it (``fbi.odds.book.OUTLIER_EDGE``). Odds a
reader types that far above the fair ones are, far more often than a bargain, another line, another market or a slip of the finger: the figures are still given,
``atypical`` says it and the note asks the reader to check. It is a caution about the comparison, never a verdict about the bet.

AFTER THE KICK-OFF NOTHING IS COMPARED (``reader-odds-v2``, IA-236). The reference in force is the consensus of the prices from before the match; odds a reader
finds once it is under way are in-play odds, and their distance to that reference would read as a bargain that is none. The caller says whether the match is still
to be played (``before_kickoff``): when it is not, ``reference`` says ``fuera_de_plazo`` and no fair odds, distance or margin is given. The figures of every other
case are those of ``reader-odds-v1``.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final, Literal

from fbi.market.local_operators import COLJUEGOS_OPERATORS, normalise, provider_match

VERSION: Final = "reader-odds-v2"
MIN_HOUSES: Final = 3
"""A fair reference needs this many houses (the rule of the whole board of prices)."""
MIN_ODDS: Final = 1.01
MAX_ODDS: Final = 1000.0
OUTLIER_EDGE: Final = 0.25
"""Odds more than this above the fair ones (``odds x fair probability - 1``) are an outlier: the product's one number for it (``fbi.odds.book.OUTLIER_EDGE``,
``fbi.userdata.records.OUTLIER_EDGE``; ``tests/unit/test_reader_odds.py`` holds the three equal)."""

Reference = Literal["suficiente", "insuficiente", "sin_dato", "fuera_de_plazo"]
House = Literal["cotizada", "no_cotizada", "no_licenciada", "sin_casa"]
Status = Literal["ok", "cuota_invalida"]


@dataclass(frozen=True, slots=True)
class Comparison:
    status: Status
    reference: Reference
    house: House
    implied_probability: float | None
    fair_odds: float | None
    distance_pct: float | None
    margin_points: float | None
    note_es: str
    note_en: str
    atypical: bool = False
    """The reader's odds are more than ``OUTLIER_EDGE`` above the fair ones: the comparison is given, and the note asks to check it."""

    def as_json(self) -> dict[str, Any]:
        return {"version": VERSION, "status": self.status, "reference": self.reference, "house": self.house,
                "implied_probability": self.implied_probability, "fair_odds": self.fair_odds, "distance_pct": self.distance_pct,
                "margin_points": self.margin_points, "atypical": self.atypical, "note_es": self.note_es, "note_en": self.note_en}


def house_state(brand: str | None, provider_names: Mapping[int, str]) -> House:
    """Whether the reader's house is a licensed house of Colombia the provider quotes (``cotizada``), a licensed one it does not (``no_cotizada``), not on the list
    (``no_licenciada``) or not given (``sin_casa``). ``provider_names`` are the houses that count as quoted: the route passes the ones that price the selection
    now (``fbi.api.services.reader_odds``). A house of the same BRAND may be the brand's international edition, not the Colombian one
    (``fbi.market.local_operators``): ``cotizada`` never says the reader's own book is in the reference."""
    if brand is None or not brand.strip():
        return "sin_casa"
    name = normalise(brand)
    for op in COLJUEGOS_OPERATORS:
        if name in {normalise(op.brand), *(normalise(a) for a in op.aliases)} or name.replace(" ", "") == normalise(op.brand).replace(" ", ""):
            return "cotizada" if provider_match(op, dict(provider_names)) else "no_cotizada"
    return "no_licenciada"


_NOTES: Final[Mapping[str, tuple[str, str]]] = {
    "ok": ("Comparación con la referencia del mercado: la cuota que informas, la cuota justa equivalente y el margen que pagas. No es una recomendación.",
           "Comparison with the market reference: the odds you report, the equivalent fair odds and the margin you pay. It is not a recommendation."),
    "atipica": (f"Tu cuota supera en más de un {OUTLIER_EDGE * 100:.0f} % la cuota justa del mercado. Suele ser otra línea, otro mercado o una cuota mal "
                "escrita o desactualizada: compruébalo antes de leer la comparación. No es una recomendación.",
                f"Your odds are more than {OUTLIER_EDGE * 100:.0f}% above the market's fair odds. It is usually another line, another market or odds that are "
                "mistyped or out of date: check before reading the comparison. It is not a recommendation."),
    "insuficiente": ("La referencia del mercado sale de menos de tres casas: no se da una cuota justa para comparar.",
                     "The market reference comes from fewer than three houses: no fair odds are given to compare."),
    "sin_dato": ("No hay referencia de mercado para esta selección.", "There is no market reference for this selection."),
    "fuera_de_plazo": ("El partido ya empezó o no está programado: la referencia es de antes del saque y no se compara con ella.",
                       "The match has started or is not scheduled: the reference is from before the kick-off and nothing is compared with it."),
    "cuota_invalida": ("La cuota debe estar entre 1,01 y 1000.", "The odds must be between 1.01 and 1000."),
}


def compare(odds: float, fair_probability: float | None, *, books: int = 0, brand: str | None = None,
            provider_names: Mapping[int, str] | None = None, before_kickoff: bool = True) -> Comparison:
    """The comparison of the reader's ``odds`` with the market. ``fair_probability`` is the consensus without margin (None when the market has none);
    ``before_kickoff`` is False once the match has started or is no longer scheduled: nothing is compared then."""
    house = house_state(brand, provider_names or {})
    if not MIN_ODDS <= odds <= MAX_ODDS:
        return Comparison("cuota_invalida", "sin_dato", house, None, None, None, None, *_NOTES["cuota_invalida"])
    implied = 1.0 / odds
    if not before_kickoff:
        return Comparison("ok", "fuera_de_plazo", house, round(implied, 4), None, None, None, *_NOTES["fuera_de_plazo"])
    if fair_probability is None or not 0.0 < fair_probability < 1.0:
        return Comparison("ok", "sin_dato", house, round(implied, 4), None, None, None, *_NOTES["sin_dato"])
    if books < MIN_HOUSES:
        return Comparison("ok", "insuficiente", house, round(implied, 4), None, None, None, *_NOTES["insuficiente"])
    fair_odds = 1.0 / fair_probability
    atypical = odds * fair_probability - 1.0 > OUTLIER_EDGE
    return Comparison("ok", "suficiente", house, round(implied, 4), round(fair_odds, 3), round((odds / fair_odds - 1.0) * 100, 2),
                      round((implied - fair_probability) * 100, 2), *_NOTES["atipica" if atypical else "ok"], atypical=atypical)


__all__ = ["MAX_ODDS", "MIN_HOUSES", "MIN_ODDS", "OUTLIER_EDGE", "VERSION", "Comparison", "compare", "house_state"]
