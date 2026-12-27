"""Exa's cuts, told to the owner (IA-402, IA-440, IA-565): ``exa-cuts-v3``.

The owner's decision of 16-dec-2026: every match is researched, by priority, as far as the month's money goes, and «que me avises en el
telegram cuando se cortan y cuántos partidos faltaron y qué partidos eran» - so that the budget a full coverage needs can be measured. Two
messages to his Telegram chat (``fbi.notify.service.channel_from_env``), plain text in Spanish:

* THE CUT (``cut_notice``), within the half hour it happens: the first check of a Bogotá day that finds Exa's envelope closed for the day
  (``day_cap``) or for the month (``month_spent``) says so, once a day, with the matches of the day the research reads (a market, or level
  A without one), still to be played and not researched yet: they are not researched at all that day.
* THE DAY (``day_report``), the morning after (00:20 Bogotá): of the matches the research register holds for the day (RP-5.3, IA-237), how
  many were researched, which were left without a search for want of money or of a place in the caps (``MONEY``), how many had no pass, what
  the day spent in Exa and what a researched match cost it - so the extra a full day would have needed can be estimated.

IA-440 (``exa-cuts-v2``): the day also says the second cut, the one that left a match researched at dawn without its search before kick-off
(the ``pre`` pass, when the late news and the line-ups come): how many matches had it, and which were left without it for money or a place in
the caps. A match counts there only when it was researched that day, so no match is in both lists. On 16-dec-2026, 48 of 49 matches were
researched and 1 was cut, which is what the v1 message said; 23 of the 48 had no search before kick-off (one of level A), which it did not
say. 22 of them were cut by the production budget (``near_budget``: the day near its ceiling takes the paid depth from the matches without a
candidate first, 8; ``pass_budget``: the share of the day this pass may reach, 14) and 1 by the cap of the pass. The production budget is
Claude's money, not Exa's: the message says so in one line (``CLAUDE_NOTE``), so the owner knows which budget a fuller coverage needs.

IA-565 (``exa-cuts-v3``; the owner, 26-dec-2026: «dice 9 partidos cuando hay más de 130 en el día, ¿qué pasó?»): the morning message is
about the day that CLOSED and carried, in its last line, the matches of the day that had just begun - under a title that said «del día». He
read the 9 matches with a price of Christmas day as the 137 of Boxing day. The message now says which day each figure is of: its title
says «de ayer», it opens with «AYER» and its date, what Exa spent and the two lists say «ayer», and the day ahead is a line apart that
opens with «HOY» and its date and says that its own account comes tomorrow. No figure moved: the same counts, said with their day.

IA-585: the sweeps of general news (``fbi.news.sweep``) are paid by the same envelope and stop before the research of the matches does; a line of the
morning message says how many were made, what they cost and how many were given up for money. No line while their switch is off.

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

VERSION: Final = "exa-cuts-v3"
DAY_TITLE: Final = "Investigación web de ayer"
"""IA-565: the title of the morning message - it is sent the morning after, about the day that closed."""
TOMORROW: Final = "Lo que se investigue hoy se cuenta en el informe de mañana."
"""IA-565: said with today's matches, so that nobody looks for their research in the figures above them."""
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
CLAUDE: Final = ("presupuesto agotado", "presupuesto de la pasada", "cerca del límite")
"""IA-440: the words of ``MONEY`` that are the production budget's (``fbi.ai.usage.budget``: its state, its share for the pass, its margin), which
is Claude's money: Exa's envelope is ``sobre de Exa agotado`` and the cap of the pass ``tope de partidos``."""
CLAUDE_NOTE: Final = ("El corte fue del presupuesto diario de Claude, no del de Exa («cerca del límite», «presupuesto de la pasada» y "
                      "«presupuesto agotado» son suyos).")
