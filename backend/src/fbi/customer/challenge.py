"""El reto del día (UX-526): the hidden player of each day, and what a reader tried (``customer.daily_challenges`` and
``customer.challenge_plays``, migration 0202). ``fbi.statmath.player_path`` has the rules of the clues and
``fbi.api.services.challenge_choice`` chooses the player.

A day is Colombia's. Its player is written once and his clues with him: the nightly rebuild of the histories changes neither in the middle
of the day.

A reader has five tries. The same player twice costs nothing. A game ends with the right one or with the fifth miss, and nothing changes
it then. «Días seguidos» counts the days in a row with a game played to its end, right or not, up to today - or to yesterday while today's
is still to play. No points and no table of readers.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Any, Final
from zoneinfo import ZoneInfo

import psycopg
from psycopg.rows import dict_row

from fbi.customer.db import CustomerError, write_connection
from fbi.statmath.player_path import TRIES, Stop

BOGOTA: Final = ZoneInfo("America/Bogota")


@dataclass(frozen=True, slots=True)
class Hidden:
    """The player of a day, with his clues as they were when he was chosen."""

    day: date
    number: int
    player_id: int
    name: str
    position: str
    born: date
    country: str
    stops: tuple[Stop, ...]


@dataclass(frozen=True, slots=True)
class Play:
    tried: tuple[int, ...] = ()
    solved: bool = False
    finished: bool = False

    @property
    def misses(self) -> int:
        return len(self.tried) - int(self.solved)


@dataclass(frozen=True, slots=True)
class Record:
    """The games a reader played to the end."""

    streak: int
    played: int
    solved: int
    tries: int
    """The tries of the solved ones, added up."""


def day_of(at: datetime) -> date:
    return at.astimezone(BOGOTA).date()


def ends_at(day: date) -> datetime:
    """Colombia's midnight after a day: when the next one comes out."""
    return datetime.combine(day + timedelta(days=1), time(), BOGOTA).astimezone(UTC)


# ── the player of the day ─────────────────────────────────────────────


def of_day(conn: psycopg.Connection[Any], day: date) -> Hidden | None:
    row = conn.execute("SELECT d.player_id, d.clues, d.day - (SELECT min(f.day) FROM customer.daily_challenges f) + 1 "
                       "FROM customer.daily_challenges d WHERE d.day = %s", (day,)).fetchone()
    if row is None:
        return None
    clues = row[1]
    return Hidden(day=day, number=int(row[2]), player_id=int(row[0]), name=clues["name"], position=clues["position"],
                  born=date.fromisoformat(clues["born"]), country=clues["country"], stops=tuple(Stop(**s) for s in clues["stops"]))


def hide(day: date, player_id: int, *, name: str, position: str, born: date, country: str, stops: Sequence[Stop]) -> None:
    """The player of a day, once: whoever writes first is the one that counts."""
    clues = {"name": name, "position": position, "born": born.isoformat(), "country": country,
             "stops": [{"team_id": s.team_id, "name": s.name, "since": s.since} for s in stops]}
    with write_connection() as conn:
        conn.execute("INSERT INTO customer.daily_challenges (day, player_id, clues) VALUES (%s, %s, %s) ON CONFLICT (day) DO NOTHING",
                     (day, player_id, json.dumps(clues, ensure_ascii=False)))


# ── what a reader tried ───────────────────────────────────────────────


def play_of(conn: psycopg.Connection[Any], user_id: int, day: date) -> Play:
    row = conn.execute("SELECT tried, solved, finished_at IS NOT NULL FROM customer.challenge_plays WHERE user_id = %s AND day = %s",
                       (user_id, day)).fetchone()
    return Play() if row is None else Play(tuple(int(x) for x in row[0]), bool(row[1]), bool(row[2]))


def guess(user_id: int, day: date, player_id: int, *, right: bool, at: datetime) -> Play:
    """One try. A game that ended takes no more (409 ``challenge_finished``); a player already tried costs nothing."""
    with write_connection() as conn:
        conn.execute("INSERT INTO customer.challenge_plays (user_id, day, created_at) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
                     (user_id, day, at))
        row = conn.execute("SELECT tried, solved, finished_at IS NOT NULL FROM customer.challenge_plays WHERE user_id = %s AND day = %s "
                           "FOR UPDATE", (user_id, day)).fetchone()
        assert row is not None
        before = Play(tuple(int(x) for x in row[0]), bool(row[1]), bool(row[2]))
        if before.finished:
            raise CustomerError(409, "challenge_finished", "this game has already ended")
        if player_id in before.tried:
            return before
        tried = (*before.tried, player_id)
        after = Play(tried, right, right or len(tried) >= TRIES)
        conn.execute("UPDATE customer.challenge_plays SET tried = %s, solved = %s, finished_at = %s WHERE user_id = %s AND day = %s",
                     (list(tried), right, at if after.finished else None, user_id, day))
    return after


def streak(days: Sequence[date], today: date) -> int:
    """The days in a row, up to today or, while today's is still to play, to yesterday. ``days``: the newest first."""
    expected = today if days and days[0] == today else today - timedelta(days=1)
    count = 0
    for day in days:
        if day != expected:
            break
        count, expected = count + 1, expected - timedelta(days=1)
    return count


def record_of(conn: psycopg.Connection[Any], user_id: int, today: date) -> Record:
    rows = conn.execute("SELECT day, solved, cardinality(tried) FROM customer.challenge_plays WHERE user_id = %s AND finished_at IS NOT NULL "
                        "ORDER BY day DESC", (user_id,)).fetchall()
    won = [int(r[2]) for r in rows if r[1]]
    return Record(streak=streak([r[0] for r in rows], today), played=len(rows), solved=len(won), tries=sum(won))


def export_rows(conn: psycopg.Connection[Any], user_id: int) -> list[dict[str, Any]]:
    """What they played, for the copy of their data: each day, the players they tried and whether one was the right one."""
    with conn.cursor(row_factory=dict_row) as cur:
        return cur.execute("""
            SELECT p.day, p.solved, p.finished_at,
                   ARRAY(SELECT COALESCE(m.name, '') FROM unnest(p.tried) WITH ORDINALITY AS t(id, place)
                           LEFT JOIN core.players m ON m.id = t.id ORDER BY t.place) AS tried
              FROM customer.challenge_plays p WHERE p.user_id = %s ORDER BY p.day
        """, (user_id,)).fetchall()


def forget(conn: psycopg.Connection[Any], user_id: int) -> None:
    """The account anonymised (A7): its games go."""
    conn.execute("DELETE FROM customer.challenge_plays WHERE user_id = %s", (user_id,))


__all__ = ["BOGOTA", "Hidden", "Play", "Record", "day_of", "ends_at", "export_rows", "forget", "guess", "hide", "of_day", "play_of", "record_of",
           "streak"]
