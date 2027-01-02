"""The units of the picks, told to the owner (IA-405, 16-dec-2026): ``owner-stakes-v2``, of IA-722 (1-jan-2027).

The owner, 16-dec-2026, on D8: «eso de los escalones fijos hay que hacerlo ya en sombra y ver como lo haces para yo poder verlo tambien». Until now this told the units of the method of before
(``stake-v1``: a quarter of Kelly on a figure, over ``intel.day_selections``), which stopped being his picks on 30-dec-2026. It tells the ones of the picks born from the reading of their match,
each with the unit it was given with (``fbi.picks.ideas.units``, ``stake-v2``: 1, 0,5 or 0,25), beside what one unit for each would have given - the comparison contract C-17 asks for
(«Transparencia» counts the settled lines twice, with the variable units and with one fixed unit each). Parlays have none yet: they are the owner's tenth axis.

WHAT IT IS NOT. Units are not shown to any reader and no money moves: D8 stays postponed for readers (master plan, §12: «La modificación de unidades para lectores sigue sujeta a las puertas
científicas y al estado de D8»). And it is no verdict: that is ``SA-IA722-UNITS``, once, at ``MIN_LINES`` picks; until then the report says how many are left.

WHO COUNTS. Every pick given with a unit whose match is over, whether it stood until then or had been withdrawn: it was given. One a limit left without room counts at zero. One given before the
rule, a corner, a card or a shot has no unit and is not here; one whose match was not played gives its stake back and is not either.

WHERE. The owner's Telegram chat (``fbi.notify.service.channel_from_env``), weekly with the worker's ``owner_stakes_weekly`` and on demand with ``python -m scripts.ia_owner_stakes``. It reads
``intel.idea_picks`` and how each one ended (``intel.idea_pick_results``); it writes nothing.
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

VERSION: Final = "owner-stakes-v2"
TZ: Final = ZoneInfo("America/Bogota")
STEPS: Final[tuple[Decimal, ...]] = (Decimal("0.25"), Decimal("0.5"), Decimal("0.75"), Decimal("1"))
"""C-17's units (``fbi.api.contracts.intelligence.stakes.STAKE_UNITS``; a test holds the two equal, and the ones a pick may carry inside them)."""
PARLAY_MAX: Final = Decimal("0.5")
MIN_LINES: Final = 400
"""The settled picks ``SA-IA722-UNITS`` is judged with (``fbi.research.units_forward``; a test holds the two equal): below them nothing is concluded about the units."""
FACTORS: Final[Mapping[str, Decimal | None]] = {"win": None, "half_win": None, "push": Decimal(1), "void": Decimal(1),
                                                "half_loss": Decimal("0.5"), "loss": Decimal(0)}
"""What a leg returns per unit staked, by its settled state; ``None``: it depends on the price (``fbi.parlays.settlement_states``; a test
holds the two equal)."""
MONTHS: Final = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")

PICKS_SQL: Final = """
SELECT p.id, (p.kickoff_at AT TIME ZONE 'America/Bogota')::date AS day, 'pick' AS kind, p.odds, (p.content->'stake'->>'units')::numeric AS stake_units,
       json_build_array(json_build_object('odds', p.odds, 'result', NULLIF(res.status, 'void'), 'calibrator_role', 'CHAMPION')) AS legs
  FROM intel.idea_picks p
  LEFT JOIN LATERAL (SELECT x.status FROM intel.idea_pick_results x WHERE x.pick_id = p.id ORDER BY x.settled_at DESC, x.id DESC LIMIT 1) res ON true
 WHERE p.scope = 'pick' AND p.content->'stake'->>'units' IS NOT NULL AND (p.kickoff_at AT TIME ZONE 'America/Bogota')::date <= %(until)s
 ORDER BY p.kickoff_at, p.id
"""
"""Each at the price it was given at, in the order of their matches. A pick has the page's own figure or is none: always of a calibrator that is champion (``fbi.picks.ideas.prices``)."""


@dataclass(frozen=True, slots=True)
class Line:
    """A pick (one leg) or a parlay, with the unit it was given with and how each leg ended."""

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
        """Whether its units are one of C-17's steps, or none for want of room (a parlay at most ``PARLAY_MAX``)."""
        return self.units in (Decimal(0), *STEPS) and (self.kind != "parlay" or self.units <= PARLAY_MAX)


def lines_of(rows: Iterable[Mapping[str, Any]]) -> list[Line]:
    out = []
    for r in rows:
        legs = tuple((Decimal(str(leg["odds"])), None if leg.get("result") is None else str(leg["result"])) for leg in (r["legs"] or []))
        calibrated = all(leg.get("calibrator_role") == "CHAMPION" for leg in (r["legs"] or [])) and bool(r["legs"])
        out.append(Line(int(r["id"]), r["day"], str(r["kind"]), Decimal(str(r["odds"])), Decimal(str(r["stake_units"])), legs, calibrated))
    return out


