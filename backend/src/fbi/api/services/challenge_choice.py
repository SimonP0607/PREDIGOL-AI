"""El reto del día (UX-526): who is hidden each day. PrediGol chooses him alone, a few days ahead, and writes him once
(``fbi.customer.challenge``).

WHO CAN BE
----------
A player who is today, and has been seen lately (``SEEN``), at a club of the leagues most followed (``LEAGUES``: those of the first group of
``fbi.intel.day_priority`` and Colombia's), with ``REGULAR`` matches there or more; whose clubs make a game (``fbi.statmath.player_path``);
and who was not the player of any day of the last year.

WHO IS
------
The best known of them: those who played in the great tournaments of the last seasons and for their national side (``fame``). One day in
three he is Colombian, or plays in Colombia. Among the first ``WELL_KNOWN`` of the day's list the order is a draw by the date and the player.

WHEN
----
``ready`` looks every few minutes (``fbi.api.warm``) and gives the next days (``AHEAD``) their player, one a turn: it reads the histories of
thousands of players, and at Colombia's midnight, when a day begins, the night's backup is running. A day that begins without one gets it
from its first reader (``of_day``), who waits for it; if nobody can be chosen, the page says there is no challenge that day.
"""

from __future__ import annotations

import hashlib
import threading
import time
from collections.abc import Iterable
from datetime import date, timedelta
from typing import Final

import psycopg
import structlog

from fbi.api.cache import shared
from fbi.api.repositories import Conn, Row, fetch_all
from fbi.competitions.card import reserve_sides
from fbi.core.clock import now
from fbi.customer import challenge as store
from fbi.intel import day_priority
from fbi.statmath.player_path import (
    MIN_CLUBS,
    MIN_STOPS,
    Stop,
    Streak,
    path,
    spoken_name,
)

log = structlog.get_logger(__name__)

COLOMBIA: Final = "Colombia"
COLOMBIAN_LEAGUE: Final = 239
LEAGUES: Final = tuple(sorted({*day_priority.GROUPS[1], COLOMBIAN_LEAGUE}))
STAGES: Final = (1, 2, 4, 9, 13)
"""Where a player becomes known: the World Cup, the Champions League, the Euro, the Copa América and the Libertadores."""
STAGE_YEARS: Final = 3
SEEN: Final = timedelta(days=120)
"""A summer without matches is shorter."""
REGULAR: Final = 8
UNUSED: Final = timedelta(days=365)
WELL_KNOWN: Final = 250
ONE_IN: Final = 3
AHEAD: Final = 3
KEPT_SECONDS: Final = 900.0
AGAIN_SECONDS: Final = 300.0
"""After a choice that failed, how long before a reader's request tries another."""

POOL_SQL: Final = """
WITH clubs AS (
    SELECT DISTINCT t.provider_team_id, c.provider_league_id AS league
      FROM core.competitions c
      JOIN core.competition_seasons cs ON cs.competition_id = c.id AND cs.is_current
      JOIN core.fixtures f ON f.competition_season_id = cs.id
      JOIN core.teams t ON t.id = f.home_team_id
     WHERE c.provider_league_id = ANY(%(leagues)s) AND c.competition_type = 'domestic_league'
), there AS MATERIALIZED (
    SELECT s.provider_player_id, min(k.league) AS league, max(s.matches) AS matches
      FROM clubs k JOIN core.player_spells s ON s.provider_team_id = k.provider_team_id
     WHERE s.valid_to IS NULL AND s.last_evidence >= %(seen)s AND s.matches >= %(regular)s
     GROUP BY s.provider_player_id
), story AS MATERIALIZED (
    SELECT s.provider_player_id FROM there JOIN core.player_spells s USING (provider_player_id)
     GROUP BY s.provider_player_id HAVING count(*) >= %(stops)s AND count(DISTINCT s.provider_team_id) >= %(clubs)s
), stages AS (
    SELECT s.provider_player_id, count(DISTINCT (s.provider_league_id, s.season)) AS stages
      FROM story JOIN core.player_season_stats s USING (provider_player_id)
     WHERE s.provider_league_id = ANY(%(stages)s) AND s.season >= %(since)s AND s.minutes > 0
     GROUP BY s.provider_player_id
)
SELECT p.id, p.provider_player_id, p.name, p.firstname, p.birth_date, p.nationality, p.position, there.league, there.matches,
       COALESCE(stages.stages, 0) AS stages,
       (SELECT count(*) FROM core.player_national_caps c WHERE c.provider_player_id = p.provider_player_id AND c.appeared) AS caps
  FROM story JOIN there USING (provider_player_id) JOIN core.players p USING (provider_player_id)
  LEFT JOIN stages USING (provider_player_id)
 WHERE p.birth_date IS NOT NULL AND p.nationality IS NOT NULL AND p.position IS NOT NULL
   AND NOT EXISTS (SELECT 1 FROM customer.daily_challenges d WHERE d.player_id = p.id AND d.day > %(unused)s)
"""

