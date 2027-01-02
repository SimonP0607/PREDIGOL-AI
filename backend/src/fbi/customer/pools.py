"""«La polla» (UX-563): the groups of readers who say the score of each match (migration 0213). What a score is worth and who goes ahead are
the pure rules of ``fbi.statmath.score_game``.

    group    a name, a competition - the tournament being played, or one round of it - and whoever enters by its link: up to ``MOST_PEOPLE``.
             Whoever makes it may name it again, put somebody out, let them back and close it. PrediGol's own has no owner and no limit
    score    one for each match and reader, good for all their groups, changed until the match starts. It counts in a group when the match starts
             after the group was made; a match put off keeps it and counts the day it is played
    table    the matches that ended on the pitch, by the score of the ninety minutes. One awarded or abandoned is worth nothing to anybody
    PrediGol its own score of each match that started, written once by the API (``fbi.api.services.pool_keeper``)
    seen by  who shares a group: the name the reader chose to be seen by and, once a match starts, what they said of it. Never an address: a
             name that is the first part of theirs is not one they chose (``shows_address``)

No money and no prizes. Nothing here changes a forecast, a pick or a price. The messenger reads ``MISSING_SQL`` and who ended where, and never a score.
"""

from __future__ import annotations

import re
import secrets
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Final, Literal

import psycopg
from psycopg.rows import dict_row

from fbi.auth import names as readers
from fbi.customer.db import CustomerError, write_connection
from fbi.statmath.score_game import EXACT, OUTCOME, Score, Tally

MOST_PEOPLE: Final = 50
"""Of a group a reader makes."""
MOST_MADE: Final = 10
"""The groups one reader keeps going at once."""
MOST_IN: Final = 30
SHORTEST: Final = 3
LONGEST: Final = 40
AHEAD: Final = timedelta(days=7)
"""How far ahead a match without a score is said to be missing."""
LETTERS: Final = "abcdefghjkmnpqrstuvwxyz23456789"
"""Of the codes: none that is read as another."""
CODE: Final = re.compile(r"^[a-z0-9]{12}$")
PREDIGOL: Final = 0
"""PrediGol's place among the members of a group: no row has this number."""

State = Literal["open", "ended", "closed"]


@dataclass(frozen=True, slots=True)
class Pool:
    id: int
    code: str
    name: str
    owner_id: int | None
    official: bool
    season_id: int
    tournament: str | None
    round: str | None
    predigol: bool
    since: datetime
    created_at: datetime
    closed_at: datetime | None
    ended_at: datetime | None
    last_round: str | None = None
    """The last round that was played whole (UX-594)."""

    @property
    def state(self) -> State:
        return "closed" if self.closed_at is not None else "ended" if self.ended_at is not None else "open"


@dataclass(frozen=True, slots=True)
class Mine:
    """A group the reader is in."""

    pool: Pool
    member: int
    """The reader's number in it."""
    people: int
    place: int | None
    """Where they ended, once it ended."""


@dataclass(frozen=True, slots=True)
class Person:
    member: int
    user_id: int
    name: str
    joined_at: datetime
    out: bool


@dataclass(frozen=True, slots=True)
class Missing:
    """A match a reader has not said a score of, in one of their groups."""

    pool_id: int
    fixture_id: int
    kickoff_at: datetime


@dataclass(frozen=True, slots=True)
class Call:
    """PrediGol's score of a match that started; ``score`` is None when it had no forecast of it."""

    score: Score | None


COLUMNS: Final = ("p.id, p.code, p.name, p.owner_id, p.official, p.competition_season_id, p.tournament, p.round, p.predigol, p.since, p.created_at, "
                  "p.closed_at, p.ended_at, p.last_round")
PEOPLE: Final = "(SELECT count(*) FROM customer.pool_members o WHERE o.pool_id = p.id AND o.out_at IS NULL)"

IN_POOL: Final = """(f.competition_season_id = p.competition_season_id AND f.kickoff_at > p.since
       AND (p.closed_at IS NULL OR f.kickoff_at < p.closed_at) AND (p.round IS NULL OR f.round = p.round)
       AND (p.tournament IS NULL OR f.round = p.tournament OR starts_with(f.round, p.tournament || ' - ')))"""
