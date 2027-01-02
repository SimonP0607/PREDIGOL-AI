"""The owner's own parlays, told to him once a week and only to him (IA-396): ``owner-parlays-v2`` since IA-728.

The owner, 15-dec-2026: «Informe automático de tus parlays: Me parece perfecto y un buen análisis, esto sería solamente para mi usuario y para
nadie más y hacer un análisis respecto a ellos para que también veas qué puede aprender». And on 2-jan-2027, in his tenth axis: which ones he won and lost, which fell by one selection, which markets
fail the most, the prices, the mistakes that come back; «No quiero que se confunda mi historial particular con evidencia suficiente para recomendar una estrategia a todos los usuarios. Cuando una
combinada falle por una selección, analiza si realmente hubo una señal que se pasó por alto o si el resultado pertenece a la variabilidad normal».

WHO. The parlays of the owner's account only: the one whose number the server's settings say (``FBI_OWNER_USER_ID``, ``owner_id``), beside the
chat they go to. Nobody else's are read. The worker does not look the account up: its user of the database cannot read the accounts, and must not.
WHERE. Only the owner's Telegram chat, the one every notice of the owner goes to (``fbi.notify.service.channel_from_env``). His figures never
go to a page, a document, the database or a log line: the worker's line says how many parlays were counted, never what they won.
WHAT. The week before (Monday to Sunday, Bogotá) and everything so far: made, settled, won, lost, the units and the return per unit staked
(one unit per parlay, as ``picks.user_parlays.profit_units`` keeps it; a void parlay gives its unit back and is not counted as staked), and what
``fbi.ops.owner_lessons`` makes of them: how many the houses expected to be won, how often chance alone leaves as much, the selections by kind and by price
beside what the houses gave them, and the ones that fell by a single selection, with what was known of it before its match.

HOW A LESSON IS TOLD. Beside what the houses gave each selection when the parlay was made, without their margin, and never beside its price; each selection once, whatever the parlays it was in;
and only where the difference is more than chance leaves with all the groups looked at. Until 2 January 2027 five points over twenty legs were a lesson: with twenty legs chance alone leaves
twenty-two. Never a pattern out of a handful (rule 9 of the master plan's section 21), never a forecast and never advice to stake more.

Pure: the reading is ``load``; the job is the worker's (``owner_parlays_weekly``).
"""

from __future__ import annotations

import os
import re
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Final
from zoneinfo import ZoneInfo

import psycopg
from psycopg.rows import dict_row

from fbi.core import selection_words
from fbi.ops import owner_lessons as lessons
from fbi.ops.owner_lessons import SETTLED, Leg, Parlay

VERSION: Final = "owner-parlays-v2"
TZ: Final = ZoneInfo("America/Bogota")
MONTHS: Final = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")
SHOWN: Final = 6
"""The most kinds of selection, and of parlays of the week, written one by one."""
LIMIT: Final = 3800
DASH: Final = "\u2013"
"""Between the two teams of a match, as the page writes it."""


@dataclass(frozen=True, slots=True)
class Report:
    title: str
    body: str
    week: tuple[date, date]
    counted: int
    """How many parlays the report read: the one figure the worker's log may carry."""


# ── the reading ─────────────────────────────────────────────────────────────────────────────────────────────────────────────

_GIVEN = """SELECT c.p_fair FROM market.market_consensus c
                     WHERE c.fixture_id = l.fixture_id AND c.market_key = l.market_key AND c.selection = l.selection AND c.line = l.line AND c.devig_method = 'shin' AND c.as_of <= {moment}
                     ORDER BY c.as_of DESC LIMIT 1"""
_OUT = """SELECT (k.content #>> ARRAY['absences', s.side, 'key_out'])::int AS n FROM ai.match_packets k
                     WHERE s.side IS NOT NULL AND k.fixture_id = l.fixture_id AND k.as_of <= {moment} ORDER BY k.as_of DESC, k.id DESC LIMIT 1"""
