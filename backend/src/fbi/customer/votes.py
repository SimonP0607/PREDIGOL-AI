"""«¿Quién gana?» (UX-527): the vote of a reader in a match (``customer.match_votes``, migration 0203).

One vote per match - the home side, the draw or the away side, at ninety minutes -, which may be changed until the match starts and never
after. Nobody is told another's: only how many there are of each. Votes change no forecast, no pick and no price.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final, Literal, cast

import psycopg
from psycopg.rows import dict_row

from fbi.customer.db import CustomerError, write_connection

Choice = Literal["home", "draw", "away"]
CHOICES: Final[tuple[Choice, ...]] = ("home", "draw", "away")


@dataclass(frozen=True, slots=True)
class Played:
    """A match the reader voted in that has finished: what they said and what happened at ninety minutes."""

    fixture_id: int
    kickoff_at: datetime
    choice: Choice
    result: Choice


def outcome(home: int, away: int) -> Choice:
    return "home" if home > away else "away" if away > home else "draw"


def mine(conn: psycopg.Connection[Any], user_id: int, fixture_id: int) -> Choice | None:
    row = conn.execute("SELECT choice FROM customer.match_votes WHERE user_id = %s AND fixture_id = %s", (user_id, fixture_id)).fetchone()
    return None if row is None else cast(Choice, row[0])


def counts(conn: psycopg.Connection[Any], fixture_id: int) -> dict[Choice, int]:
    """How many readers said each thing."""
    rows = conn.execute("SELECT choice, count(*) FROM customer.match_votes WHERE fixture_id = %s GROUP BY choice", (fixture_id,)).fetchall()
    found = {str(r[0]): int(r[1]) for r in rows}
    return {c: found.get(c, 0) for c in CHOICES}


def total_of(conn: psycopg.Connection[Any], user_id: int) -> int:
    row = conn.execute("SELECT count(*) FROM customer.match_votes WHERE user_id = %s", (user_id,)).fetchone()
    return 0 if row is None else int(row[0])


def played(conn: psycopg.Connection[Any], user_id: int) -> list[Played]:
    """The reader's votes in matches that finished on the pitch, the newest first. One decided off it (awarded, walkover) had no winner."""
    rows = conn.execute("""
        SELECT v.fixture_id, f.kickoff_at, v.choice, r.reg_goals_home, r.reg_goals_away
          FROM customer.match_votes v
          JOIN core.fixtures f ON f.id = v.fixture_id AND f.status_short IN ('FT', 'AET', 'PEN')
          JOIN core.fixture_results r ON r.fixture_id = f.id AND r.reg_goals_home IS NOT NULL AND r.reg_goals_away IS NOT NULL
         WHERE v.user_id = %s ORDER BY f.kickoff_at DESC, f.id DESC
    """, (user_id,)).fetchall()
    return [Played(int(r[0]), r[1], cast(Choice, r[2]), outcome(int(r[3]), int(r[4]))) for r in rows]


def vote(user_id: int, fixture_id: int, choice: Choice, *, at: datetime) -> None:
    """Votes, or changes the vote. 404 ``not_found`` for a match that is not one; 409 ``match_started`` once it started - or when it is not
    going to be played as it was."""
    with write_connection() as conn:
        row = conn.execute("SELECT kickoff_at, status_group FROM core.fixtures WHERE id = %s", (fixture_id,)).fetchone()
        if row is None:
            raise CustomerError(404, "not_found", "no such match")
        if row[1] != "scheduled" or row[0] is None or row[0] <= at:
            raise CustomerError(409, "match_started", "this match takes no more votes")
        conn.execute("""
            INSERT INTO customer.match_votes (user_id, fixture_id, choice, created_at, updated_at) VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (user_id, fixture_id) DO UPDATE SET choice = EXCLUDED.choice, updated_at = EXCLUDED.updated_at
             WHERE customer.match_votes.choice <> EXCLUDED.choice
        """, (user_id, fixture_id, choice, at, at))


def export_rows(conn: psycopg.Connection[Any], user_id: int) -> list[dict[str, Any]]:
    """Their votes, for the copy of their data."""
    with conn.cursor(row_factory=dict_row) as cur:
        return cur.execute("""
            SELECT h.name AS home, a.name AS away, f.kickoff_at, v.choice, v.created_at, v.updated_at
              FROM customer.match_votes v JOIN core.fixtures f ON f.id = v.fixture_id
              JOIN core.teams h ON h.id = f.home_team_id JOIN core.teams a ON a.id = f.away_team_id
             WHERE v.user_id = %s ORDER BY f.kickoff_at, f.id
        """, (user_id,)).fetchall()


def forget(conn: psycopg.Connection[Any], user_id: int) -> None:
    """The account anonymised (A7): its votes go, and the counts with them."""
    conn.execute("DELETE FROM customer.match_votes WHERE user_id = %s", (user_id,))


__all__ = ["CHOICES", "Choice", "Played", "counts", "export_rows", "forget", "mine", "outcome", "played", "total_of", "vote"]