"""Whether the match ``f`` counts in the group ``p``: of its competition, its tournament and its round, and started after it was made."""

MISSING_SQL: Final = f"""
SELECT m.user_id, p.id AS pool_id, f.id AS fixture_id, f.kickoff_at, f.competition_season_id, f.round
  FROM customer.pool_members m
  JOIN customer.pools p ON p.id = m.pool_id AND p.closed_at IS NULL AND p.ended_at IS NULL
  JOIN core.fixtures f ON {IN_POOL} AND f.status_group = 'scheduled' AND f.kickoff_at > %(at)s AND f.kickoff_at <= %(until)s
 WHERE m.out_at IS NULL AND (%(user)s::bigint IS NULL OR m.user_id = %(user)s)
   AND NOT EXISTS (SELECT 1 FROM customer.score_guesses g WHERE g.user_id = m.user_id AND g.fixture_id = f.id)
 ORDER BY m.user_id, f.kickoff_at, f.id, p.id
"""

TALLY_SQL: Final = f"""
WITH played AS (
    SELECT f.id, COALESCE(f.round, '') AS round, r.reg_goals_home AS home, r.reg_goals_away AS away
      FROM customer.pools p
      JOIN core.fixtures f ON {IN_POOL} AND f.status_short IN ('FT', 'AET', 'PEN')
      JOIN core.fixture_results r ON r.fixture_id = f.id AND r.reg_goals_home IS NOT NULL AND r.reg_goals_away IS NOT NULL
     WHERE p.id = %(pool)s
), said AS (
    SELECT m.id AS member, g.fixture_id, g.home, g.away
      FROM customer.pool_members m JOIN customer.score_guesses g ON g.user_id = m.user_id
     WHERE m.pool_id = %(pool)s AND m.out_at IS NULL
    UNION ALL
    SELECT {PREDIGOL}, c.fixture_id, c.home, c.away
      FROM customer.pool_calls c JOIN customer.pools p ON p.id = %(pool)s AND p.predigol WHERE c.home IS NOT NULL
)
SELECT s.member, w.round, count(*) FILTER (WHERE s.home = w.home AND s.away = w.away) AS exact,
       count(*) FILTER (WHERE (s.home <> w.home OR s.away <> w.away) AND sign(s.home - s.away) = sign(w.home - w.away)) AS outcome
  FROM played w JOIN said s ON s.fixture_id = w.id GROUP BY s.member, w.round
"""
"""How many exact scores and how many outcomes alone each one has of each round. The rule is ``score_game.worth``'s; a test holds the two equal."""


def _pool(row: Mapping[str, Any]) -> Pool:
    return Pool(id=int(row["id"]), code=row["code"], name=row["name"], owner_id=None if row["owner_id"] is None else int(row["owner_id"]),
                official=bool(row["official"]), season_id=int(row["competition_season_id"]), tournament=row["tournament"], round=row["round"],
                predigol=bool(row["predigol"]), since=row["since"], created_at=row["created_at"], closed_at=row["closed_at"], ended_at=row["ended_at"], last_round=row["last_round"])


def _mine(row: Mapping[str, Any]) -> Mine:
    return Mine(_pool(row), int(row["member"]), int(row["people"]), None if row["place"] is None else int(row["place"]))


def _all(conn: psycopg.Connection[Any], sql: str, params: Any = None) -> list[dict[str, Any]]:
    with conn.cursor(row_factory=dict_row) as cur:
        return cur.execute(sql, params).fetchall()


def _one(conn: psycopg.Connection[Any], sql: str, params: Any = None) -> dict[str, Any] | None:
    with conn.cursor(row_factory=dict_row) as cur:
        return cur.execute(sql, params).fetchone()


# ── the names others read ─────────────────────────────────────────────────────────────

