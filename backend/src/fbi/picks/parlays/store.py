"""What is kept of the parlays of the readings (IA-726), in five tables of migration 0222.

``intel.parlay_pool`` is written over at each look of a match and deleted once it has started: what can be put in a parlay now. The other four only grow: the parlay as it was given, its
selections, and how it went, a row each time something of it is known. Nothing of after a match can slip into what was said before it.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from fbi.picks.ideas.prices import Key
from fbi.picks.parlays import pool, rules
from fbi.picks.parlays.pool import Match
from fbi.picks.parlays.rules import Arm, Kind

Conn = psycopg.Connection[Any]

KEEP_SQL: Final = """
INSERT INTO intel.parlay_pool (fixture_id, kickoff_at, at, content) VALUES (%(f)s, %(kickoff)s, %(at)s, %(content)s)
ON CONFLICT (fixture_id) DO UPDATE SET kickoff_at = EXCLUDED.kickoff_at, at = EXCLUDED.at, content = EXCLUDED.content WHERE intel.parlay_pool.at <= EXCLUDED.at
"""
FORGET_SQL: Final = "DELETE FROM intel.parlay_pool WHERE fixture_id = %(f)s"
STARTED_SQL: Final = "DELETE FROM intel.parlay_pool p USING core.fixtures f WHERE f.id = p.fixture_id AND (f.kickoff_at <= %(at)s OR f.status_group <> 'scheduled')"
POOL_SQL: Final = """
SELECT p.fixture_id, f.kickoff_at, p.at, p.content, cs.competition_id
  FROM intel.parlay_pool p JOIN core.fixtures f ON f.id = p.fixture_id JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
 WHERE f.status_group = 'scheduled' AND f.kickoff_at > %(from)s AND f.kickoff_at <= %(until)s AND p.at >= %(looked)s AND f.kickoff_at = p.kickoff_at
 ORDER BY f.kickoff_at, p.fixture_id
"""
"""A match whose hour was moved since it was looked at waits for its next look."""
OF_THE_DAY_SQL: Final = "SELECT count(*) FROM intel.given_parlays WHERE day = %(day)s AND version = %(v)s"
PICKS_SQL: Final = """
SELECT p.id, p.fixture_id, p.market_key, p.selection, p.line FROM intel.idea_picks p
  JOIN LATERAL (SELECT e.event FROM intel.idea_pick_events e WHERE e.pick_id = p.id ORDER BY e.at DESC, e.id DESC LIMIT 1) e ON true
 WHERE p.fixture_id = ANY(%(f)s) AND p.scope = 'pick' AND e.event IN ('publicado', 'confirmado')
"""
NAMES_SQL: Final = "SELECT id, name FROM market.bookmakers WHERE id = ANY(%(ids)s)"
GIVE_SQL: Final = """
INSERT INTO intel.given_parlays (day, kind, size, arm, version, known_at, first_kickoff_at, last_kickoff_at, bookmaker_id, odds, p_page, p_houses, units, content, code_version)
VALUES (%(day)s, %(kind)s, %(size)s, %(arm)s, %(v)s, %(at)s, %(first)s, %(last)s, %(house)s, %(odds)s, %(page)s, %(houses)s, %(units)s, %(content)s, %(code)s)
ON CONFLICT ON CONSTRAINT given_parlays_once DO NOTHING RETURNING id
"""
LEG_SQL: Final = """
INSERT INTO intel.given_parlay_legs (parlay_id, leg_no, fixture_id, kickoff_at, market_key, selection, line, odds, p_page, p_houses, houses, price_at, idea, idea_pick_id, content)
VALUES (%(parlay)s, %(no)s, %(f)s, %(kickoff)s, %(market)s, %(selection)s, %(line)s, %(odds)s, %(page)s, %(p_houses)s, %(houses)s, %(price_at)s, %(idea)s, %(pick)s, %(content)s)
"""


@dataclass(frozen=True, slots=True)
class GivenLeg:
    fixture_id: int
    kickoff_at: datetime
    market: str
    selection: str
    line: Decimal
    odds: Decimal
    page: float
    houses: float
    books: int
    price_at: datetime
    idea: str | None
    content: Mapping[str, Any]


@dataclass(frozen=True, slots=True)
class Given:
    """A parlay as it is given."""

    kind: Kind
    size: str
    arm: Arm
    house: int
    odds: Decimal
    page: float
    houses: float
    units: Decimal
    legs: tuple[GivenLeg, ...]
    content: Mapping[str, Any]


def keep(conn: Conn, m: Match) -> None:
    """What a match offers, over what it offered at the look before; nothing at all when nobody prices it."""
    if m.offers:
        conn.execute(KEEP_SQL, {"f": m.fixture_id, "kickoff": m.kickoff_at, "at": m.at, "content": Jsonb(pool.as_json(m))})
    else:
        conn.execute(FORGET_SQL, {"f": m.fixture_id})


def read_pool(conn: Conn, *, after: datetime, until: datetime, looked_since: datetime) -> list[Match]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(POOL_SQL, {"from": after, "until": until, "looked": looked_since})
        return [pool.of_json(int(r["fixture_id"]), r["kickoff_at"], r["at"], r["content"], competition_id=int(r["competition_id"])) for r in cur.fetchall()
                if r["content"]["v"] == rules.VERSION]


def any_of(conn: Conn, day: date) -> bool:
    row = conn.execute(OF_THE_DAY_SQL, {"day": day, "v": rules.VERSION}).fetchone()
    return row is not None and int(row[0]) > 0


def picks_of(conn: Conn, fixture_ids: Sequence[int]) -> dict[tuple[int, Key], int]:
    """The picks that stand of these matches, by their selection."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(PICKS_SQL, {"f": list(fixture_ids)})
        return {(int(r["fixture_id"]), (str(r["market_key"]), str(r["selection"]), Decimal(r["line"]))): int(r["id"]) for r in cur.fetchall()}


def names(conn: Conn, ids: Sequence[int]) -> dict[int, str]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(NAMES_SQL, {"ids": list(ids)})
        return {int(r["id"]): str(r["name"]) for r in cur.fetchall()}


def give(conn: Conn, g: Given, *, day: date, at: datetime, code_version: str) -> int | None:
    """Keeps a parlay as it is given; its id, or None when that day already had it."""
    kickoffs = [leg.kickoff_at for leg in g.legs]
    row = conn.execute(GIVE_SQL, {
        "day": day, "kind": g.kind, "size": g.size, "arm": g.arm, "v": rules.VERSION, "at": at, "first": min(kickoffs), "last": max(kickoffs), "house": g.house, "odds": g.odds,
        "page": round(g.page, 8), "houses": round(g.houses, 8), "units": g.units, "content": Jsonb(dict(g.content)), "code": code_version}).fetchone()
    if row is None:
        return None
    picks = picks_of(conn, sorted({leg.fixture_id for leg in g.legs}))
    for no, leg in enumerate(g.legs, start=1):
        conn.execute(LEG_SQL, {
            "parlay": row[0], "no": no, "f": leg.fixture_id, "kickoff": leg.kickoff_at, "market": leg.market, "selection": leg.selection, "line": leg.line, "odds": leg.odds,
            "page": round(leg.page, 6), "p_houses": round(leg.houses, 6), "houses": leg.books, "price_at": leg.price_at, "idea": leg.idea,
            "pick": picks.get((leg.fixture_id, (leg.market, leg.selection, leg.line))), "content": Jsonb(dict(leg.content))})
    return int(row[0])


__all__ = ["STARTED_SQL", "Given", "GivenLeg", "any_of", "give", "keep", "names", "picks_of", "read_pool"]
