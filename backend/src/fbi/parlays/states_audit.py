"""The audit of the settlement states and of the dependence of the parlays kept in the shadow (plan RP-11.2, finding H23,
``parlay-states-audit-v1``). READ ONLY.

``fbi.parlays.settlement_states`` (``parlay-states-v1``) gives a parlay its joint probability over the six settlement states of each leg and
marks the dependence of its pairs, and nothing had ever run it on a parlay that was kept. The plan's acceptance of the piece is «the states
add up to one in every parlay in the shadow; dependent pairs marked», closed by an audit of thirty days. This module is that audit, over what
``parlay-v6`` wrote (``intel.parlays_v6`` and ``intel.parlay_v6_legs``):

1. A LEG THAT COULD RETURN OR SPLIT THE STAKE. ``parlay-v6`` admits only lines that cannot push (its ``no_push``), so each of its legs has two
   states with weight: it wins with its probability and loses with the rest. The audit does not take that on trust: every kept leg is asked
   again (``can_push``, given by the command: this module does not import the shadow's rule). A parlay with a leg that could push gets NO
   distribution - its refund probability was never kept, and none is made up - and is counted and listed.
2. TWO LEGS OF ONE MATCH. The model of states never combines them (``StatesError``), and the door of the parlays asks for distinct matches
   (``fbi.parlays.door``); ``parlay-v6`` lets two in. Such a parlay gets no distribution either, and is counted and listed: it is the number of
   parlays in the shadow the door would refuse for their structure.
3. THE STATES ADD UP TO ONE (``settlement_states.check``) in every parlay that has a distribution, and the probability that every leg wins
   under it is the product ``parlay-v6`` kept (within the rounding of what was stored).
4. THE PAIRS, marked by ``settlement_states.pairs`` with the correlation measured across the matches of a competition's day (``icc-v1``: only
   the markets it measures, and totals only at 2.5). Beside it, the dependence ``parlay-v6`` itself used for every pair, by its source, as it
   kept it. And the pairs of one match whose legs are of DIFFERENT families: the only ones EXP-E7's table is about. ``parlay-v6`` takes its
   legs from the goals family alone, so none is expected; it is counted from what is stored, not assumed.

WHAT IT DOES NOT DO. It builds no parlay, changes no probability, and raises none: a mark says where the joint may be wrong. It is not the
coherence test of the lines of the forecast (test 7 of ``fbi.forecasting.battery``), which is about the one figure and not about a parlay.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row

from fbi.parlays import correlation, settlement_states
from fbi.parlays.correlation import Estimate
from fbi.parlays.settlement_states import LegStates

VERSION: Final = "parlay-states-audit-v1"
WINDOW_DAYS: Final = 30
"""The plan closes the piece with an audit of thirty days."""
PRODUCT_TOLERANCE: Final = 5e-6
"""A leg's probability is kept to six decimals and the product to eight: three legs rounded apart differ by less than this."""
MEASURED_TOTAL: Final = Decimal("2.5")
"""``icc-v1`` measures the totals at 2.5 goals; another line has no measure."""
GOALS: Final = frozenset({"1X2", "DC", "BTTS", "OU", "AH"})
"""The markets of the goals family: the ones ``parlay-v6`` takes its legs from."""
LISTED: Final = 40


@dataclass(frozen=True, slots=True)
class Leg:
    parlay_id: int
    leg_no: int
    fixture_id: int
    market_key: str
    selection: str
    line: Decimal
    odds: float
    p: float
    group: tuple[int, str] | None
    """(competition season, day of the kick-off in UTC): the matches ``icc-v1`` counts together."""

    @property
    def family(self) -> str:
        return "goles" if self.market_key in GOALS else self.market_key

    @property
    def measured_market(self) -> str | None:
        if self.market_key == "OU" and self.line != MEASURED_TOTAL:
            return None
        return correlation.market_of(self.market_key, self.selection)


@dataclass(frozen=True, slots=True)
class Kept:
    """A parlay ``parlay-v6`` built and kept."""

    id: int
    n_legs: int
    p_product: float | None
    dependence: tuple[Mapping[str, Any], ...] = ()