def clean_name(raw: str) -> str:
    """The name of a group as it is kept: on one line, without what cannot be seen, and nothing that takes who reads it elsewhere."""
    seen = "".join(" " if c.isspace() else c for c in unicodedata.normalize("NFC", raw) if c.isspace() or not unicodedata.category(c).startswith("C"))
    name = " ".join(seen.split())
    if not SHORTEST <= len(name) <= LONGEST:
        raise CustomerError(422, "invalid_name", f"a name of {SHORTEST} to {LONGEST} characters")
    if readers.ELSEWHERE.search(name):
        raise CustomerError(422, "name_goes_elsewhere", "no addresses, pages or phone numbers in a name")
    return name


def readers_name(raw: str) -> str:
    """The name of a reader's group: one that does not pass for PrediGol's own (UX-569)."""
    name = clean_name(raw)
    if readers.of_the_house(name):
        raise CustomerError(422, "name_of_the_house", "a name that passes for PrediGol's own")
    return name


def shows_address(name: str, email: str) -> bool:
    """Whether a visible name says part of the reader's address: the one an account gets until its reader writes another is what goes before the @
    (``fbi.auth.store.free_display_name``). A group shows it to others: they choose one first."""
    said, local = name.strip().lower(), email.split("@", 1)[0].strip().lower()
    return "@" in said or re.fullmatch(re.escape(local[:80]) + r"(?:-\d+)?", said) is not None


def must_name(name: str, email: str, role: str) -> bool:
    """Whether a reader chooses another name before others read theirs: it says part of their address, or it is one they could not take today, with a page or a phone
    number in it (SEG-044). The owner's own is the house's."""
    return shows_address(name, email) or (role != "SUPER_ADMIN" and readers.clean(name) is None)


# ── the groups ────────────────────────────────────────────────────────────────────────

def mine(conn: psycopg.Connection[Any], user_id: int) -> list[Mine]:
    """The reader's groups: the ones still going first, the last they entered before; PrediGol's own after theirs."""
    rows = _all(conn, f"""
        SELECT {COLUMNS}, m.id AS member, m.place, {PEOPLE} AS people
          FROM customer.pool_members m JOIN customer.pools p ON p.id = m.pool_id
         WHERE m.user_id = %s AND m.out_at IS NULL
         ORDER BY (p.closed_at IS NOT NULL OR p.ended_at IS NOT NULL), p.official, m.joined_at DESC, p.id DESC
    """, (user_id,))
    return [_mine(r) for r in rows]


def of(conn: psycopg.Connection[Any], user_id: int, pool_id: int) -> Mine | None:
    """One of the reader's groups; None for one they are not in, as for one that does not exist."""
    row = _one(conn, f"""
        SELECT {COLUMNS}, m.id AS member, m.place, {PEOPLE} AS people
          FROM customer.pool_members m JOIN customer.pools p ON p.id = m.pool_id
         WHERE m.user_id = %s AND m.out_at IS NULL AND p.id = %s
    """, (user_id, pool_id))
    return None if row is None else _mine(row)


def by_code(conn: psycopg.Connection[Any], code: str) -> tuple[Pool, int] | None:
    """The group of a link, and how many are in it."""
    if CODE.fullmatch(code) is None:
        return None
    row = _one(conn, f"SELECT {COLUMNS}, {PEOPLE} AS people FROM customer.pools p WHERE p.code = %s", (code,))
    return None if row is None else (_pool(row), int(row["people"]))


def official(conn: psycopg.Connection[Any], user_id: int) -> tuple[Pool, int] | None:
    """PrediGol's own group that is going, for a reader who is not in it; the newest when there are two."""
    row = _one(conn, f"""
        SELECT {COLUMNS}, {PEOPLE} AS people
          FROM customer.pools p
         WHERE p.official AND p.closed_at IS NULL AND p.ended_at IS NULL
           AND NOT EXISTS (SELECT 1 FROM customer.pool_members m WHERE m.pool_id = p.id AND m.user_id = %s)
         ORDER BY p.created_at DESC, p.id DESC LIMIT 1
    """, (user_id,))
    return None if row is None else (_pool(row), int(row["people"]))


def _code() -> str:
    return "".join(secrets.choice(LETTERS) for _ in range(12))


