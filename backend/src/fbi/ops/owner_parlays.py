"""The owner's own parlays, told to him once a week and only to him (IA-396): ``owner-parlays-v1``.

The owner, 15-dec-2026: «Informe automático de tus parlays: Me parece perfecto y un buen análisis, esto sería solamente para mi usuario y para
nadie más y hacer un análisis respecto a ellos para que también veas qué puede aprender».

WHO. The parlays of the owner's account only: the one whose number the server's settings say (``FBI_OWNER_USER_ID``, ``owner_id``), beside the
chat they go to. Nobody else's are read. The worker does not look the account up: its user of the database cannot read the accounts, and must not.
WHERE. Only the owner's Telegram chat, the one every notice of the owner goes to (``fbi.notify.service.channel_from_env``). His figures never
go to a page, a document, the database or a log line: the worker's line says how many parlays were counted, never what they won.
WHAT. The week before (Monday to Sunday, Bogotá) and everything so far: made, settled, won, lost, the units and the return per unit staked
(one unit per parlay, as ``picks.user_parlays.profit_units`` keeps it; a void parlay gives its unit back and is not counted as staked);
by number of legs; the legs by market and by price, each against what its price said (1 / odds, margin included); and how many lost parlays
fell by a single leg. What can be learnt is said only of a group with ``MIN_LEGS`` legs or more; a smaller one is said to be small. Never a
pattern out of a handful (rule 9 of the master plan's section 21), never a forecast and never advice to stake more.

Pure: the reading is ``load``; the owner opens it with a button of his bot (``fbi.ownerbot``, UX-603).
"""

from __future__ import annotations

import os
import re
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Final
from zoneinfo import ZoneInfo

import psycopg
from psycopg.rows import dict_row

VERSION: Final = "owner-parlays-v1"
TZ: Final = ZoneInfo("America/Bogota")
MIN_LEGS: Final = 20
"""A group of legs (a market, a price band) is read for a lesson only with this many settled legs."""
MIN_PARLAYS: Final = 10
"""A group of parlays (by number of legs) is compared only with this many settled parlays."""
SETTLED: Final = frozenset({"WON", "LOST", "VOID", "PARTIAL_VOID"})
HIT: Final = frozenset({"WIN", "HALF_WIN"})
MISS: Final = frozenset({"LOSS", "HALF_LOSS"})
BANDS: Final[tuple[tuple[Decimal, Decimal | None, str], ...]] = (
    (Decimal("1"), Decimal("1.30"), "menos de 1,30"),
    (Decimal("1.30"), Decimal("1.60"), "de 1,30 a 1,59"),
    (Decimal("1.60"), Decimal("2.20"), "de 1,60 a 2,19"),
    (Decimal("2.20"), None, "2,20 o más"),
)
FAMILIES: Final[tuple[tuple[str, str], ...]] = (
    ("CORNERS", "córners"), ("CARDS", "tarjetas"), ("YELLOW", "tarjetas"), ("BTTS", "ambos marcan"), ("HTFT", "descanso/final"),
    ("DNB", "empate no apuesta"), ("DC", "doble oportunidad"), ("AH", "hándicap asiático"), ("EH", "hándicap europeo"),
    ("OU", "goles más/menos"), ("1X2", "resultado (1X2)"),
)
"""The market's family by the prefix of its key (``picks.user_parlay_legs.market_key``), the first that matches."""
MONTHS: Final = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")


@dataclass(frozen=True, slots=True)
class Leg:
    market_key: str
    odds: Decimal | None
    status: str


@dataclass(frozen=True, slots=True)
class Parlay:
    id: int
    created_at: datetime
    status: str
    profit_units: Decimal | None
    legs: tuple[Leg, ...] = field(default_factory=tuple)


@dataclass(frozen=True, slots=True)
class Report:
    title: str
    body: str
    week: tuple[date, date]
    counted: int
    """How many parlays the report read: the one figure the worker's log may carry."""