"""IA-440: said once, in the head of the morning message, when a listed match was cut for one of those words."""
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
class MonthView:
    """IA-485 (the owner's order of 18-dec-2026: «una proyección de presupuesto»): where the month's money stands the morning the report is
    sent, and the day ahead by research level. ``claude_projected``: the month's spend by its last day as the budget itself projects it
    from the calendar (``fbi.ai.budget_v3.forecast``) - an estimate, said as one. ``levels``: today's matches by level
    (``fbi.ai.research_order.level_of``)."""

    claude_spent: Decimal
    claude_projected: Decimal
    claude_envelope: Decimal
    exa_spent: Decimal
    exa_envelope: Decimal
    levels: Mapping[str, int]
    today: date | None = None
    """IA-565: the Bogotá day those levels are of, said with them so that nobody reads them as the closed day's."""

    def text(self) -> list[str]:
        over = self.claude_projected > self.claude_envelope
        lines = [f"Presupuesto del mes · Claude: US$ {_money(self.claude_spent)} de {_money(self.claude_envelope)}; al ritmo del calendario "
                 f"cerraría en unos US$ {_money(self.claude_projected)}" + (" (POR ENCIMA del sobre)." if over else ".")
                 + f" Exa: US$ {_money(self.exa_spent)} de {_money(self.exa_envelope)}."]
        total = sum(self.levels.values())
        if total:
            levels = (f"{total} partidos · nivel A {self.levels.get('A', 0)} · B {self.levels.get('B', 0)} · "
                      f"C {self.levels.get('C', 0)} · D {self.levels.get('D', 0)}.")
            if self.today is None:
                lines.append(f"Hoy: {levels}")
            else:  # IA-565: a line apart, with its date, so that it is never read as the closed day's
                lines += ["", f"HOY, {self.today.strftime('%d-%m-%Y')}: {levels} {TOMORROW}"]
        return lines


@dataclass(frozen=True, slots=True)
class GeneralNews:
    """IA-585: the sweeps of general news of a day - made, and given up because the money was the matches' - and what their searches cost."""

    made: int
    cut: int
    spent_usd: Decimal

    def text(self, when: str) -> str | None:
        if not self.made and not self.cut:
            return None
        done = f"{self.made} {'barrido' if self.made == 1 else 'barridos'} {when} (US$ {_money(self.spent_usd)})"
        if not self.cut:
            return f"Noticias generales: {done}."
        lost = "1 no se hizo" if self.cut == 1 else f"{self.cut} no se hicieron"
        return f"Noticias generales: {done}; {lost} por presupuesto, para guardar las búsquedas de los partidos."


@dataclass(frozen=True, slots=True)
class DayReport:
    """A closed day: ``with_market`` (the register's indicator), ``searched``, ``cut`` (left without a search for money or a place in the caps),
    ``no_pass`` (no pass reached them, or no row yet), ``other`` (every other reason) and what Exa spent that Bogotá day.

    IA-440: ``refreshed``, of the matches researched, how many were searched again before kick-off (a ``pre`` pass read the web), and
    ``no_refresh``, the researched ones whose ``pre`` pass was cut for money or a place in the caps, by kick-off."""

    day: date
    with_market: int
    searched: int
    cut: tuple[Line, ...]
    no_pass: int
    other: int
    spent_usd: Decimal
    refreshed: int = 0
    no_refresh: tuple[Line, ...] = ()
    month: MonthView | None = None
    """IA-485: the month's money and the day ahead; None when it could not be read (the report goes without it)."""
    today: date | None = None
    """IA-565: the Bogotá day the report is made on. The morning after ``day`` the message says «ayer»; any other day, the date alone."""
    general: GeneralNews | None = None
    """IA-585: the sweeps of general news of the day; None when there was none (their switch is off)."""

    @property
    def of_yesterday(self) -> bool:
        return self.today is not None and self.day == self.today - timedelta(days=1)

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