def _open_of(conn: psycopg.Connection[Any], user_id: int) -> tuple[int, int]:
    """How many groups still going the reader keeps, and how many they are in. Their account is held meanwhile: two at once count one another."""
    conn.execute("SELECT pg_advisory_xact_lock(hashtext('customer.pools'), %s)", (user_id % 2**31,))
    row = conn.execute("""
        SELECT count(*) FILTER (WHERE p.owner_id = %(u)s), count(*)
          FROM customer.pool_members m JOIN customer.pools p ON p.id = m.pool_id
         WHERE m.user_id = %(u)s AND m.out_at IS NULL AND p.closed_at IS NULL AND p.ended_at IS NULL
    """, {"u": user_id}).fetchone()
    assert row is not None
    return int(row[0]), int(row[1])


def make(user_id: int, *, name: str, season_id: int, tournament: str | None, round_: str | None, predigol: bool, at: datetime) -> Pool:
    """A group of the reader's, with them in it."""
    kept = readers_name(name)
    with write_connection() as conn:
        made, inside = _open_of(conn, user_id)
        if made >= MOST_MADE:
            raise CustomerError(409, "too_many_made", f"at most {MOST_MADE} groups of one's own at once")
        if inside >= MOST_IN:
            raise CustomerError(409, "too_many_in", f"at most {MOST_IN} groups at once")
        row = _one(conn, f"""
            INSERT INTO customer.pools AS p (code, name, owner_id, official, competition_season_id, tournament, round, predigol, since, created_at)
            VALUES (%s, %s, %s, false, %s, %s, %s, %s, %s, %s) RETURNING {COLUMNS}
        """, (_code(), kept, user_id, season_id, tournament, round_, predigol, at, at))
        assert row is not None
        conn.execute("INSERT INTO customer.pool_members (pool_id, user_id, joined_at) VALUES (%s, %s, %s)", (row["id"], user_id, at))
    return _pool(row)


def open_official(name: str, season_id: int, tournament: str | None, *, at: datetime) -> bool:
    """PrediGol's own group of a tournament, once: whether it was made now."""
    with write_connection() as conn:
        done = conn.execute("""
            INSERT INTO customer.pools (code, name, owner_id, official, competition_season_id, tournament, round, predigol, since, created_at)
            VALUES (%s, %s, NULL, true, %s, %s, NULL, true, %s, %s) ON CONFLICT DO NOTHING
        """, (_code(), clean_name(name), season_id, tournament, at, at)).rowcount
    return done == 1


def join(user_id: int, code: str, *, at: datetime) -> int:
    """Enters the group of a link; nothing more for who is already in it. 404 for no group, 409 for one that is over or full, 403 for who was put
    out of it."""
    if CODE.fullmatch(code) is None:
        raise CustomerError(404, "not_found", "no such group")
    with write_connection() as conn:
        _made, inside = _open_of(conn, user_id)
        row = _one(conn, f"SELECT {COLUMNS} FROM customer.pools p WHERE p.code = %s FOR UPDATE", (code,))
        if row is None:
            raise CustomerError(404, "not_found", "no such group")
        pool = _pool(row)
        before = conn.execute("SELECT out_at IS NOT NULL FROM customer.pool_members WHERE pool_id = %s AND user_id = %s", (pool.id, user_id)).fetchone()
        if before is not None and before[0]:
            raise CustomerError(403, "put_out", "whoever made this group put this reader out of it")
        if before is not None:
            return pool.id
        if pool.state != "open":
            raise CustomerError(409, "pool_over", "this group is over")
        if inside >= MOST_IN:
            raise CustomerError(409, "too_many_in", f"at most {MOST_IN} groups at once")
        if not pool.official:
            people = conn.execute("SELECT count(*) FROM customer.pool_members WHERE pool_id = %s AND out_at IS NULL", (pool.id,)).fetchone()
            if people is not None and int(people[0]) >= MOST_PEOPLE:
                raise CustomerError(409, "pool_full", f"at most {MOST_PEOPLE} people in a group")
        conn.execute("INSERT INTO customer.pool_members (pool_id, user_id, joined_at) VALUES (%s, %s, %s)", (pool.id, user_id, at))
    return pool.id