@dataclass(frozen=True, slots=True)
class Audit:
    parlays: int
    audited: tuple[int, ...]
    """The parlays that have a distribution over the states of their legs."""
    not_one: tuple[int, ...]
    """Of the audited: the ones whose states do not add up to one. The plan's acceptance is NONE."""
    could_push: tuple[int, ...]
    same_match: tuple[int, ...]
    legs_missing: tuple[int, ...]
    """The parlays whose kept number of legs is not the number of legs read."""
    product_differs: tuple[int, ...]
    marks: Mapping[str, int]
    """The pairs of the audited parlays by their mark (``settlement_states.pairs``)."""
    stored_sources: Mapping[str, int]
    """The pairs of every parlay by the source of the dependence ``parlay-v6`` used, as it kept it."""
    cross_family_same_match: int
    states_with_weight: Mapping[str, int]
    """The legs of the audited parlays by the states that have weight (``win+loss``: the two of a line that cannot push)."""

    @property
    def criterion_met(self) -> bool | None:
        """«The states add up to one in every parlay in the shadow»: None with no parlay to look at, False when one does not add up or could
        not be given a distribution at all."""
        if not self.parlays:
            return None
        return not self.not_one and len(self.audited) == self.parlays


def _states(leg: Leg) -> LegStates:
    return LegStates(leg.fixture_id, leg.odds, {"win": leg.p, "loss": 1.0 - leg.p}, market=leg.measured_market, group=leg.group)


def audit(parlays: Sequence[Kept], legs: Sequence[Leg], *, can_push: Callable[[str, str, Decimal], bool],
          estimates: Mapping[str, Estimate]) -> Audit:
    """The kept parlays against the model of states (pure). ``can_push``: whether a selection could return or split the stake;
    ``estimates``: the measured correlation of each market (``correlation.latest``)."""
    by_parlay: dict[int, list[Leg]] = {}
    for leg in sorted(legs, key=lambda x: (x.parlay_id, x.leg_no)):
        by_parlay.setdefault(leg.parlay_id, []).append(leg)
    audited: list[int] = []
    not_one: list[int] = []
    pushing: list[int] = []
    same: list[int] = []
    missing: list[int] = []
    differs: list[int] = []
    marks: Counter[str] = Counter()
    sources: Counter[str] = Counter()
    weights: Counter[str] = Counter()
    cross = 0
    for p in sorted(parlays, key=lambda x: x.id):
        mine = by_parlay.get(p.id, [])
        sources.update(str(d.get("source") or "sin_fuente") for d in p.dependence)
        if len(mine) != p.n_legs:
            missing.append(p.id)
        for i, a in enumerate(mine):
            cross += sum(1 for b in mine[i + 1:] if b.fixture_id == a.fixture_id and b.family != a.family)
        if any(can_push(leg.market_key, leg.selection, leg.line) for leg in mine):
            pushing.append(p.id)
            continue
        if len({leg.fixture_id for leg in mine}) != len(mine):
            same.append(p.id)
            continue
        if not mine:
            continue
        states = [_states(leg) for leg in mine]
        dist = settlement_states.distribution(states)
        audited.append(p.id)
        if not settlement_states.check(dist):
            not_one.append(p.id)
        if p.p_product is None or abs(dist.p_full_win - p.p_product) > PRODUCT_TOLERANCE:
            differs.append(p.id)
        marks.update(pair.mark for pair in settlement_states.pairs(states, estimates))
        weights.update("+".join(s for s in settlement_states.STATES if leg.states.get(s, 0.0) > 0) for leg in states)
    return Audit(parlays=len(parlays), audited=tuple(audited), not_one=tuple(not_one), could_push=tuple(pushing), same_match=tuple(same),
                 legs_missing=tuple(missing), product_differs=tuple(differs), marks=dict(sorted(marks.items())),
                 stored_sources=dict(sorted(sources.items())), cross_family_same_match=cross, states_with_weight=dict(sorted(weights.items())))


# ── reading ──────────────────────────────────────────────────────────────────────────────────────────────

PARLAYS_SQL: Final = """
SELECT p.id, p.n_legs, p.p_product::float8 AS p_product, p.dependence
  FROM intel.parlays_v6 p
 WHERE p.writer = %(writer)s AND p.outcome = 'built' AND p.day >= %(start)s AND p.day <= %(end)s
 ORDER BY p.id
"""
LEGS_SQL: Final = """
SELECT l.parlay_id, l.leg_no, l.fixture_id, l.market_key, l.selection, l.line, l.odds::float8 AS odds, l.p_model::float8 AS p,
       f.competition_season_id AS season, (l.kickoff_at AT TIME ZONE 'UTC')::date AS day
  FROM intel.parlay_v6_legs l JOIN core.fixtures f ON f.id = l.fixture_id
 WHERE l.parlay_id = ANY(%(ids)s)
 ORDER BY l.parlay_id, l.leg_no
"""


@dataclass(frozen=True, slots=True)
class Window:
    start: date
    end: date
    writer: str
    measured: tuple[str, ...]
    """The markets ``icc-v1`` has a measure of, at the moment of the audit."""
    audit: Audit