PARLAYS_SQL = f"""
SELECT p.id, p.created_at, p.status, p.profit_units, l.market_key, l.odds, l.status AS leg_status, l.fixture_id, l.selection, l.line, l.snapshot -> 'together' AS together,
       coalesce(made.p_fair, (l.snapshot ->> 'p_fair')::numeric) AS houses, last.p_fair AS close, page.p AS page, out_then.n AS out_then, out_later.n AS out_later,
       h.name AS home, a.name AS away
  FROM picks.user_parlays p LEFT JOIN picks.user_parlay_legs l ON l.user_parlay_id = p.id
  LEFT JOIN core.fixtures f ON f.id = l.fixture_id LEFT JOIN core.teams h ON h.id = f.home_team_id LEFT JOIN core.teams a ON a.id = f.away_team_id
  LEFT JOIN LATERAL (SELECT CASE WHEN l.market_key IN ('1X2', 'AH') AND l.selection IN ('Home', 'Away') THEN lower(l.selection)
                                 WHEN l.market_key = 'DC' THEN CASE l.selection WHEN '1X' THEN 'home' WHEN 'X2' THEN 'away' END END AS side) s ON true
  LEFT JOIN LATERAL ({_GIVEN.format(moment='p.created_at')}) made ON true
  LEFT JOIN LATERAL ({_GIVEN.format(moment='f.kickoff_at')}) last ON true
  LEFT JOIN LATERAL (SELECT m.p FROM models.match_forecasts m
                      WHERE m.fixture_id = l.fixture_id AND m.version = 'forecast-v1' AND m.calibration = 'CALIBRATED' AND m.market_key = l.market_key AND m.selection = l.selection
                        AND m.line = l.line AND m.known_at <= p.created_at ORDER BY m.known_at DESC LIMIT 1) page ON true
  LEFT JOIN LATERAL ({_OUT.format(moment='p.created_at')}) out_then ON true
  LEFT JOIN LATERAL ({_OUT.format(moment='f.kickoff_at')}) out_later ON true
 WHERE p.user_id = %(user)s AND p.status <> 'BUILDING' AND p.created_at < %(until)s
 ORDER BY p.id, l.leg_no
"""


def owner_id() -> int | None:
    """The number of the owner's account, from ``FBI_OWNER_USER_ID``; None when it is not set or is not a number, and then nothing is read or sent. It was looked up in
    ``auth.users``, which the worker's user of the database is refused: on Monday 21-dec-2026 the report did not go out (SEG-040)."""
    said = (os.environ.get("FBI_OWNER_USER_ID") or "").strip()
    return int(said) if re.fullmatch(r"[1-9][0-9]{0,17}", said) else None


def _name(r: Mapping[str, Any], chosen: str, line: Decimal | None) -> str:
    """«Gana Troyes»; «Más de 2,5 goles en» and the match, where the selection does not name one of its teams."""
    home, away = str(r.get("home") or ""), str(r.get("away") or "")
    if not home or not away:
        return ""
    said = selection_words.whole(str(r["market_key"]), chosen, line, home=home, away=away, lang="es")
    return said if home in said or away in said else f"{said} en {home} {DASH} {away}"


def _leg(r: Mapping[str, Any]) -> Leg:
    def number(key: str) -> float | None:
        return None if r.get(key) is None else float(r[key])

    def anybody(key: str) -> bool | None:
        return None if r.get(key) is None else int(r[key]) > 0

    chosen, line, together = str(r.get("selection") or ""), r.get("line"), r.get("together") or {}
    return Leg(str(r["market_key"]), None if r["odds"] is None else Decimal(r["odds"]), str(r["leg_status"]), match=r.get("fixture_id"), selection=chosen, line=line, name=_name(r, chosen, line),
               houses=number("houses"), close=number("close"), page=number("page"), out_then=anybody("out_then"), out_later=anybody("out_later"),
               together=tuple(int(n) for n in together.get("legs") or ()), factor=float(together.get("factor") or 1))


def load(conn: psycopg.Connection[Any], user_id: int, *, until: datetime) -> list[Parlay]:
    """The account's parlays made before ``until``, with their selections and what was known of each one then and before its match. Writes nothing."""
    by_id: dict[int, dict[str, Any]] = {}
    legs: dict[int, list[Leg]] = defaultdict(list)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(PARLAYS_SQL, {"user": user_id, "until": until})
        for r in cur.fetchall():
            pid = int(r["id"])
            by_id.setdefault(pid, r)
            if r["market_key"] is not None:
                legs[pid].append(_leg(r))
    return [Parlay(pid, r["created_at"], str(r["status"]), None if r["profit_units"] is None else Decimal(r["profit_units"]),
                   tuple(legs[pid])) for pid, r in by_id.items()]