def leave(user_id: int, pool_id: int) -> None:
    """Goes out of a group; its link brings them back. Whoever keeps one that is going closes it instead (409 ``owner_closes``)."""
    with write_connection() as conn:
        row = _one(conn, f"SELECT {COLUMNS} FROM customer.pools p JOIN customer.pool_members m ON m.pool_id = p.id AND m.user_id = %s AND m.out_at IS NULL "
                         "WHERE p.id = %s FOR UPDATE OF p", (user_id, pool_id))
        if row is None:
            raise CustomerError(404, "not_found", "no such group")
        pool = _pool(row)
        if pool.owner_id == user_id and pool.state == "open":
            raise CustomerError(409, "owner_closes", "whoever made a group closes it")
        conn.execute("DELETE FROM customer.pool_members WHERE pool_id = %s AND user_id = %s", (pool_id, user_id))
        if pool.owner_id == user_id:
            _hand_over(conn, user_id, pool_id)


def _owned(conn: psycopg.Connection[Any], user_id: int, pool_id: int) -> Pool:
    row = _one(conn, f"SELECT {COLUMNS} FROM customer.pools p WHERE p.id = %s AND p.owner_id = %s FOR UPDATE", (pool_id, user_id))
    if row is None:
        raise CustomerError(404, "not_found", "no such group of this reader")
    pool = _pool(row)
    if pool.state != "open":
        raise CustomerError(409, "pool_over", "this group is over")
    return pool


def rename(user_id: int, pool_id: int, name: str) -> None:
    kept = readers_name(name)
    with write_connection() as conn:
        _owned(conn, user_id, pool_id)
        conn.execute("UPDATE customer.pools SET name = %s WHERE id = %s", (kept, pool_id))


def new_link(user_id: int, pool_id: int) -> None:
    """Another link for a group: the one before leads nowhere from now on, and whoever is in it stays (UX-569)."""
    with write_connection() as conn:
        _owned(conn, user_id, pool_id)
        conn.execute("UPDATE customer.pools SET code = %s WHERE id = %s", (_code(), pool_id))


def close(user_id: int, pool_id: int, *, at: datetime) -> None:
    """Ends a group before its time: its table stays as it is, and nobody else enters."""
    with write_connection() as conn:
        _owned(conn, user_id, pool_id)
        conn.execute("UPDATE customer.pools SET closed_at = %s WHERE id = %s", (at, pool_id))


def put_out(user_id: int, pool_id: int, member: int, *, out: bool, at: datetime) -> None:
    """Puts somebody out of a group, or lets them back. Their scores are theirs: who comes back has the points they had."""
    with write_connection() as conn:
        _owned(conn, user_id, pool_id)
        row = conn.execute("SELECT user_id, out_at IS NOT NULL FROM customer.pool_members WHERE id = %s AND pool_id = %s FOR UPDATE", (member, pool_id)).fetchone()
        if row is None:
            raise CustomerError(404, "member_not_found", "nobody with that number in this group")
        if int(row[0]) == user_id:
            raise CustomerError(409, "not_oneself", "whoever made a group closes it")
        if out and not row[1]:
            conn.execute("UPDATE customer.pool_members SET out_at = %s WHERE id = %s", (at, member))
        elif not out and row[1]:
            people = conn.execute("SELECT count(*) FROM customer.pool_members WHERE pool_id = %s AND out_at IS NULL", (pool_id,)).fetchone()
            if people is not None and int(people[0]) >= MOST_PEOPLE:
                raise CustomerError(409, "pool_full", f"at most {MOST_PEOPLE} people in a group")
            conn.execute("UPDATE customer.pool_members SET out_at = NULL WHERE id = %s", (member,))


