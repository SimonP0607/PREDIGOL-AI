"""Exa's cuts, told to the owner (IA-402): ``exa-cuts-v1``.

The owner's decision of 16-dec-2026: every match is researched, by priority, as far as the month's money goes, and «que me avises en el
telegram cuando se cortan y cuántos partidos faltaron y qué partidos eran» - so that the budget a full coverage needs can be measured. Two
messages to his Telegram chat (``fbi.notify.service.channel_from_env``), plain text in Spanish:

* THE CUT (``cut_notice``), within the half hour it happens: the first check of a Bogotá day that finds Exa's envelope closed for the day
  (``day_cap``) or for the month (``month_spent``) says so, once a day, with the matches of the day the research reads (a market, or level
  A without one), still to be played and not researched yet: they are not researched at all that day.
* THE DAY (``day_report``), the morning after (00:20 Bogotá): of the matches the research register holds for the day (RP-5.3, IA-237), how
  many were researched, which were left without a search for want of money or of a place in the caps (``MONEY``), how many had no pass, what
  the day spent in Exa and what a researched match cost it - so the extra a full day would have needed can be estimated.

It reads only: the research register (``ai.research_coverage``), the day's universe and Exa's envelope (``fbi.ai.budget_v3``), the names of
the matches. It writes nothing but the job's own row, calls no model and changes no budget: a cut is told, never undone here.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row

from fbi.ai import budget_v3, coverage_registry, research_order
from fbi.ai.calendar import DAY_TZ, day_bounds
from fbi.ai.config import AiSettings
from fbi.ai.day import universe

VERSION: Final = "exa-cuts-v1"
CUT_JOB: Final = "exa_cut_check"
DAY_JOB: Final = "exa_day_report"
MONEY: Final[Mapping[str, str]] = {
    "sobre_de_busquedas_agotado": "sobre de Exa agotado",
    "sin_cupo": "tope de partidos",
    "presupuesto_agotado": "presupuesto agotado",
    "presupuesto_de_la_pasada": "presupuesto de la pasada",
    "cerca_del_presupuesto": "cerca del límite",
}
"""The register's reasons that mean money (or the caps that stand for it), and how the message says them."""
NO_PASS: Final = "sin_pasada"
"""The register's reason of a match that was to be played and no pass reached (a postponed one counts among the other reasons)."""
CLOSED: Final = ("day_cap", "month_spent")
"""Exa's reasons that close the day's searches (``budget_v3.exa_budget``)."""
MAX_LINES: Final = 40
"""Matches listed by name in one message (Telegram takes 4.096 characters); the rest are counted."""

NAMES_SQL: Final = """
SELECT f.id, f.kickoff_at, c.name AS competition, th.name AS home, ta.name AS away
  FROM core.fixtures f
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id JOIN core.competitions c ON c.id = cs.competition_id
  JOIN core.teams th ON th.id = f.home_team_id JOIN core.teams ta ON ta.id = f.away_team_id
 WHERE f.id = ANY(%(ids)s)
"""
SENT_SQL: Final = """
SELECT 1 FROM raw.ingestion_runs WHERE job_name = %(job)s AND started_at >= %(start)s AND started_at < %(end)s AND rows_written > 0 LIMIT 1
"""
"""Whether a run of this job already told the owner something this Bogotá day (a run that sent counts one row)."""


@dataclass(frozen=True, slots=True)
class Line:
    """One match of a message: where, who, when (Bogotá), its level and why it was not researched."""

    fixture_id: int
    competition: str
    home: str
    away: str
    kickoff_at: datetime
    level: str
    why: str

    def text(self) -> str:
        hour = self.kickoff_at.astimezone(DAY_TZ).strftime("%H:%M")
        return f"· {self.competition}: {self.home} - {self.away} ({hour}, nivel {self.level}, {self.why})"


@dataclass(frozen=True, slots=True)
class DayReport:
    """A closed day: ``with_market`` (the register's indicator), ``searched``, ``cut`` (left without a search for money or a place in the caps),
    ``no_pass`` (no pass reached them, or no row yet), ``other`` (every other reason) and what Exa spent that Bogotá day."""

    day: date
    with_market: int
    searched: int
    cut: tuple[Line, ...]
    no_pass: int
    other: int
    spent_usd: Decimal

    @property
    def per_match_usd(self) -> Decimal | None:
        return None if self.searched <= 0 else self.spent_usd / self.searched

    @property
    def extra_usd(self) -> Decimal | None:
        per = self.per_match_usd
        return None if per is None else per * len(self.cut)


@dataclass(frozen=True, slots=True)
class CutNotice:
    at: datetime
    reason: str
    spent_today_usd: Decimal
    cap_usd: Decimal
    envelope_usd: Decimal
    spent_month_usd: Decimal
    waiting: tuple[Line, ...]


def _money(x: Decimal) -> str:
    return f"{x:.2f}".replace(".", ",")


def _names(conn: psycopg.Connection[Any], ids: Sequence[int]) -> dict[int, dict[str, Any]]:
    if not ids:
        return {}
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(NAMES_SQL, {"ids": list(ids)})
        return {int(r["id"]): dict(r) for r in cur.fetchall()}


def money_reason(reasons: Sequence[str]) -> str | None:
    """The first money reason of a match's rows, as the message says it (pure); None when none of its reasons is money."""
    return next((MONEY[r] for r in reasons if r in MONEY), None)


