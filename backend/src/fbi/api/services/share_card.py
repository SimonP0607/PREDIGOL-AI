"""What the picture of a shared match says (PM-14-09), from its row: the two teams, the competition, and the hour in Colombia or how it ended.

A match being played keeps its hour: the picture stays in the chat it was sent to, and a score of the 30th minute would be wrong an hour later.
No price, no pick, no forecast, no venue, no referee, and nothing of whoever shares it."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from dataclasses import astuple
from datetime import datetime, timedelta
from typing import Any, Final
from zoneinfo import ZoneInfo

import psycopg

from fbi.api.services import match_words as words
from fbi.api.services import unsaid_hours
from fbi.core import match_state
from fbi.core.match_state import Phase
from fbi.share import Card

ZONE: Final = ZoneInfo("America/Bogota")
FAR: Final = timedelta(days=180)
"""A day further than this from today says its year."""
DAYS: Final = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
MONTHS: Final = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")
STATES: Final[Mapping[Phase, str]] = {Phase.POSTPONED: "Aplazado", Phase.CANCELLED: "Cancelado", Phase.SUSPENDED: "Suspendido",
                                      Phase.ABANDONED: "Abandonado", Phase.NOT_PLAYED: "No jugado", Phase.FINISHED: "Finalizado"}
"""The page's words (``common.status``; a test)."""
TO_BE_SET: Final = "Hora por confirmar"
VERSUS: Final = "vs"
DASH: Final = "\u2013"
"""Between the goals, as the page writes a score."""

CARD_SQL: Final = """
SELECT f.kickoff_at, f.status_short, f.round, th.name AS home, th.is_national AS home_national, ta.name AS away, ta.is_national AS away_national,
       c.name AS competition, c.country, c.provider_league_id, c.competition_type, cs.season, r.goals_home, r.goals_away, r.pen_home, r.pen_away
  FROM core.fixtures f
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
  LEFT JOIN core.fixture_results r ON r.fixture_id = f.id
 WHERE f.id = %(id)s
"""


def hour(at: datetime) -> tuple[str, str]:
    """«3:00» and «p. m. en Colombia»."""
    local = at.astimezone(ZONE)
    return f"{local.hour % 12 or 12}:{local.minute:02d}", f"{'a.' if local.hour < 12 else 'p.'} m. en Colombia"


def day(at: datetime, *, now: datetime) -> str:
    """«Sábado 26 de diciembre», with the year when it is far."""
    local = at.astimezone(ZONE)
    return (f"{DAYS[local.weekday()].capitalize()} {local.day} de {MONTHS[local.month - 1]}" + (f" de {local.year}" if abs(at - now) > FAR else ""))


def middle(r: Mapping[str, Any]) -> tuple[str, str]:
    """What the circle says and the line under it."""
    phase = match_state.phase_of(r["status_short"])
    if phase is Phase.FINISHED and r["goals_home"] is not None and r["goals_away"] is not None:
        code = match_state.code(r["status_short"])
        shoot_out = code == "PEN" and r["pen_home"] is not None and r["pen_away"] is not None
        ended = f"Penaltis {r['pen_home']}{DASH}{r['pen_away']}" if shoot_out else "Final · tiempo extra" if code == "AET" else STATES[Phase.FINISHED]
        return f"{r['goals_home']}{DASH}{r['goals_away']}", ended
    if phase in STATES:
        return VERSUS, STATES[phase]
    if match_state.code(r["status_short"]) == "TBD":
        return VERSUS, TO_BE_SET
    return hour(r["kickoff_at"])


def card_of(r: Mapping[str, Any], *, now: datetime) -> Card:
    """The row of a match, in the reader's words."""
    big, small = middle(r)
    called = words.round_of(r["round"], league=r["provider_league_id"], season=r["season"], competition_type=r["competition_type"])
    return Card(home=words.team(str(r["home"]), national=bool(r["home_national"])), away=words.team(str(r["away"]), national=bool(r["away_national"])),
                competition=words.competition(str(r["competition"]), r["country"]), big=big, small=small,
                foot=" · ".join(x for x in (day(r["kickoff_at"], now=now), called) if x))


def words_of(card: Card) -> tuple[str, str]:
    """The same in two lines, for who shows words: «Once Caldas 1-0 Junior» and «Copa Colombia · Sábado 19 de diciembre · Final · Finalizado»."""
    played = DASH in card.big
    title = f"{card.home} {card.big if played else VERSUS} {card.away}"
    when = card.small if played or card.big == VERSUS else f"{card.big} {card.small}"
    return title, " · ".join(x for x in (card.competition, card.foot, when) if x)


def key_of(card: Card) -> str:
    """Eight letters that change with what the picture says: the address of a picture that changed is another one."""
    return hashlib.sha256("|".join(astuple(card)).encode()).hexdigest()[:8]


def read(conn: psycopg.Connection[Any], fixture_id: int, *, now: datetime) -> Card | None:
    """The card of a match; None when there is no such match."""
    with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
        row = cur.execute(CARD_SQL, {"id": fixture_id}).fetchone()
    if row is None:
        return None
    # an hour the league has not said yet is one to be set, as the provider's own ``TBD`` (UX-582)
    unsaid = fixture_id in unsaid_hours.among(conn, [row["kickoff_at"]], now)
    return card_of({**row, "status_short": "TBD"} if unsaid else row, now=now)


__all__ = ["CARD_SQL", "STATES", "card_of", "day", "hour", "key_of", "middle", "read", "words_of"]