def window(conn: psycopg.Connection[Any], *, end: date, writer: str, can_push: Callable[[str, str, Decimal], bool],
           days: int = WINDOW_DAYS) -> Window:
    """The parlays ``writer`` built for the ``days`` product days that end on ``end`` (both included), audited. Reads; writes nothing."""
    if days < 1:
        raise ValueError("a window has at least one day")
    start = end - timedelta(days=days - 1)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(PARLAYS_SQL, {"writer": writer, "start": start, "end": end})
        kept = [Kept(int(r["id"]), int(r["n_legs"]), None if r["p_product"] is None else float(r["p_product"]),
                     tuple(d for d in (r["dependence"] or []) if isinstance(d, dict))) for r in cur.fetchall()]
        legs: list[Leg] = []
        if kept:
            cur.execute(LEGS_SQL, {"ids": [k.id for k in kept]})
            legs = [Leg(int(r["parlay_id"]), int(r["leg_no"]), int(r["fixture_id"]), str(r["market_key"]), str(r["selection"]),
                        Decimal(r["line"]), float(r["odds"]), float(r["p"]),
                        None if r["season"] is None else (int(r["season"]), r["day"].isoformat())) for r in cur.fetchall()]
    estimates = correlation.latest(conn)
    return Window(start, end, writer, tuple(sorted(estimates)), audit(kept, legs, can_push=can_push, estimates=estimates))


def lines(w: Window) -> list[str]:
    """The audit in Spanish."""
    a = w.audit
    verdict = {True: "SE CUMPLE", False: "NO SE CUMPLE", None: "SIN DATO: ningún parlay construido en la ventana"}[a.criterion_met]
    out = [f"Auditoría de estados y dependencias de los parlays en sombra · {VERSION} · días {w.start.isoformat()} a {w.end.isoformat()}",
           f"  Criterio (los estados suman uno en todos los parlays en sombra): {verdict}"]
    if not a.parlays:
        return out

    def listed(ids: Sequence[int]) -> str:
        return "" if not ids else " · " + ", ".join(str(i) for i in ids[:LISTED]) + (" …" if len(ids) > LISTED else "")

    out += [
        f"  Parlays construidos: {a.parlays} · con distribución de estados: {len(a.audited)} · que no suman uno: {len(a.not_one)}{listed(a.not_one)}",
        f"  Sin distribución porque una pata podría devolver o partir la apuesta (no se guardó esa probabilidad y no se inventa): "
        f"{len(a.could_push)}{listed(a.could_push)}",
        f"  Sin distribución porque tienen dos patas del mismo partido (la puerta de parlays exige partidos distintos): "
        f"{len(a.same_match)}{listed(a.same_match)}",
        f"  El producto guardado no es el de sus patas: {len(a.product_differs)}{listed(a.product_differs)}",
        "  Patas por los estados con peso: " + (", ".join(f"{k} {n}" for k, n in a.states_with_weight.items()) or "ninguna"),
        "  Pares de los parlays auditados, por su marca: " + (", ".join(f"{k} {n}" for k, n in a.marks.items()) or "ninguno")
        + f" (mercados con medida: {', '.join(w.measured) or 'ninguno'})",
        "  Dependencia que usó parlay-v6 en cada par, por su fuente: " + (", ".join(f"{k} {n}" for k, n in a.stored_sources.items()) or "ninguna"),
        f"  Pares del mismo partido con patas de familias distintas (los que cubre la tabla de EXP-E7): {a.cross_family_same_match}",
    ]
    if a.legs_missing:
        out.append(f"  Parlays cuyo número de patas guardado no es el de las patas leídas: {len(a.legs_missing)}{listed(a.legs_missing)}")
    return out


def as_json(w: Window) -> dict[str, Any]:
    a = w.audit
    return {"version": VERSION, "start": w.start.isoformat(), "end": w.end.isoformat(), "writer": w.writer, "measured_markets": list(w.measured),
            "criterion_met": a.criterion_met, "parlays": a.parlays, "audited": len(a.audited), "not_one": list(a.not_one),
            "could_push": list(a.could_push), "same_match": list(a.same_match), "legs_missing": list(a.legs_missing),
            "product_differs": list(a.product_differs), "pair_marks": dict(a.marks), "stored_dependence_sources": dict(a.stored_sources),
            "cross_family_same_match_pairs": a.cross_family_same_match, "legs_by_states_with_weight": dict(a.states_with_weight)}


__all__ = ["GOALS", "LISTED", "PRODUCT_TOLERANCE", "VERSION", "WINDOW_DAYS", "Audit", "Kept", "Leg", "Window", "as_json", "audit", "lines", "window"]