# ── the counting (pure) ─────────────────────────────────────────────────────────────────────────────────────────────────────

def last_week(at: datetime) -> tuple[date, date]:
    """Monday to Sunday of the Bogota week before ``at``'s."""
    today = at.astimezone(TZ).date()
    monday = today - timedelta(days=today.weekday())
    return monday - timedelta(days=7), monday - timedelta(days=1)


def _units(x: Decimal) -> str:
    q = x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{'+' if q > 0 else ''}{format(q, 'f').replace('.', ',')} u"


def _pct(part: float, whole: int) -> str:
    return f"{Decimal(str(100 * part / whole)).quantize(Decimal('1'), rounding=ROUND_HALF_UP)} %"


def _one(x: float) -> str:
    """«7,4»: to one decimal."""
    return f"{Decimal(str(x)).quantize(Decimal('0.1'), rounding=ROUND_HALF_UP)}".replace(".", ",")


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


def _luck(ended: Sequence[Parlay]) -> list[str]:
    """How many the houses expected, and whether chance alone explains where he is."""
    found = lessons.luck(ended) if len(ended) >= MIN_PARLAYS else None
    if found is None:
        return []
    ahead, of_100 = found
    times = "menos de 1 de cada 100 veces" if of_100 < 1 else f"{int(Decimal(str(of_100)).quantize(Decimal('1'), rounding=ROUND_HALF_UP))} de cada 100 veces"
    won = sum(1 for p in ended if (p.profit_units or 0) > 0)
    return [f"Las casas esperaban {_one(lessons.expected(ended))} ganados, y van {won}. Si tienen razón, terminar así de {'bien o mejor' if ahead else 'mal o peor'} pasa {times}."]


def _by_number(ended: Sequence[Parlay]) -> list[str]:
    of: Mapping[str, list[Parlay]] = defaultdict(list)
    for p in ended:
        of[_number_label(len(p.legs))].append(p)
    lines = []
    for label in NUMBERS:
        if ps := of.get(label):
            won = sum(1 for p in ps if (p.profit_units or 0) > 0)
            lines.append(f"· {label}: {won} de {len(ps)} ({_one(lessons.expected(ps))} esperaban las casas), {_units(sum((p.profit_units or Decimal(0) for p in ps), Decimal(0)))}")
    return ["Ganados, por número de selecciones:", *lines] if lines else []


NUMBERS: Final = ("1", "2", "3", "4", "5 o más")


def _number_label(n: int) -> str:
    return str(n) if n <= 4 else "5 o más"


def _kinds(title: str, of: Sequence[lessons.Group]) -> list[str]:
    if not of:
        return []
    shown = [f"· {g.name}: {_pct(g.hits, g.n)} de {g.n} (las casas decían {_pct(g.said, g.n)})" for g in of[:SHOWN]]
    left = sum(g.n for g in of[SHOWN:])
    return [title, *shown, *([f"· lo demás, {_n(left, 'selección') if left == 1 else f'{left} selecciones'}"] if left else [])]


def _alone(ended: Sequence[Parlay], found: Sequence[tuple[Parlay, Leg]], signs: Sequence[lessons.Sign]) -> list[str]:
    """How many fell by one, how many that is usual, and whether there was a sign of it."""
    lost = sum(1 for p in ended if p.status == "LOST")
    if not lost:
        return []
    usual = lessons.alone_expected(ended)
    lines = [f"Cayeron por una sola {len(found)} de tus {_n(lost, 'perdido')}. Las casas esperaban {_one(usual)}."]
    if len(found) < lessons.MIN_ALONE:
        return lines
    lines.append("¿Había una señal antes? En la que falló, y en las que acertaste:")
    lines.extend(f"· {lessons.SIGNS[s.key][0]}: {s.failed} de {s.of_failed}, y {s.came} de {s.of_came}" for s in signs)
    told = lessons.telling(signs)
    lines.append("Ninguna sale en las que fallan más de lo que da el azar: es la variabilidad normal." if not told else
                 f"Sí: {' y '.join(lessons.SIGNS[s.key][0] for s in told)}. Sale en las que fallan más de lo que da el azar.")
    return lines


