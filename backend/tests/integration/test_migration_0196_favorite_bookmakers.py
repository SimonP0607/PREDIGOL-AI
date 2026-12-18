"""Migration 0196 (a reader keeps the bookmakers they play at, «Mis casas», BE-132): ``customer.favorites`` widens, nothing else.

Deploying must change nothing the system already stores: 0196 touches ``customer.favorites`` alone; the league, team, player,
classic market and catalogue market rows keep working as they did. The table takes a ``bookmaker`` row (its own column and
``ref_id`` equal to it, nothing else), refuses a row that points at two things and the same house twice, and a house that
disappears takes the favourite with it. Going back is refused while a reader keeps a house, and once none does it puts the
older constraint back. Run on a scratch database at revision 0195, the way production does."""

from __future__ import annotations

import os
from typing import Any

import psycopg
import pytest
from alembic import command
from alembic.config import Config

from tests.integration.conftest import ADMIN_URL, REPO_ROOT, _dsn

pytestmark = pytest.mark.integration
SCRATCH = "fbi_test_m0196"


def _cfg() -> Config:
    cfg = Config(os.path.join(REPO_ROOT, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(REPO_ROOT, "migrations"))
    return cfg


def _drop() -> None:
    with psycopg.connect(ADMIN_URL, autocommit=True) as admin:
        admin.execute("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = %s "
                      "AND pid <> pg_backend_pid()", (SCRATCH,))
        admin.execute(f'DROP DATABASE IF EXISTS "{SCRATCH}"')


def _shape(c: psycopg.Connection[Any]) -> list[tuple[Any, ...]]:
    return c.execute("SELECT table_schema, table_name, column_name, data_type, is_nullable, column_default "
                     "FROM information_schema.columns WHERE table_schema IN ('ai', 'auth', 'core', 'market', 'models', "
                     "'intel', 'picks', 'raw', 'audit', 'customer') AND NOT (table_schema = 'customer' "
                     "AND table_name = 'favorites') ORDER BY 1, 2, ordinal_position").fetchall()


def _refused(c: psycopg.Connection[Any], sql: str, params: tuple[Any, ...] = ()) -> None:
    with pytest.raises(psycopg.errors.IntegrityError), c.transaction():
        c.execute(sql, params)


ROW = ("INSERT INTO customer.favorites (user_id, kind, ref_id, league_id, team_id, player_id, market_key, catalog_key, "
       "bookmaker_id) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)")


def test_0196_widens_the_favourites_and_goes_back_only_while_no_house_is_kept(migrated_database: str) -> None:
    previous = os.environ.get("FBI_DATABASE_URL")
    _drop()
    with psycopg.connect(ADMIN_URL, autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{SCRATCH}"')
    dsn = _dsn(SCRATCH)
    os.environ["FBI_DATABASE_URL"] = dsn.replace("postgresql://", "postgresql+psycopg://")
    try:
        command.upgrade(_cfg(), "0195")
        with psycopg.connect(dsn, autocommit=True) as c:
            before = _shape(c)
            user = c.execute("INSERT INTO auth.users (email, display_name, password_hash, role) VALUES "
                             "('fav196@test.local', 'Fav', '$argon2id$x', 'USER') RETURNING id").fetchone()
            comp = c.execute("INSERT INTO core.competitions (provider_league_id, name, type, entity_scope, "
                             "competition_type) VALUES (91196, 'L', 'league', 'club', 'domestic_league') "
                             "RETURNING id").fetchone()
            books = [c.execute("INSERT INTO market.bookmakers (provider_bookmaker_id, name) VALUES (%s, %s) RETURNING id",
                               (p, n)).fetchone() for p, n in ((919601, "Casa A"), (919602, "Casa B"))]
            assert user and comp and all(books)
            u, league = user[0], comp[0]
            a, b = (row[0] for row in books if row)
            # What a reader already follows at 0195 must survive the revision untouched.
            c.execute("INSERT INTO customer.favorites (user_id, kind, ref_id, league_id) VALUES (%s, 'league', %s, %s)",
                      (u, league, league))
            c.execute("INSERT INTO customer.favorites (user_id, kind, catalog_key) VALUES (%s, 'catalog', "
                      "'corners_over_under.FT.match')", (u,))
        command.upgrade(_cfg(), "0196")
        with psycopg.connect(dsn, autocommit=True) as c:
            assert _shape(c) == before, "not a column more or less in any other table"
            assert c.execute("SELECT kind, ref_id, catalog_key, bookmaker_id FROM customer.favorites ORDER BY kind"
                             ).fetchall() == [("catalog", None, "corners_over_under.FT.match", None),
                                              ("league", league, None, None)]
            c.execute(ROW, (u, "bookmaker", a, None, None, None, None, None, a))
            c.execute(ROW, (u, "bookmaker", b, None, None, None, None, None, b))
            _refused(c, ROW, (u, "bookmaker", a, None, None, None, None, None, a))  # the same house twice
            _refused(c, ROW, (u, "bookmaker", None, None, None, None, None, None, a))  # without its ref_id
            _refused(c, ROW, (u, "bookmaker", b, None, None, None, None, None, a))  # ref_id another house
            _refused(c, ROW, (u, "bookmaker", None, None, None, None, None, None, None))  # without its house
            _refused(c, ROW, (u, "bookmaker", league, league, None, None, None, None, league))  # a league too
            _refused(c, ROW, (u, "bookmaker", a, None, None, None, "OU", None, a))  # a market too
            _refused(c, ROW, (u, "league", league, league, None, None, None, None, a))  # a league with a house
            _refused(c, ROW, (u, "catalog", None, None, None, None, None, "goals_btts.FT.match", a))  # a key with one
            _refused(c, ROW, (u, "bookmaker", 999_999_999, None, None, None, None, None, 999_999_999))  # no such house
            other = c.execute("INSERT INTO auth.users (email, display_name, password_hash, role) VALUES "
                              "('fav196b@test.local', 'Fav B', '$argon2id$x', 'USER') RETURNING id").fetchone()
            assert other
            c.execute(ROW, (other[0], "bookmaker", a, None, None, None, None, None, a))  # another reader, the same house
            c.execute("DELETE FROM market.bookmakers WHERE id = %s", (b,))
            assert c.execute("SELECT count(*) FROM customer.favorites WHERE kind = 'bookmaker' AND bookmaker_id = %s",
                             (b,)).fetchone() == (0,), "a house that disappears takes the favourite with it"
        with pytest.raises(Exception, match="bookmakers"):
            command.downgrade(_cfg(), "0195")
        with psycopg.connect(dsn, autocommit=True) as c:
            assert c.execute("SELECT count(*) FROM customer.favorites WHERE user_id = %s", (u,)).fetchone() == (3,), (
                "the favourites are kept")
            c.execute("DELETE FROM customer.favorites WHERE kind = 'bookmaker'")
        command.downgrade(_cfg(), "0195")
        with psycopg.connect(dsn, autocommit=True) as c:
            assert c.execute("SELECT kind, ref_id, catalog_key FROM customer.favorites ORDER BY kind").fetchall() == [
                ("catalog", None, "corners_over_under.FT.match"), ("league", league, None)], "the others are still there"
            assert not c.execute("SELECT 1 FROM information_schema.columns WHERE table_schema = 'customer' "
                                 "AND table_name = 'favorites' AND column_name = 'bookmaker_id'").fetchall()
            _refused(c, "INSERT INTO customer.favorites (user_id, kind, ref_id) VALUES (%s, 'bookmaker', %s)", (u, a))
        command.upgrade(_cfg(), "head")
    finally:
        _drop()
        if previous is None:
            os.environ.pop("FBI_DATABASE_URL", None)
        else:
            os.environ["FBI_DATABASE_URL"] = previous