def people(conn: psycopg.Connection[Any], pool_id: int, *, with_out: bool = False) -> list[Person]:
    """Who is in a group, in the order they entered."""
    rows = _all(conn, """
        SELECT m.id, m.user_id, u.display_name, m.joined_at, m.out_at IS NOT NULL AS out
          FROM customer.pool_members m JOIN auth.users u ON u.id = m.user_id
         WHERE m.pool_id = %s AND (m.out_at IS NULL OR %s) ORDER BY m.out_at IS NOT NULL, m.joined_at, m.id
    """, (pool_id, with_out))
    return [Person(int(r["id"]), int(r["user_id"]), r["display_name"], r["joined_at"], bool(r["out"])) for r in rows]


def members(conn: psycopg.Connection[Any], pool_id: int) -> list[int]:
    """The numbers of who is in a group, in the order they entered."""
    rows = conn.execute("SELECT id FROM customer.pool_members WHERE pool_id = %s AND out_at IS NULL ORDER BY joined_at, id", (pool_id,)).fetchall()
    return [int(r[0]) for r in rows]


def names(conn: psycopg.Connection[Any], numbers: Sequence[int]) -> dict[int, str]:
    """The name each of these members is seen by."""
    if not numbers:
        return {}
    rows = conn.execute("SELECT m.id, u.display_name FROM customer.pool_members m JOIN auth.users u ON u.id = m.user_id WHERE m.id = ANY(%s)",
                        (list(numbers),)).fetchall()
    return {int(r[0]): str(r[1]) for r in rows}


# ── the scores ────────────────────────────────────────────────────────────────────────

def say(user_id: int, fixture_id: int, said: Score, *, at: datetime) -> None:
    """The score a reader says of a match, or the new one. 409 ``match_started`` once it started - or while it is not going to be played as it
    was -, ``not_in_a_pool`` for a match of none of their groups."""
    with write_connection() as conn:
        row = conn.execute("SELECT kickoff_at, status_group FROM core.fixtures WHERE id = %s", (fixture_id,)).fetchone()
        if row is None:
            raise CustomerError(404, "not_found", "no such match")
        if row[1] != "scheduled" or row[0] <= at:
            raise CustomerError(409, "match_started", "this match takes no more scores")
        counts = conn.execute(f"""
            SELECT 1 FROM customer.pool_members m
              JOIN customer.pools p ON p.id = m.pool_id AND p.closed_at IS NULL AND p.ended_at IS NULL
              JOIN core.fixtures f ON f.id = %s AND {IN_POOL}
             WHERE m.user_id = %s AND m.out_at IS NULL LIMIT 1
        """, (fixture_id, user_id)).fetchone()
        if counts is None:
            raise CustomerError(409, "not_in_a_pool", "this match counts in none of this reader's groups")
        conn.execute("""
            INSERT INTO customer.score_guesses (user_id, fixture_id, home, away, created_at, updated_at) VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (user_id, fixture_id) DO UPDATE SET home = EXCLUDED.home, away = EXCLUDED.away, updated_at = EXCLUDED.updated_at
             WHERE (customer.score_guesses.home, customer.score_guesses.away) IS DISTINCT FROM (EXCLUDED.home, EXCLUDED.away)
        """, (user_id, fixture_id, said.home, said.away, at, at))


def said_by(conn: psycopg.Connection[Any], user_id: int, fixture_ids: Sequence[int]) -> dict[int, Score]:
    """What a reader said of these matches."""
    if not fixture_ids:
        return {}
    rows = conn.execute("SELECT fixture_id, home, away FROM customer.score_guesses WHERE user_id = %s AND fixture_id = ANY(%s)",
                        (user_id, list(fixture_ids))).fetchall()
    return {int(r[0]): Score(int(r[1]), int(r[2])) for r in rows}


def said_of(conn: psycopg.Connection[Any], pool_id: int, fixture_id: int) -> dict[int, Score]:
    """What each member of a group said of a match, by their number in it."""
    rows = conn.execute("""
        SELECT m.id, g.home, g.away FROM customer.pool_members m JOIN customer.score_guesses g ON g.user_id = m.user_id AND g.fixture_id = %s
         WHERE m.pool_id = %s AND m.out_at IS NULL
    """, (fixture_id, pool_id)).fetchall()
    return {int(r[0]): Score(int(r[1]), int(r[2])) for r in rows}