def _this_week(found: Sequence[tuple[Parlay, Leg]]) -> list[str]:
    """Each one that fell by one selection in the week, with what was known of it."""
    lines = []
    for p, x in found[:SHOWN]:
        there = lessons.signs_of(x)
        sign = " y ".join(lessons.SIGNS[k][0] for k in there) if there else "ninguna señal antes"
        price = "" if x.odds is None else f" a cuota {format(x.odds.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP), 'f').replace('.', ',')}"
        lines.append(f"· {x.name or lessons.kind_of(x)}{price}, en uno de {len(p.legs)}: {sign}.")
    return ["Esta semana cayeron por una sola:", *lines] if lines else []


def _seen(ended: Sequence[Parlay], by_kind: Sequence[lessons.Group], by_price: Sequence[lessons.Group]) -> list[str]:
    """What can be said of all of it, and nothing that chance leaves by itself."""
    lines = []
    for g in lessons.away(by_kind, by_price):
        lines.append(f"· {g.name}: aciertas {'más' if g.hits > g.said else 'menos'} de lo que decían las casas, y el azar solo no lo explica.")
    if not lines and any(g.n >= lessons.MIN_LEGS for g in (*by_kind, *by_price)):
        lines.append("· Ningún tipo de selección ni de cuota se aparta de las casas más de lo que da el azar.")
    again = lessons.repeated(ended)
    if again.missed:
        lines.append(f"· Pusiste {again.selections} selecciones en tres parlays o más. {again.missed} {'falló y se llevó' if again.missed == 1 else 'fallaron y se llevaron'} {again.parlays} de tus perdidos.")
    return ["Lo que se ve:", *lines] if lines else []


MIN_PARLAYS: Final = 10
"""From this many that ended, where he is is told beside what chance leaves."""


def report(parlays: Sequence[Parlay], *, at: datetime) -> Report:
    """The week's message and everything so far, in Spanish, plain text for Telegram (under 4,000 characters). Pure."""
    monday, sunday = last_week(at)
    week = [p for p in parlays if monday <= p.created_at.astimezone(TZ).date() <= sunday]
    week_tally, all_tally = _Tally(), _Tally()
    for p in week:
        week_tally.add(p)
    for p in parlays:
        all_tally.add(p)
    blocks = [[f"Esta semana: {week_tally.line()}" if week else "Esta semana no hiciste ningún parlay."]]
    ended = lessons.decided(parlays)
    if parlays:
        first = min(p.created_at for p in parlays).astimezone(TZ).date()
        blocks[0].extend([f"Desde el {_day(first)}: {all_tally.line()}", *_luck(ended)])
    if ended:
        each = lessons.once(ended)
        by_kind, by_price = lessons.groups(each, lessons.kind_of), lessons.groups(each, lambda x: lessons.band_of(x.odds))
        in_order = [g for *_, name in lessons.BANDS for g in by_price if g.name == name]
        fell = lessons.alone(ended)
        blocks.extend([_by_number(ended), _kinds("Selecciones acertadas, cada una una vez:", by_kind), _kinds("Por cuota:", in_order), _alone(ended, fell, lessons.signs(ended)),
                       _this_week([(p, x) for p, x in fell if monday <= p.created_at.astimezone(TZ).date() <= sunday]), _seen(ended, by_kind, by_price)])
    blocks.append([FOOT])
    title = f"Tus parlays · semana del {_day(monday)} al {_day(sunday)}"
    return Report(title=title, body=_fit(["\n".join(b) for b in blocks if b]), week=(monday, sunday), counted=len(parlays))


FOOT: Final = "Son tus resultados contados, no una predicción ni una regla para nadie más. Este informe solo te llega a ti."


def _fit(blocks: list[str]) -> str:
    """Whole blocks only, and the foot always: the last ones before it are left out when they do not fit."""
    while len(blocks) > 2 and len("\n\n".join(blocks)) > LIMIT:
        blocks.pop(-2)
    return "\n\n".join(blocks)


__all__ = ["VERSION", "Leg", "Parlay", "Report", "last_week", "load", "owner_id", "report"]