STREAKS_SQL: Final = """
SELECT t.id AS team_id, COALESCE(t.name, s.team_name) AS name, COALESCE(k.is_national, t.is_national, false) AS national,
       s.valid_from, s.valid_to, s.matches
  FROM core.player_spells s
  LEFT JOIN core.teams t ON t.provider_team_id = s.provider_team_id
  LEFT JOIN core.team_kind k ON k.team_id = t.id
 WHERE s.provider_player_id = %(player)s
 ORDER BY s.ordinal
"""


def fame(row: Row) -> int:
    """How well known he is, to put the known ones first and for nothing else: a great tournament counts as ten matches for his national
    side, and ten matches at his club, twenty at most, as one."""
    return 10 * int(row["stages"]) + int(row["caps"]) + min(int(row["matches"]), 200) // 10


def _draw(day: date, player_id: int) -> str:
    return hashlib.sha256(f"{day.isoformat()}:{player_id}".encode()).hexdigest()


def in_order(rows: Iterable[Row], day: date) -> list[Row]:
    """The candidates as the day tries them: its list first - one day in three Colombia's -, the best known of it by a draw and then the
    rest; and the other list after it."""
    everyone = sorted(rows, key=lambda r: (-fame(r), int(r["id"])))
    ours: list[Row] = []
    others: list[Row] = []
    for r in everyone:
        (ours if r["nationality"] == COLOMBIA or int(r["league"]) == COLOMBIAN_LEAGUE else others).append(r)
    out: list[Row] = []
    for found in ((ours, others) if day.toordinal() % ONE_IN == 0 else (others, ours)):
        out += sorted(found[:WELL_KNOWN], key=lambda r: _draw(day, int(r["id"]))) + found[WELL_KNOWN:]
    return out


def stops_of(conn: Conn, provider_player_id: int) -> tuple[Stop, ...]:
    rows = fetch_all(conn, STREAKS_SQL, {"player": provider_player_id})
    return path(Streak(team_id=r["team_id"], name=r["name"], aside=bool(r["national"]) or bool(reserve_sides([r["name"] or ""])),
                       valid_from=r["valid_from"], valid_to=r["valid_to"], matches=int(r["matches"])) for r in rows)


def choose(conn: Conn, day: date) -> bool:
    """Gives a day its player, if anybody can be."""
    rows = fetch_all(conn, POOL_SQL, {"leagues": list(LEAGUES), "stages": list(STAGES), "since": day.year - STAGE_YEARS, "seen": day - SEEN,
                                      "regular": REGULAR, "stops": MIN_STOPS, "clubs": MIN_CLUBS, "unused": day - UNUSED})
    for man in in_order(rows, day):
        stops = stops_of(conn, int(man["provider_player_id"]))
        if stops:
            store.hide(day, int(man["id"]), name=spoken_name(man["name"], man["firstname"]), position=man["position"],
                       born=man["birth_date"], country=man["nationality"], stops=stops)
            return True
    log.warning("challenge_nobody", day=day.isoformat(), candidates=len(rows))
    return False


@shared(KEPT_SECONDS)
def ready(conn: Conn) -> date | None:
    """Gives the first of the next days without a player its own; the day, or None when they all have one."""
    today = store.day_of(now())
    chosen = {r["day"] for r in fetch_all(conn, "SELECT day FROM customer.daily_challenges WHERE day >= %(today)s", {"today": today})}
    day = next((d for n in range(AHEAD) if (d := today + timedelta(days=n)) not in chosen), None)
    return day if day is not None and choose(conn, day) else None


_CHOOSING = threading.Lock()
_FAILED: dict[date, float] = {}


def of_day(conn: Conn, day: date) -> store.Hidden | None:
    """The player of a day that has begun; chosen now if it has none, one request at a time, and not again for a while when it fails."""
    found = store.of_day(conn, day)
    if found is not None:
        return found
    with _CHOOSING:
        found = store.of_day(conn, day)  # another request may have just chosen him
        if found is not None or time.monotonic() < _FAILED.get(day, 0.0):
            return found
        try:
            done = choose(conn, day)
        except psycopg.Error as exc:
            conn.rollback()
            done = False
            log.warning("challenge_not_chosen", day=day.isoformat(), error=exc.__class__.__name__)
        if not done:
            _FAILED.clear()
            _FAILED[day] = time.monotonic() + AGAIN_SECONDS
            return None
    return store.of_day(conn, day)


__all__ = ["AHEAD", "KEPT_SECONDS", "LEAGUES", "choose", "fame", "in_order", "of_day", "ready", "stops_of"]