def missing(conn: psycopg.Connection[Any], user_id: int, *, at: datetime) -> list[Missing]:
    """The matches of the reader's groups that start within ``AHEAD`` and have no score of theirs, the first to start before. A match of two of
    their groups comes in each."""
    return [Missing(int(r["pool_id"]), int(r["fixture_id"]), r["kickoff_at"]) for r in _all(conn, MISSING_SQL, {"user": user_id, "at": at, "until": at + AHEAD})]


def tallies(conn: psycopg.Connection[Any], pool_id: int) -> dict[int, dict[str, Tally]]:
    """What each member of a group has of each round, by their number in it (``PREDIGOL``'s own); who has nothing yet is not in it."""
    out: dict[int, dict[str, Tally]] = {}
    for member, round_, exact, outcome in conn.execute(TALLY_SQL, {"pool": pool_id}).fetchall():
        out.setdefault(int(member), {})[str(round_)] = Tally(EXACT * int(exact) + OUTCOME * int(outcome), int(exact))
    return out


# ── PrediGol's own ────────────────────────────────────────────────────────────────────

def calls(conn: psycopg.Connection[Any], fixture_ids: Sequence[int]) -> dict[int, Call]:
    """PrediGol's score of the matches that have one written."""
    if not fixture_ids:
        return {}
    rows = conn.execute("SELECT fixture_id, home, away FROM customer.pool_calls WHERE fixture_id = ANY(%s)", (list(fixture_ids),)).fetchall()
    return {int(r[0]): Call(None if r[1] is None else Score(int(r[1]), int(r[2]))) for r in rows}


def without_call(conn: psycopg.Connection[Any], *, limit: int = 200) -> list[tuple[int, datetime]]:
    """The matches that started and count in a group PrediGol plays in, without its score written: which and when they started."""
    rows = conn.execute(f"""
        SELECT DISTINCT f.id, f.kickoff_at FROM customer.pools p JOIN core.fixtures f ON {IN_POOL} AND f.status_group IN ('live', 'finished')
         WHERE p.predigol AND p.ended_at IS NULL AND NOT EXISTS (SELECT 1 FROM customer.pool_calls c WHERE c.fixture_id = f.id)
         ORDER BY f.kickoff_at, f.id LIMIT %s
    """, (limit,)).fetchall()
    return [(int(r[0]), r[1]) for r in rows]


def write_call(fixture_id: int, said: Score | None, *, known_at: datetime | None, at: datetime) -> None:
    """PrediGol's score of a match, once: whoever writes first is the one that counts."""
    with write_connection() as conn:
        conn.execute("INSERT INTO customer.pool_calls (fixture_id, home, away, known_at, created_at) VALUES (%s, %s, %s, %s, %s) ON CONFLICT DO NOTHING",
                     (fixture_id, *((None, None, None) if said is None else (said.home, said.away, known_at)), at))


def going(conn: psycopg.Connection[Any]) -> list[Pool]:
    """The groups that are neither over nor closed."""
    return [_pool(r) for r in _all(conn, f"SELECT {COLUMNS} FROM customer.pools p WHERE p.closed_at IS NULL AND p.ended_at IS NULL ORDER BY p.id")]


def end(pool_id: int, places: Mapping[int, int], *, at: datetime) -> None:
    """The last match of a group was played: it ends, with where each one ended, once."""
    with write_connection() as conn:
        if conn.execute("UPDATE customer.pools SET ended_at = %s WHERE id = %s AND ended_at IS NULL AND closed_at IS NULL", (at, pool_id)).rowcount != 1:
            return
        with conn.cursor() as cur:
            cur.executemany("UPDATE customer.pool_members SET place = %s WHERE id = %s AND pool_id = %s AND out_at IS NULL",
                            [(place, member, pool_id) for member, place in places.items() if member != PREDIGOL])