def load(conn: psycopg.Connection[Any], *, until: date) -> list[Line]:
    """Every pick given with a unit up to ``until``, in the order of their matches (reading only)."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(PICKS_SQL, {"until": until})
        return lines_of(cur.fetchall())


def deepest(results: Iterable[Decimal]) -> Decimal:
    """The most that was lost from a high, one result after another."""
    at = top = worst = Decimal(0)
    for x in results:
        at += x
        top = max(top, at)
        worst = max(worst, top - at)
    return worst


@dataclass(frozen=True, slots=True)
class Totals:
    lines: int
    staked_fixed: Decimal
    profit_fixed: Decimal
    staked_variable: Decimal
    profit_variable: Decimal
    fall_fixed: Decimal = Decimal(0)
    """The most that was lost from a high, in the order the lines come in."""
    fall_variable: Decimal = Decimal(0)

    @staticmethod
    def of(lines: Sequence[Line]) -> Totals:
        settled = [x for x in lines if x.settled]
        each, varied = [x.profit(Decimal(1)) for x in settled], [x.profit(x.units) for x in settled]
        return Totals(len(settled), Decimal(len(settled)), sum(each, Decimal(0)), sum((x.units for x in settled), Decimal(0)), sum(varied, Decimal(0)), deepest(each), deepest(varied))

    @staticmethod
    def roi(profit: Decimal, staked: Decimal) -> Decimal | None:
        return None if staked <= 0 else profit / staked * 100


def _n(x: Decimal, *, signed: bool = False) -> str:
    """«6,25», «+0,8»: two decimals at most, a comma and a true minus sign."""
    told = f"{x.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP).normalize():f}"
    if Decimal(told) == 0:
        return "0"
    return f"{'+' if signed and Decimal(told) > 0 else ''}{told}".replace("-", "\u2212").replace(".", ",")


def week_before(at: datetime) -> tuple[date, date]:
    """The Bogotá Monday to Sunday before ``at``'s week."""
    today = at.astimezone(TZ).date()
    monday = today - timedelta(days=today.weekday())
    return monday - timedelta(days=7), monday - timedelta(days=1)


def _day(d: date) -> str:
    return f"{d.day} de {MONTHS[d.month - 1]}"


def _result(name: str, profit: Decimal, staked: Decimal) -> str:
    share = Totals.roi(profit, staked)
    of = "" if share is None else f", {_n(share.quantize(Decimal('0.1'), rounding=ROUND_HALF_UP), signed=True)} de cada 100"
    return f"• {name}: {_n(profit, signed=True)}, con {_n(staked)} {'puesta' if staked == 1 else 'puestas'}{of}."


def _block(title: str, lines: Sequence[Line]) -> list[str]:
    t = Totals.of(lines)
    if t.lines == 0:
        return [f"{title}: ninguno terminado."]
    return [f"{title}: {t.lines} {'terminado' if t.lines == 1 else 'terminados'}.", _result("Con su unidad", t.profit_variable, t.staked_variable),
            _result("A una unidad cada uno", t.profit_fixed, t.staked_fixed)]


def _by_unit(lines: Sequence[Line]) -> str:
    """How many were given with each unit and how many of them won, the most first."""
    out = []
    for unit in sorted({x.units for x in lines if x.settled}, reverse=True):
        mine = [x for x in lines if x.settled and x.units == unit]
        won = sum(x.profit(Decimal(1)) > 0 for x in mine)
        out.append(f"• A {_n(unit)}: {len(mine)}, {won} {'ganado' if won == 1 else 'ganados'}." if unit else f"• Sin lugar ese día: {len(mine)}, {won} {'ganado' if won == 1 else 'ganados'}.")
    return "\n".join(out)


def report(lines: Sequence[Line], *, at: datetime) -> tuple[str, str, int]:
    """(title, text, settled picks counted) for the owner's chat (pure)."""
    title, (start, end) = "Tus picks, con su unidad", week_before(at)
    if not lines:
        return title, "Todavía no hay ningún pick con unidad.\n\nSolo lo ves tú.", 0
    total, left = Totals.of(lines), MIN_LINES - Totals.of(lines).lines
    out = [*_block(f"Semana del {start.day if start.month == end.month else _day(start)} al {_day(end)}", [x for x in lines if start <= x.day <= end]), "", *_block(f"Desde el {_day(lines[0].day)}", lines)]
    if total.lines:
        out += [f"• Lo más que se ha caído: {_n(total.fall_variable)} con su unidad y {_n(total.fall_fixed)} a una cada uno.", "", "Por unidad", _by_unit(lines)]
    out += ["", f"Es pronto para sacar conclusiones: {'falta 1 terminado' if left == 1 else f'faltan {left} terminados'}." if left > 0 else "Ya están todos los que hacían falta: el veredicto te lo cuento aparte.",
            "Solo lo ves tú, y no se mueve dinero."]
    return title, "\n".join(out), total.lines


__all__ = ["FACTORS", "MIN_LINES", "PARLAY_MAX", "STEPS", "VERSION", "Line", "Totals", "deepest", "lines_of", "load", "report", "week_before"]
