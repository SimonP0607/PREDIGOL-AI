"""The morning message of PrediGol's own Telegram channel (BE-140; plan PM, PM-11-10, OP-51): ``channel-daily-v1``.

WHAT. Which matches are played today, with their hour in Colombia, and how yesterday's ended: of the competitions PrediGol follows, the ones
the owner put first at the top (``config/coverage/prioridad_editorial.yaml``, then the leagues suggested to a reader in Colombia). Once a week,
on Fridays, the line of the app about responsible play goes with it.
WHAT NEVER. A price, a pick, a probability or anything a model said (field 7 of the task card: «sin picks ni cuotas»): the reading names tables of
``core`` only, and this module imports nothing of the markets, the picks, the models or the decisions (a test holds both).
WHERE. The channel of ``FBI_TELEGRAM_CHANNEL_ID``, the one of the owner's communiqués (``fbi.customer.announcements``), and never the owner's own
chat: without a channel, or with his chat written in its place, nothing is sent and the run says why.
WHEN. From 08:00 to noon in Bogotá, once a day. A morning whose channel does not answer is tried again ten minutes later; after noon the day has
none, because a summary of what is already being played is no use. What was sent is read in the ledger (the run that sent counts one row).

``FBI_CHANNEL_DAILY`` is born off: the worker does not even schedule the job. ``FBI_CHANNEL_DAILY=0`` is the rollback.

    python -m fbi.notify.channel_daily      # today's message on the screen; nothing is sent, whatever the switch says

Pure but for ``load`` and ``sent``; the job is the worker's (``channel_daily``).
"""

from __future__ import annotations

import os
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from itertools import groupby
from typing import Any, Final
from zoneinfo import ZoneInfo

import psycopg
from psycopg.rows import dict_row

from fbi.core.match_state import FINISHED, IN_PLAY, POSTPONED, SCHEDULED
from fbi.core.suggestions import SUGGESTED_LEAGUES
from fbi.coverage.depth import PRIORITIES, Priority, priorities
from fbi.notify.service import TelegramChannel
from fbi.people.identity.localized import (
    COUNTRY_NAMES,
    PROVIDER_COUNTRY,
    competition_names,
    team_names,
)

VERSION: Final = "channel-daily-v1"
ENV: Final = "FBI_CHANNEL_DAILY"
TOKEN_ENV: Final = "FBI_TELEGRAM_BOT_TOKEN"
CHANNEL_ENV: Final = "FBI_TELEGRAM_CHANNEL_ID"
OWNER_ENV: Final = "FBI_TELEGRAM_CHAT_ID"
JOB: Final = "channel_daily"
TZ: Final = ZoneInfo("America/Bogota")
FROM: Final = time(8, 0)
UNTIL: Final = time(12, 0)
MAX_TODAY: Final = 30
MAX_YESTERDAY: Final = 20
MAX_LEAGUE: Final = 10
"""At most this many of one competition: a full round of a second division (twelve matches at the same hour) must not leave the others out."""
MAX_CHARS: Final = 3900
"""Telegram takes 4,096 characters and the channel cuts at 4,000: the message is made shorter by whole matches, never cut."""
SITE: Final = "predigolai.com"
RESPONSIBLE_WEEKDAY: Final = 4
"""Friday, before the days with most matches."""
RESPONSIBLE: Final = ("PrediGol es una plataforma de análisis: no garantiza resultados ni beneficios, no es una casa de apuestas ni recibe "
                      "dinero de apuestas. Solo +18. Juega con responsabilidad.")
"""The line at the foot of every page of the app (``common.disclaimer`` in web/src/locales/es/common.json), word by word."""
WEEKDAYS: Final = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
MONTHS: Final = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")
WORLD: Final = "World"
"""The provider's «country» of a competition of several."""
DASH: Final = "\u2013"
SHOWN: Final = SCHEDULED | IN_PLAY | FINISHED | POSTPONED
"""What is said of today: to be played, being played, played already (Asia and Oceania) or put off. A match called off is left out."""


def enabled() -> bool:
    return os.environ.get(ENV, "0").strip().lower() in ("1", "true", "yes", "on")


def target() -> tuple[str, str] | None:
    """The bot's token and the channel's id; None without either, or when the channel is the owner's own chat."""
    token, channel = os.environ.get(TOKEN_ENV, "").strip(), os.environ.get(CHANNEL_ENV, "").strip()
    if not token or not channel or channel == os.environ.get(OWNER_ENV, "").strip():
        return None
    return token, channel