def round_over(pool_id: int, label: str, places: Mapping[int, int], *, at: datetime) -> None:
    """A round of a group was played whole: where each one who played it stands, for the messenger to tell them (UX-594). Once for each round."""
    with write_connection() as conn:
        if conn.execute("UPDATE customer.pools SET last_round = %s, last_round_at = %s WHERE id = %s AND last_round IS DISTINCT FROM %s AND ended_at IS NULL "
                        "AND closed_at IS NULL", (label, at, pool_id, label)).rowcount != 1:
            return
        conn.execute("UPDATE customer.pool_members SET last_place = NULL WHERE pool_id = %s AND last_place IS NOT NULL", (pool_id,))
        with conn.cursor() as cur:
            cur.executemany("UPDATE customer.pool_members SET last_place = %s WHERE id = %s AND pool_id = %s AND out_at IS NULL",
                            [(place, member, pool_id) for member, place in places.items() if member != PREDIGOL])


# ── the account ───────────────────────────────────────────────────────────────────────

def export_rows(conn: psycopg.Connection[Any], user_id: int) -> dict[str, list[dict[str, Any]]]:
    """Their groups and the scores they said, for the copy of their data. Of the others, nothing."""
    return {
        "groups": _all(conn, """
            SELECT p.name, c.name AS competition, p.tournament, p.round, p.owner_id IS NOT DISTINCT FROM m.user_id AS made_by_you, m.joined_at,
                   m.out_at AS put_out_at, m.place, p.closed_at, p.ended_at
              FROM customer.pool_members m JOIN customer.pools p ON p.id = m.pool_id
              JOIN core.competition_seasons s ON s.id = p.competition_season_id JOIN core.competitions c ON c.id = s.competition_id
             WHERE m.user_id = %s ORDER BY m.joined_at, m.id
        """, (user_id,)),
        "scores": _all(conn, """
            SELECT h.name AS home, a.name AS away, f.kickoff_at, g.home AS home_goals, g.away AS away_goals, g.created_at, g.updated_at
              FROM customer.score_guesses g JOIN core.fixtures f ON f.id = g.fixture_id
              JOIN core.teams h ON h.id = f.home_team_id JOIN core.teams a ON a.id = f.away_team_id
             WHERE g.user_id = %s ORDER BY f.kickoff_at, f.id
        """, (user_id,)),
    }


def _hand_over(conn: psycopg.Connection[Any], user_id: int, pool_id: int | None = None) -> None:
    """The groups of who is no longer in them: each to whoever has been in it the longest; the empty ones go."""
    conn.execute("""
        UPDATE customer.pools p SET owner_id = o.user_id
          FROM (SELECT DISTINCT ON (m.pool_id) m.pool_id, m.user_id FROM customer.pool_members m WHERE m.out_at IS NULL AND m.user_id <> %(u)s
                 ORDER BY m.pool_id, m.joined_at, m.id) o
         WHERE o.pool_id = p.id AND p.owner_id = %(u)s AND (%(pool)s::bigint IS NULL OR p.id = %(pool)s)
    """, {"u": user_id, "pool": pool_id})
    conn.execute("DELETE FROM customer.pools WHERE owner_id = %(u)s AND (%(pool)s::bigint IS NULL OR id = %(pool)s)", {"u": user_id, "pool": pool_id})


def forget(conn: psycopg.Connection[Any], user_id: int) -> None:
    """The account anonymised (A7): what it said and its places go, and its groups pass to who stays in them."""
    conn.execute("DELETE FROM customer.score_guesses WHERE user_id = %s", (user_id,))
    conn.execute("DELETE FROM customer.pool_members WHERE user_id = %s", (user_id,))
    _hand_over(conn, user_id)


__all__ = ["AHEAD", "IN_POOL", "MISSING_SQL", "MOST_IN", "MOST_MADE", "MOST_PEOPLE", "PREDIGOL", "Call", "Mine", "Missing", "Person", "Pool", "State",
           "by_code", "calls", "clean_name", "close", "end", "export_rows", "forget", "going", "join", "leave", "make", "members", "mine", "missing", "must_name", "names",
           "new_link", "of", "official", "open_official", "people", "put_out", "readers_name", "rename", "round_over", "said_by", "said_of", "say", "shows_address", "tallies", "without_call", "write_call"]