def day_report(conn: psycopg.Connection[Any], *, day: date, at: datetime) -> DayReport:
    """What the research register says of a closed Bogotá day, and what Exa spent on it. Reading only."""
    d = coverage_registry.day_of(conn, day=day, at=at)
    cut: list[tuple[int, str, str]] = []
    no_pass = other = 0
    for m in d.matches:
        if m.searched:
            continue
        why = money_reason(m.reasons)
        if why is not None:
            cut.append((m.fixture_id, m.level, why))
        elif NO_PASS in m.reasons:
            no_pass += 1
        else:
            other += 1
    names = _names(conn, [f for f, _, _ in cut])
    lines = tuple(Line(f, str(names[f]["competition"]), str(names[f]["home"]), str(names[f]["away"]), names[f]["kickoff_at"], level, why)
                  for f, level, why in sorted(cut, key=lambda c: (names[c[0]]["kickoff_at"], c[0])) if f in names)
    start, end = day_bounds(day)
    spent = sum(budget_v3.costs_by_day(conn, "exa", start, end).values(), Decimal(0))
    return DayReport(day, d.with_market, d.searched, lines, no_pass + len(d.missing), other, spent)


def text_day(r: DayReport) -> str:
    """The morning message (pure): the day's figures, the estimate, and the matches left without a search for money, by kick-off."""
    head = [f"Investigación web del {r.day.strftime('%d-%m-%Y')} (día de Bogotá)",
            f"Partidos con cuota: {r.with_market} · investigados: {r.searched} · sin investigar por presupuesto o tope: {len(r.cut)} · "
            f"sin pasada: {r.no_pass} · otros motivos: {r.other}",
            f"Exa gastó US$ {_money(r.spent_usd)} ese día."]
    per, extra = r.per_match_usd, r.extra_usd
    if per is not None and extra is not None and r.cut:
        head.append(f"Un partido investigado costó unos US$ {per:.3f}".replace(".", ",")
                    + f": cubrir los {len(r.cut)} que faltaron habría costado unos US$ {_money(extra)} más.")
    if not r.cut:
        head.append("Ningún partido se quedó sin investigar por presupuesto.")
        return "\n".join(head)
    body = [line.text() for line in r.cut[:MAX_LINES]]
    if len(r.cut) > MAX_LINES:
        body.append(f"… y {len(r.cut) - MAX_LINES} más.")
    return "\n".join([*head, "", "Sin investigar por presupuesto o tope:", *body])


def cut_notice(conn: psycopg.Connection[Any], *, at: datetime, settings: AiSettings) -> CutNotice | None:
    """The day's cut, if Exa's envelope is closed now: None while it is open. ``waiting``: today's matches the research reads (a market, or
    level A without one - IA-400), still to be played, with no search recorded today. Reading only."""
    b = budget_v3.exa_budget(conn, at=at, settings=settings)
    if b.reason not in CLOSED:
        return None
    day = at.astimezone(DAY_TZ).date()
    searched = {m.fixture_id for m in coverage_registry.day_of(conn, day=day, at=at).matches if m.searched}
    todo = [f for f in universe(conn, day=day, at=at)
            if (f.has_market or research_order.level_of(f) == "A") and f.kickoff_at > at and f.fixture_id not in searched]
    lines = tuple(Line(f.fixture_id, f.competition, f.home, f.away, f.kickoff_at, research_order.level_of(f),
                       "sobre de Exa agotado") for f in sorted(todo, key=lambda f: (f.kickoff_at, f.fixture_id)))
    return CutNotice(at, b.reason, b.spent_today, b.cap, b.envelope, b.spent_month, lines)


def text_cut(n: CutNotice) -> str:
    """The message of the cut (pure)."""
    hour = n.at.astimezone(DAY_TZ).strftime("%H:%M")
    what = ("el sobre de Exa de hoy" if n.reason == "day_cap" else "el sobre de Exa del mes")
    head = [f"Exa: se agotó {what} a las {hour} de Bogotá.",
            f"Hoy: US$ {_money(n.spent_today_usd)} de un tope de US$ {_money(n.cap_usd)} · mes: US$ {_money(n.spent_month_usd)} de "
            f"US$ {_money(n.envelope_usd)}.",
            ("Hasta mañana no se investiga ningún partido más en la web." if n.reason == "day_cap"
             else "Hasta el mes que viene no se investiga ningún partido en la web."),
            f"Partidos de hoy que quedan sin investigar: {len(n.waiting)}."]
    body = [line.text() for line in n.waiting[:MAX_LINES]]
    if len(n.waiting) > MAX_LINES:
        body.append(f"… y {len(n.waiting) - MAX_LINES} más.")
    return "\n".join([*head, *(["", *body] if body else [])])


def sent_today(conn: psycopg.Connection[Any], *, job: str, day: date) -> bool:
    """Whether a run of ``job`` already told the owner something on this Bogotá day (its row counted what it sent)."""
    start, end = day_bounds(day)
    with conn.cursor() as cur:
        cur.execute(SENT_SQL, {"job": job, "start": start, "end": end})
        return cur.fetchone() is not None


def yesterday(at: datetime) -> date:
    return at.astimezone(DAY_TZ).date() - timedelta(days=1)


__all__ = ["CLOSED", "CUT_JOB", "DAY_JOB", "MAX_LINES", "MONEY", "NO_PASS", "VERSION", "CutNotice", "DayReport", "Line", "cut_notice", "day_report",
           "money_reason", "sent_today", "text_cut", "text_day", "yesterday"]