def channel_from_env(make: Callable[[str, str], TelegramChannel] = TelegramChannel) -> TelegramChannel | None:
    where = target()
    return None if where is None else make(*where)


def day_of(at: datetime) -> date:
    return at.astimezone(TZ).date()


def due(at: datetime) -> bool:
    """Whether the morning's message may still leave at this moment."""
    return FROM <= at.astimezone(TZ).time() < UNTIL


def day_starts(day: date) -> datetime:
    return datetime.combine(day, time(), tzinfo=TZ)


# ── the reading ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────

LOAD_SQL: Final = """
SELECT f.id, f.kickoff_at, f.status_short, r.goals_home, r.goals_away, r.pen_home, r.pen_away,
       th.name AS home, th.is_national AS home_national, ta.name AS away, ta.is_national AS away_national,
       c.provider_league_id AS league, c.name AS competition, c.country, c.tier
  FROM core.fixtures f
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
  LEFT JOIN core.fixture_results r ON r.fixture_id = f.id
 WHERE c.is_tracked AND f.kickoff_at >= %(since)s AND f.kickoff_at < %(until)s
"""
SENT_SQL: Final = """
SELECT 1 FROM raw.ingestion_runs WHERE job_name = %(job)s AND started_at >= %(since)s AND started_at < %(until)s AND rows_written > 0 LIMIT 1
"""


@dataclass(frozen=True, slots=True)
class Match:
    id: int
    kickoff_at: datetime
    status: str
    home: str
    away: str
    league: int
    competition: str
    country: str | None
    tier: int | None
    goals: tuple[int, int] | None = None
    penalties: tuple[int, int] | None = None

    @property
    def local(self) -> datetime:
        return self.kickoff_at.astimezone(TZ)


@dataclass(frozen=True, slots=True)
class Day:
    day: date
    today: tuple[Match, ...] = field(default_factory=tuple)
    yesterday: tuple[Match, ...] = field(default_factory=tuple)


def _pair(a: int | None, b: int | None) -> tuple[int, int] | None:
    return None if a is None or b is None else (int(a), int(b))


def _team(name: str, national: bool | None) -> str:
    """A national team by its usual name in Spanish; a club as it is called."""
    if national:
        return next((n.text for n in team_names(name) if n.language == "es"), name)
    return name


def match_of(r: Mapping[str, Any]) -> Match:
    return Match(id=int(r["id"]), kickoff_at=r["kickoff_at"], status=str(r["status_short"]), home=_team(r["home"], r["home_national"]),
                 away=_team(r["away"], r["away_national"]), league=int(r["league"]), competition=str(r["competition"]),
                 country=r["country"], tier=r["tier"], goals=_pair(r["goals_home"], r["goals_away"]),
                 penalties=_pair(r["pen_home"], r["pen_away"]))


def load(conn: psycopg.Connection[Any], *, day: date) -> Day:
    """The day's matches and the day before's, of the competitions PrediGol follows."""
    start = day_starts(day)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(LOAD_SQL, {"since": day_starts(day - timedelta(days=1)), "until": day_starts(day + timedelta(days=1))})
        found = [match_of(r) for r in cur.fetchall()]
    return Day(day, today=tuple(m for m in found if m.kickoff_at >= start and m.status in SHOWN),
               yesterday=tuple(m for m in found if m.kickoff_at < start and m.status in FINISHED and m.goals is not None))


def sent(conn: psycopg.Connection[Any], *, day: date) -> bool:
    """Whether the day's message already left (its run counted one row)."""
    with conn.cursor() as cur:
        cur.execute(SENT_SQL, {"job": JOB, "since": day_starts(day), "until": day_starts(day + timedelta(days=1))})
        return cur.fetchone() is not None


# ── the message ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────

def rank(m: Match, order: Mapping[int, Priority]) -> tuple[int, int, int, str, int]:
    """The place of a match's competition: the owner's priority, then the leagues suggested in Colombia, then the division and the name."""
    p = order.get(m.league)
    return (PRIORITIES.index(p) if p is not None else len(PRIORITIES),
            SUGGESTED_LEAGUES.index(m.league) if m.league in SUGGESTED_LEAGUES else len(SUGGESTED_LEAGUES),
            m.tier if m.tier is not None else 99, m.competition, m.league)


