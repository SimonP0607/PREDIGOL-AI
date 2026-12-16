"""The units in shadow, told to the owner (IA-405): ``owner-stakes-v1``.

The owner, 16-dec-2026, on D8: «eso de los escalones fijos hay que hacerlo ya en sombra y ver como lo haces para yo poder verlo tambien».
The decision layer already gives each selection of the day its units in shadow (``intel.day_selections.stake_units``, rule ``stake-v1``
of ``fbi.intel.stake``: a quarter of Kelly on the calibrated probability, rounded down to a quarter of a unit and capped by the decision's
state; a parlay at most 0.25). Nothing showed them. This report does, to the owner only, beside what one unit per selection would have
given - the comparison contract C-17 asks for («Transparencia» counts the settled lines twice, with the variable units and with one fixed
unit each) - and says which line falls outside C-17's steps (0.25, 0.5, 0.75 or 1; a parlay at most 0.5).

WHAT IT IS NOT. Units are not shown to any reader and no money moves: D8 stays postponed for readers (master plan, §12: «La modificación
de unidades para lectores sigue sujeta a las puertas científicas y al estado de D8»). A handful of selections proves nothing (§21, rule 9):
the report counts them and says so below ``MIN_LINES``.

WHERE. The owner's Telegram chat (``fbi.notify.service.channel_from_env``), weekly with the worker's ``owner_stakes_weekly`` and on demand
with ``python -m scripts.ia_owner_stakes``. It reads ``intel.day_selections`` and the settled outcome of their decisions
(``intel.decision_outcomes``); it writes nothing.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Final
from zoneinfo import ZoneInfo

import psycopg
from psycopg.rows import dict_row

VERSION: Final = "owner-stakes-v1"
TZ: Final = ZoneInfo("America/Bogota")
STEPS: Final[tuple[Decimal, ...]] = (Decimal("0.25"), Decimal("0.5"), Decimal("0.75"), Decimal("1"))
"""C-17's units (``fbi.api.contracts.intelligence.stakes.STAKE_UNITS``; a test holds the two equal)."""
PARLAY_MAX: Final = Decimal("0.5")
MIN_LINES: Final = 100
"""Below this many settled lines the report says the sample is small: no conclusion about the units."""
FACTORS: Final[Mapping[str, Decimal | None]] = {"win": None, "half_win": None, "push": Decimal(1), "void": Decimal(1),
                                                "half_loss": Decimal("0.5"), "loss": Decimal(0)}
"""What a leg returns per unit staked, by its settled state; ``None``: it depends on the price (``fbi.parlays.settlement_states``; a test
holds the two equal)."""

SELECTIONS_SQL: Final = """
SELECT s.id, s.day, s.kind, s.rank, s.rule_version, s.odds, s.stake_units, s.decision_ids,
       (SELECT json_agg(json_build_object('decision', d.id, 'odds', d.odds, 'result', o.result_status, 'calibrator_role', d.calibrator_role,
                                          'state', d.state) ORDER BY d.id)
          FROM intel.decisions d LEFT JOIN intel.decision_outcomes o ON o.decision_id = d.id
         WHERE d.id = ANY(s.decision_ids)) AS legs
  FROM intel.day_selections s
 WHERE s.day <= %(until)s
 ORDER BY s.day, s.kind, s.rank
"""


@dataclass(frozen=True, slots=True)
class Line:
    """One selection of the day: a pick (one leg) or a parlay, with its units in shadow and its settled legs."""

    id: int
    day: date
    kind: str
    odds: Decimal
    units: Decimal
    legs: tuple[tuple[Decimal, str | None], ...]
    calibrated: bool

    @property
    def settled(self) -> bool:
        return bool(self.legs) and all(r is not None for _, r in self.legs)

    def returned(self, stake: Decimal) -> Decimal:
        """What the line returns for ``stake`` (stake included): the product of its legs' factors."""
        out = stake
        for odds, result in self.legs:
            factor = FACTORS[str(result)]
            if factor is None:
                factor = odds if result == "win" else 1 + (odds - 1) / 2
            out *= factor
        return out

    def profit(self, stake: Decimal) -> Decimal:
        return self.returned(stake) - stake

    @property
    def in_steps(self) -> bool:
        """Whether its units are one of C-17's steps (a parlay at most ``PARLAY_MAX``)."""
        return self.units in STEPS and (self.kind != "parlay" or self.units <= PARLAY_MAX)