# ── the reading ─────────────────────────────────────────────────────────────────────────────────────────────────────────────

PARLAYS_SQL = """
SELECT p.id, p.created_at, p.status, p.profit_units, l.market_key, l.odds, l.status AS leg_status
  FROM picks.user_parlays p LEFT JOIN picks.user_parlay_legs l ON l.user_parlay_id = p.id
 WHERE p.user_id = %(user)s AND p.status <> 'BUILDING' AND p.created_at < %(until)s
 ORDER BY p.id, l.leg_no
"""


def owner_id() -> int | None:
    """The number of the owner's account, from ``FBI_OWNER_USER_ID``; None when it is not set or is not a number, and then nothing is read or sent. It was looked up in
    ``auth.users``, which the worker's user of the database is refused: on Monday 21-dec-2026 the report did not go out (SEG-040)."""
    said = (os.environ.get("FBI_OWNER_USER_ID") or "").strip()
    return int(said) if re.fullmatch(r"[1-9][0-9]{0,17}", said) else None


def load(conn: psycopg.Connection[Any], user_id: int, *, until: datetime) -> list[Parlay]:
    """The account's parlays made before ``until``, with their legs. Reads ``picks.user_parlays`` and its legs; writes nothing."""
    by_id: dict[int, dict[str, Any]] = {}
    legs: dict[int, list[Leg]] = defaultdict(list)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(PARLAYS_SQL, {"user": user_id, "until": until})
        for r in cur.fetchall():
            pid = int(r["id"])
            by_id.setdefault(pid, r)
            if r["market_key"] is not None:
                legs[pid].append(Leg(str(r["market_key"]), None if r["odds"] is None else Decimal(r["odds"]), str(r["leg_status"])))
    return [Parlay(pid, r["created_at"], str(r["status"]), None if r["profit_units"] is None else Decimal(r["profit_units"]),
                   tuple(legs[pid])) for pid, r in by_id.items()]


# ── the counting (pure) ─────────────────────────────────────────────────────────────────────────────────────────────────────

def last_week(at: datetime) -> tuple[date, date]:
    """Monday to Sunday of the Bogotá week before ``at``'s."""
    today = at.astimezone(TZ).date()
    monday = today - timedelta(days=today.weekday())
    return monday - timedelta(days=7), monday - timedelta(days=1)


def family_of(market_key: str) -> str:
    key = market_key.upper()
    return next((name for prefix, name in FAMILIES if key.startswith(prefix)), "otros mercados")


def band_of(odds: Decimal | None) -> str | None:
    if odds is None:
        return None
    return next((name for lo, hi, name in BANDS if odds >= lo and (hi is None or odds < hi)), None)


def _units(x: Decimal) -> str:
    q = x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{'+' if q > 0 else ''}{format(q, 'f').replace('.', ',')} u"


def _pct(part: int | Decimal, whole: int | Decimal) -> str:
    return f"{(Decimal(part) * 100 / Decimal(whole)).quantize(Decimal('1'), rounding=ROUND_HALF_UP)} %"


def _day(d: date) -> str:
    return f"{d.day} de {MONTHS[d.month - 1]}"


@dataclass
class _Tally:
    made: int = 0
    won: int = 0
    lost: int = 0
    void: int = 0
    pending: int = 0
    units: Decimal = Decimal(0)

    @property
    def staked(self) -> int:
        return self.won + self.lost

    def add(self, p: Parlay) -> None:
        self.made += 1
        if p.status == "WON":
            self.won += 1
        elif p.status == "LOST":
            self.lost += 1
        elif p.status in SETTLED:
            self.void += 1
        else:
            self.pending += 1
        if p.status in SETTLED and p.profit_units is not None:
            self.units += p.profit_units

    def line(self) -> str:
        parts = [_n(self.made, "hecho")]
        if self.staked:
            parts.append(f"{_n(self.won, 'ganado')} y {_n(self.lost, 'perdido')}")
        if self.void:
            parts.append(_n(self.void, "anulado"))
        if self.pending:
            parts.append(_n(self.pending, "pendiente"))
        text = ", ".join(parts) + "."
        if self.staked:
            text += f" {_units(self.units)} ({_signed_pct(self.units, self.staked)} por unidad apostada)."
        return text