def competition(m: Match) -> str:
    """«Primera A (Colombia)», «Premier League inglesa», «Liga de Campeones de la UEFA»: its usual name in Spanish when there is one (it says the
    country where two share the name), and the provider's with its country otherwise."""
    country = (m.country or "").strip()
    usual = next((n.text for n in competition_names(m.competition, country) if n.language == "es"), None)
    if usual is not None:
        return usual
    if not country or country == WORLD:
        return m.competition
    named = country.replace("-", " ")  # the provider writes «Saudi-Arabia» on a competition and «Saudi Arabia» on a national team
    names = COUNTRY_NAMES.get(PROVIDER_COUNTRY.get(named, ""))
    where = names[0][0] if names else named
    return m.competition if where.casefold() in m.competition.casefold() else f"{m.competition} ({where})"


def hour(moment: datetime) -> str:
    """«3:00 p. m.», as Colombia writes it."""
    local = moment.astimezone(TZ)
    return f"{local.hour % 12 or 12}:{local:%M} {'a' if local.hour < 12 else 'p'}. m."


def versus(m: Match) -> str:
    return f"{m.home} {DASH} {m.away}"


def score(m: Match) -> str:
    if m.goals is None:
        return versus(m)
    line = f"{m.home} {m.goals[0]}-{m.goals[1]} {m.away}"
    if m.status == "PEN" and m.penalties is not None:
        return f"{line} (penales: {m.penalties[0]}-{m.penalties[1]})"
    return f"{line} (en el tiempo extra)" if m.status == "AET" else line


def today_line(m: Match) -> str:
    if m.status in FINISHED and m.goals is not None:
        return f"{score(m)}, final"
    if m.status in IN_PLAY:
        return f"{versus(m)}, en juego"
    if m.status in POSTPONED:
        return f"{versus(m)}, aplazado"
    if m.status == "TBD":
        return f"Hora por confirmar · {versus(m)}"
    return f"{hour(m.kickoff_at)} · {versus(m)}"


def section(title: str, matches: Iterable[Match], line: Callable[[Match], str], *, order: Mapping[int, Priority], most: int, more: str,
            none: str) -> list[str]:
    """One part of the message: its matches by competition, in the order of ``rank``, and how many were left out."""
    ranked = sorted(matches, key=lambda m: (rank(m, order), m.kickoff_at, m.id))
    if not ranked:
        return [title, none]
    out, left = [title], len(ranked)
    for _, group in groupby(ranked, key=lambda m: rank(m, order)):
        shown = list(group)[:min(MAX_LEAGUE, most)]
        if not shown:
            break
        out += ["", competition(shown[0]), *(f"• {line(m)}" for m in shown)]
        most, left = most - len(shown), left - len(shown)
    if left > 0:
        out += ["", f"Y {_thousands(left)} {more if left > 1 else more.replace('partidos', 'partido')} en {SITE}."]
    return out


def _thousands(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def title(day: date) -> str:
    return f"PrediGol · {WEEKDAYS[day.weekday()]} {day.day} de {MONTHS[day.month - 1]}"


def _fewer(most: int, before: int) -> tuple[int, int]:
    """Two matches less: first of yesterday down to half, then of today, and in the end of yesterday again. It always ends at one and one."""
    if before > MAX_YESTERDAY // 2:
        return most, before - 2
    return (max(most - 2, 1), before) if most > 1 else (most, max(before - 2, 1))


def compose(d: Day, *, order: Mapping[int, Priority] | None = None) -> tuple[str, str]:
    """The title and the text. When the day does not fit in a message, fewer matches are shown and the rest is counted."""
    ranks = priorities() if order is None else order
    foot = ["", RESPONSIBLE] if d.day.weekday() == RESPONSIBLE_WEEKDAY else ["", f"Alineaciones, tablas y resultados en {SITE}."]
    head = title(d.day)
    most, before = MAX_TODAY, MAX_YESTERDAY
    while True:
        text = "\n".join([
            *section("HOY JUEGAN (hora de Colombia)", d.today, today_line, order=ranks, most=most, more="partidos más hoy",
                     none="Hoy no hay partidos de las competiciones que sigue PrediGol."),
            "", "",
            *section("ASÍ TERMINÓ AYER", d.yesterday, score, order=ranks, most=before, more="partidos más de ayer",
                     none="Ayer no hubo partidos de las competiciones que sigue PrediGol."),
            "", *foot])
        if len(head) + 2 + len(text) <= MAX_CHARS or (most, before) == (1, 1):
            return head, text
        most, before = _fewer(most, before)


def main(argv: Sequence[str] | None = None) -> int:
    from fbi.core.clock import now
    from fbi.core.config import settings

    with psycopg.connect(settings.database.psycopg_url) as conn:
        head, text = compose(load(conn, day=day_of(now())))
    print(f"{head}\n\n{text}\n\n[{len(head) + 2 + len(text)} caracteres; no se envió nada]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