def lines_of(rows: Iterable[Mapping[str, Any]]) -> list[Line]:
    out = []
    for r in rows:
        legs = tuple((Decimal(str(leg["odds"])), None if leg.get("result") is None else str(leg["result"])) for leg in (r["legs"] or []))
        calibrated = all(leg.get("calibrator_role") == "CHAMPION" for leg in (r["legs"] or [])) and bool(r["legs"])
        out.append(Line(int(r["id"]), r["day"], str(r["kind"]), Decimal(str(r["odds"])), Decimal(str(r["stake_units"])), legs, calibrated))
    return out


def load(conn: psycopg.Connection[Any], *, until: date) -> list[Line]:
    """Every selection of the day up to ``until`` with its legs (reading only)."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(SELECTIONS_SQL, {"until": until})
        return lines_of(cur.fetchall())


@dataclass(frozen=True, slots=True)
class Totals:
    lines: int
    staked_fixed: Decimal
    profit_fixed: Decimal
    staked_variable: Decimal
    profit_variable: Decimal

    @staticmethod
    def of(lines: Sequence[Line]) -> Totals:
        settled = [x for x in lines if x.settled]
        return Totals(len(settled), Decimal(len(settled)), sum((x.profit(Decimal(1)) for x in settled), Decimal(0)),
                      sum((x.units for x in settled), Decimal(0)), sum((x.profit(x.units) for x in settled), Decimal(0)))

    @staticmethod
    def roi(profit: Decimal, staked: Decimal) -> Decimal | None:
        return None if staked <= 0 else profit / staked * 100


def _u(x: Decimal) -> str:
    return f"{x.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):+}".replace(".", ",")


def _s(x: Decimal) -> str:
    return f"{x.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)}".replace(".", ",")


def _pct(x: Decimal | None) -> str:
    return "sin datos" if x is None else f"{x.quantize(Decimal('0.1'), rounding=ROUND_HALF_UP):+} %".replace(".", ",")


def week_before(at: datetime) -> tuple[date, date]:
    """The Bogotá Monday to Sunday before ``at``'s week."""
    today = at.astimezone(TZ).date()
    monday = today - timedelta(days=today.weekday())
    return monday - timedelta(days=7), monday - timedelta(days=1)


def _block(title: str, lines: Sequence[Line]) -> list[str]:
    t = Totals.of(lines)
    if t.lines == 0:
        return [f"{title}: ninguna selección liquidada."]
    return [f"{title}: {t.lines} liquidadas.",
            f"  Unidad fija: apostado {_s(t.staked_fixed)} u, resultado {_u(t.profit_fixed)} u ({_pct(Totals.roi(t.profit_fixed, t.staked_fixed))}).",
            f"  Unidades en sombra (stake-v1): apostado {_s(t.staked_variable)} u, resultado {_u(t.profit_variable)} u "
            f"({_pct(Totals.roi(t.profit_variable, t.staked_variable))})."]


def report(lines: Sequence[Line], *, at: datetime) -> tuple[str, str, int]:
    """(title, text, settled lines counted) for the owner's chat (pure)."""
    start, end = week_before(at)
    week = [x for x in lines if start <= x.day <= end]
    picks = [x for x in lines if x.kind == "pick"]
    parlays = [x for x in lines if x.kind == "parlay"]
    total = Totals.of(lines).lines
    out = ["Unidades en sombra (stake-v1), solo para ti. Ningún lector las ve y no hay dinero real (D8 sigue aplazada para lectores).",
           "Regla: un cuarto de Kelly sobre la probabilidad calibrada, redondeado hacia abajo a un cuarto de unidad, con el tope de su estado; "
           "un parlay, como mucho 0,25 u.", ""]
    out += _block(f"Semana del {start.strftime('%d-%m')} al {end.strftime('%d-%m')}", week)
    out += _block("Desde el principio, picks", picks)
    out += _block("Desde el principio, parlays", parlays)
    outside = [x for x in lines if not x.in_steps]
    if outside:
        out.append(f"Fuera de los escalones de C-17 (0,25 / 0,5 / 0,75 / 1; un parlay como mucho 0,5): {len(outside)} de {len(lines)}.")
    uncal = [x for x in lines if not x.calibrated]
    if uncal:
        out.append(f"Con algún calibrador que no es campeón (cifra de investigación): {len(uncal)} de {len(lines)}.")
    if total < MIN_LINES:
        out.append(f"Muestra pequeña: {total} selecciones liquidadas (hacen falta {MIN_LINES} para sacar una conclusión sobre las unidades).")
    return "Unidades en sombra", "\n".join(out), total


__all__ = ["FACTORS", "MIN_LINES", "PARLAY_MAX", "STEPS", "VERSION", "Line", "Totals", "lines_of", "load", "report", "week_before"]