GENERAL_NEWS: Final = "news-sweep-"
"""The versions of the sweep of general news in the ledger (``fbi.news.sweep.VERSION``; a test holds the two together: this package does not import it)."""
GENERAL_SQL: Final = """
WITH sweeps AS (
    SELECT at, bool_or(status = 'ok') AS made, bool_or(status = 'over_budget') AS cut, sum(cost_usd) AS spent
      FROM ai.usage WHERE at >= %(since)s AND at < %(until)s AND purpose = 'web_search' AND starts_with(prompt_version, %(version)s)
     GROUP BY at)
SELECT count(*) FILTER (WHERE made) AS made, count(*) FILTER (WHERE cut AND NOT made) AS cut, coalesce(sum(spent), 0) AS spent FROM sweeps
"""


def general_news(conn: psycopg.Connection[Any], since: datetime, until: datetime) -> GeneralNews | None:
    """The sweeps of general news of [since, until), by the ledger: a sweep is one moment, whatever searches it made."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(GENERAL_SQL, {"since": since, "until": until, "version": GENERAL_NEWS})
        r = cur.fetchone()
    if r is None or not (r["made"] or r["cut"]):
        return None
    return GeneralNews(int(r["made"]), int(r["cut"]), Decimal(r["spent"]))


def day_report(conn: psycopg.Connection[Any], *, day: date, at: datetime) -> DayReport:
    """What the research register says of a closed Bogotá day, and what Exa spent on it. Reading only."""
    d = coverage_registry.day_of(conn, day=day, at=at)
    cut: list[tuple[int, str, str]] = []
    no_refresh: list[tuple[int, str, str]] = []
    no_pass = other = 0
    for m in d.matches:
        if m.searched:
            late = None if m.refreshed else money_reason(m.refresh_reasons)
            if late is not None:
                no_refresh.append((m.fixture_id, m.level, late))
            continue
        why = money_reason(m.reasons)
        if why is not None:
            cut.append((m.fixture_id, m.level, why))
        elif NO_PASS in m.reasons:
            no_pass += 1
        else:
            other += 1
    names = _names(conn, [f for f, _, _ in (*cut, *no_refresh)])

    def lines(of: list[tuple[int, str, str]]) -> tuple[Line, ...]:
        return tuple(Line(f, str(names[f]["competition"]), str(names[f]["home"]), str(names[f]["away"]), names[f]["kickoff_at"], level, why)
                     for f, level, why in sorted(of, key=lambda c: (names[c[0]]["kickoff_at"], c[0])) if f in names)

    start, end = day_bounds(day)
    spent = sum(budget_v3.costs_by_day(conn, "exa", start, end).values(), Decimal(0))
    return DayReport(day, d.with_market, d.searched, lines(cut), no_pass + len(d.missing), other, spent,
                     refreshed=sum(m.refreshed for m in d.matches), no_refresh=lines(no_refresh), today=at.astimezone(DAY_TZ).date(),
                     general=general_news(conn, start, end))


def month_view(conn: psycopg.Connection[Any], *, at: datetime, settings: AiSettings) -> MonthView:
    """IA-485: the month's money as the budgets read it now, and today's matches by research level. Reading only."""
    from fbi.ai.usage import budget as claude_budget

    claude, exa = claude_budget(conn, at=at, settings=settings), budget_v3.exa_budget(conn, at=at, settings=settings)
    projected = budget_v3.forecast(conn, at=at).projected
    levels: dict[str, int] = {}
    for f in universe(conn, day=at.astimezone(DAY_TZ).date(), at=at):
        level = research_order.level_of(f)
        levels[level] = levels.get(level, 0) + 1
    return MonthView(Decimal(claude.spent_month), projected, Decimal(claude.monthly), exa.spent_month, exa.envelope, levels,
                     today=at.astimezone(DAY_TZ).date())


def _listed(title: str, of: tuple[Line, ...], room: int) -> list[str]:
    """A list of the message (pure): its title, up to ``room`` matches by name and the rest counted."""
    shown = [line.text() for line in of[:room]]
    return ["", title, *shown, *([f"… y {len(of) - len(shown)} más."] if len(of) > len(shown) else [])]


def text_day(r: DayReport) -> str:
    """The morning message (pure): the day's figures, the estimate, the matches left without a search for money, and (IA-440) the researched
    ones left without their search before kick-off, each list by kick-off. Both lists together name ``MAX_LINES`` matches at most: the first
    keeps its room and the second takes what is left. The counts of both and ``CLAUDE_NOTE`` go in the head: the channel keeps the first
    4.000 characters of a message (``fbi.notify.service``), so only the end of a long list can be lost."""
    stamp = r.day.strftime("%d-%m-%Y")
    ayer = r.of_yesterday  # IA-565: the day each figure is of, in words
    if ayer:
        matches = "1 partido" if r.with_market == 1 else f"{r.with_market} partidos"
        opening = [f"AYER, {stamp} (día de Bogotá) · investigación web", f"Ayer hubo {matches} con cuota."]
    else:
        opening = [f"Investigación web del {stamp} (día de Bogotá)", f"Partidos con cuota: {r.with_market}."]
    head = [*opening,
            f"1) Investigación de la mañana: {r.searched} de {r.with_market}. Sin ella por presupuesto o tope: {len(r.cut)} · "
            f"sin pasada: {r.no_pass} · otros motivos: {r.other}."]
    if r.refreshed or r.no_refresh:  # IA-480: the two searches told apart - the owner read «0 sin investigar» beside a list of nine
        had = "1 la tuvo" if r.refreshed == 1 else f"{r.refreshed} la tuvieron"
        without = "1 se quedó" if len(r.no_refresh) == 1 else f"{len(r.no_refresh)} se quedaron"
        head.append(f"2) Búsqueda antes del partido, la que actualiza las noticias: {had} · {without} sin ella por presupuesto o tope.")
    head.append(f"Exa gastó US$ {_money(r.spent_usd)} {'ayer' if ayer else 'ese día'}.")
    per, extra = r.per_match_usd, r.extra_usd
    if per is not None and extra is not None and r.cut:
        head.append(f"Un partido investigado costó unos US$ {per:.3f}".replace(".", ",")
                    + f": cubrir los {len(r.cut)} que faltaron habría costado unos US$ {_money(extra)} más.")
    if any(line.why in CLAUDE for line in (*r.cut, *r.no_refresh)):
        head.append(CLAUDE_NOTE)
    if not r.cut:
        head.append("Ningún partido se quedó sin su investigación de la mañana por presupuesto.")
    swept = None if r.general is None else r.general.text("ayer" if ayer else "ese día")
    if swept is not None:
        head.append(swept)
    if r.month is not None:  # IA-485: in the head, so the 4.000 characters of the channel never cut it
        head.extend(r.month.text())
    if not r.cut and not r.no_refresh:
        return "\n".join(head)
    of = "De ayer, sin" if ayer else "Sin"
    late = "De ayer, investigados" if ayer else "Investigados"
    body = _listed(f"{of} ninguna investigación, por presupuesto o tope:", r.cut, MAX_LINES) if r.cut else []
    if r.no_refresh:
        body += _listed(f"{late} por la mañana, pero sin actualizar antes del partido por presupuesto o tope:", r.no_refresh,
                        max(0, MAX_LINES - len(r.cut)))
    return "\n".join([*head, *body])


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


__all__ = [
    "CLAUDE",
    "CLAUDE_NOTE",
    "CLOSED",
    "CUT_JOB",
    "DAY_JOB",
    "DAY_TITLE",
    "MAX_LINES",
    "MONEY",
    "NO_PASS",
    "TOMORROW",
    "VERSION",
    "CutNotice",
    "DayReport",
    "Line",
    "MonthView",
    "cut_notice",
    "day_report",
    "money_reason",
    "month_view",
    "sent_today",
    "text_cut",
    "text_day",
    "yesterday",
]