def _n(count: int, word: str) -> str:
    """«1 ganado», «3 ganados»."""
    return f"{count} {word}" if count == 1 else f"{count} {word}s"


def _signed_pct(units: Decimal, staked: int) -> str:
    pct = (units * 100 / Decimal(staked)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return f"{'+' if pct > 0 else ''}{pct} %"


def _legs_by(parlays: Iterable[Parlay], key: Any) -> dict[str, tuple[int, int, Decimal]]:
    """Per group, the settled legs of the settled parlays: (hits, legs, the sum of what their prices said)."""
    out: dict[str, list[Any]] = defaultdict(lambda: [0, 0, Decimal(0)])
    for p in parlays:
        if p.status not in SETTLED:
            continue
        for leg in p.legs:
            group = key(leg)
            if group is None or leg.status not in HIT | MISS:
                continue
            g = out[group]
            g[0] += leg.status in HIT
            g[1] += 1
            g[2] += (Decimal(1) / leg.odds) if leg.odds else Decimal(0)
    return {k: (int(v[0]), int(v[1]), v[2]) for k, v in out.items()}


def report(parlays: Sequence[Parlay], *, at: datetime) -> Report:
    """The week's message and everything so far, in Spanish, plain text for Telegram (under 4,000 characters). Pure."""
    monday, sunday = last_week(at)
    week = [p for p in parlays if monday <= p.created_at.astimezone(TZ).date() <= sunday]
    week_tally, all_tally = _Tally(), _Tally()
    for p in week:
        week_tally.add(p)
    for p in parlays:
        all_tally.add(p)
    lines = []
    if week:
        lines.append(f"Esta semana: {week_tally.line()}")
    else:
        lines.append("Esta semana no hiciste ningún parlay.")
    if parlays:
        first = min(p.created_at for p in parlays).astimezone(TZ).date()
        lines.append(f"Desde el {_day(first)}: {all_tally.line()}")
    settled = [p for p in parlays if p.status in ("WON", "LOST")]
    if settled:
        lines.append("")
        lines.append("Por número de patas (liquidados):")
        groups: Mapping[str, list[Parlay]] = defaultdict(list)
        for p in settled:
            groups[_legs_label(len(p.legs))].append(p)
        for label in ("1 pata", "2 patas", "3 patas", "4 patas o más"):
            ps = groups.get(label, [])
            if ps:
                won = sum(1 for p in ps if p.status == "WON")
                units = sum((p.profit_units or Decimal(0) for p in ps), Decimal(0))
                lines.append(f"· {label}: {won} de {len(ps)} ganados ({_pct(won, len(ps))}), {_units(units)}")
        by_family = _legs_by(parlays, lambda leg: family_of(leg.market_key))
        if by_family:
            lines.append("")
            lines.append("Patas, por mercado (acertadas):")
            for name, (hits, n, _said) in sorted(by_family.items(), key=lambda kv: (-kv[1][1], kv[0])):
                lines.append(f"· {name}: {hits} de {n} ({_pct(hits, n)})")
        by_band = _legs_by(parlays, lambda leg: band_of(leg.odds))
        if by_band:
            lines.append("")
            lines.append("Patas, por cuota (acertadas, y lo que decía la cuota):")
            for _lo, _hi, name in BANDS:
                if name in by_band:
                    hits, n, said = by_band[name]
                    lines.append(f"· {name}: {hits} de {n} ({_pct(hits, n)}; la cuota decía {_pct(said, n)})")
        lines.append("")
        lines.append("Lo que se ve:")
        lines.extend(f"· {x}" for x in lessons(parlays, by_family, by_band))
    lines.append("")
    lines.append("Son tus resultados contados, no una predicción. Este informe solo te llega a ti.")
    title = f"Tus parlays · semana del {_day(monday)} al {_day(sunday)}"
    return Report(title=title, body="\n".join(lines)[:3800], week=(monday, sunday), counted=len(parlays))


def _legs_label(n: int) -> str:
    return "1 pata" if n == 1 else f"{n} patas" if n <= 3 else "4 patas o más"


def lessons(parlays: Sequence[Parlay], by_family: Mapping[str, tuple[int, int, Decimal]],
            by_band: Mapping[str, tuple[int, int, Decimal]]) -> list[str]:
    """What the counts show, each only with enough behind it (``MIN_LEGS``, ``MIN_PARLAYS``); otherwise the group is called small. Pure."""
    out: list[str] = []
    lost = [p for p in parlays if p.status == "LOST"]
    if lost:
        by_one = sum(1 for p in lost if sum(1 for leg in p.legs if leg.status in MISS) == 1)
        out.append(f"De tus {_n(len(lost), 'parlay')} {'perdido' if len(lost) == 1 else 'perdidos'}, {by_one} "
                   f"{'cayó' if by_one == 1 else 'cayeron'} por una sola pata.")
    # a market is read against what its own prices said: a hit rate alone compares prices, not choices
    for name, (hits, n, said) in sorted(by_family.items(), key=lambda kv: kv[0]):
        if n >= MIN_LEGS:
            out.extend(_against_price(f"En {name}", hits, n, said))
    small = sorted(k for k, v in by_family.items() if v[1] < MIN_LEGS)
    if small:
        out.append(f"Con menos de {MIN_LEGS} patas no se saca nada todavía: {', '.join(small)}.")
    for _lo, _hi, name in BANDS:
        if name in by_band and by_band[name][1] >= MIN_LEGS:
            hits, n, said = by_band[name]
            out.extend(_against_price(f"En cuotas {name}", hits, n, said))
    settled = [p for p in parlays if p.status in ("WON", "LOST")]
    two = [p for p in settled if len(p.legs) <= 2]
    more = [p for p in settled if len(p.legs) >= 3]
    if len(two) >= MIN_PARLAYS and len(more) >= MIN_PARLAYS:
        u2 = sum((p.profit_units or Decimal(0) for p in two), Decimal(0))
        u3 = sum((p.profit_units or Decimal(0) for p in more), Decimal(0))
        line = f"Por unidad apostada: hasta 2 patas, {_signed_pct(u2, len(two))}; 3 o más, {_signed_pct(u3, len(more))}."
        few = min(sum(1 for p in two if p.status == "WON"), sum(1 for p in more if p.status == "WON"))
        if few < MIN_PARLAYS:
            line += " Con tan pocos ganados, un solo parlay grande mueve mucho estas cifras."
        out.append(line)
    return out


def _against_price(what: str, hits: int, n: int, said: Decimal) -> list[str]:
    """«En X acertaste N puntos por encima/debajo de lo que decía la cuota», only from 5 points; nothing below that. Pure."""
    diff = (Decimal(hits) - said) * 100 / Decimal(n)
    if abs(diff) < 5:
        return []
    word = "por encima" if diff > 0 else "por debajo"
    return [f"{what} acertaste {abs(diff).quantize(Decimal('1'), rounding=ROUND_HALF_UP)} puntos {word} de lo que decía la cuota "
            f"({hits} de {n}; la cuota decía {_pct(said, n)})."]


__all__ = ["BANDS", "FAMILIES", "MIN_LEGS", "MIN_PARLAYS", "VERSION", "Leg", "Parlay", "Report", "band_of", "family_of", "last_week",
           "lessons", "load", "owner_id", "report"]
