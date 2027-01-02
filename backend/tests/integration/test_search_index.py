"""Migration 0145 and the search v2 (AD-I01/AD-I02; IA-078, IA-081): the two extensions, ``core.search_key``, the empty view
and its indexes - and nothing else; the three passes, the groups and the projection over a few fictitious names; the plan
uses the indexes; going back drops what was added. Run on a scratch database, the way production does (up to the revision under
0145, then 0145)."""

from __future__ import annotations

import os
import time
from collections.abc import Iterator
from typing import Any

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient

from fbi.api.contracts.intelligence.projection import leaks, to_public
from fbi.api.contracts.intelligence.search import SearchV2, SearchV2Private
from fbi.api.repositories import search_v2 as repo
from fbi.api.services import search_v2 as service
from tests.integration.conftest import ADMIN_URL, REPO_ROOT, _dsn
from tests.integration.signed_in import SAME_SITE, principal

pytestmark = pytest.mark.integration
SCRATCH = "fbi_test_m0145"


def _cfg() -> Config:
    cfg = Config(os.path.join(REPO_ROOT, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(REPO_ROOT, "migrations"))
    return cfg


def _parent() -> str:
    """The revision under 0145 (0141 today; whatever the merge re-chains it on)."""
    revision = ScriptDirectory.from_config(_cfg()).get_revision("0145")
    assert revision is not None and isinstance(revision.down_revision, str)
    return revision.down_revision


def _drop() -> None:
    with psycopg.connect(ADMIN_URL, autocommit=True) as admin:
        admin.execute("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = %s "
                      "AND pid <> pg_backend_pid()", (SCRATCH,))
        admin.execute(f'DROP DATABASE IF EXISTS "{SCRATCH}"')


def _shape(c: psycopg.Connection[Any]) -> list[tuple[Any, ...]]:
    return c.execute("SELECT table_schema, table_name, column_name, data_type, is_nullable, column_default "
                     "FROM information_schema.columns WHERE table_schema IN ('ai', 'core', 'market', 'models', 'picks', "
                     "'raw', 'customer') ORDER BY 1, 2, ordinal_position").fetchall()


def _seed(c: psycopg.Connection[Any]) -> dict[str, int]:
    def one(sql: str, *args: Any) -> int:
        row = c.execute(sql, args).fetchone()
        assert row
        return int(row[0])

    league = one("INSERT INTO core.competitions (provider_league_id, name, country, type, entity_scope, competition_type, "
                 "is_tracked) VALUES (9001, 'Liga Ficticia', 'Ejemplandia', 'league', 'club', 'domestic_league', true) "
                 "RETURNING id")
    season = one("INSERT INTO core.competition_seasons (competition_id, season) VALUES (%s, 2026) RETURNING id", league)
    venue = one("INSERT INTO core.venues (provider_venue_id, name, city, country) VALUES (9101, 'Estadio Nemesio Ejemplo', "
                "'Villaejemplo', 'Ejemplandia') RETURNING id")
    ids = {"league": league, "venue": venue}
    for key, (pid, name, national) in {"atletico": (9201, "Atlético Ejemplo", False),
                                       "deportivo": (9202, "Deportivo Ficticio", False),
                                       "national": (9203, "Ejemplandia", True)}.items():
        ids[key] = one("INSERT INTO core.teams (provider_team_id, name, country, is_national) VALUES (%s, %s, 'Ejemplandia', %s) "
                       "RETURNING id", pid, name, national)
    ids["fixture"] = one("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, "
                         "venue_id, kickoff_at) VALUES (9301, %s, %s, %s, %s, now() + interval '2 days') RETURNING id",
                         season, ids["atletico"], ids["deportivo"], venue)
    ids["player"] = one("INSERT INTO core.players (provider_player_id, name, firstname, lastname) VALUES "
                        "(9401, 'J. Rodríguez', 'Jaime David', 'Rodríguez Ficticio') RETURNING id")
    ids["cyrillic"] = one("INSERT INTO core.players (provider_player_id, name) VALUES (9402, 'Иван Примеров') RETURNING id")
    c.execute("INSERT INTO core.squad_members (team_id, provider_player_id, player_name, position, first_seen_at, "
              "last_seen_at, payload_hash) VALUES (%s, 9401, 'J. Rodríguez', 'Midfielder', now(), now(), 'h')",
              (ids["atletico"],))
    ids["coach"] = one("INSERT INTO core.coaches (provider_coach_id, name, firstname, lastname) VALUES "
                       "(9501, 'C. Entrenador', 'Carlo', 'Entrenador') RETURNING id")
    ids["referee"] = one("INSERT INTO core.referees (name, name_key, origin, version) VALUES ('Wilmar Árbitro', "
                         "'wilmar arbitro', 'manual', 'refid-v1') RETURNING id")
    return ids


@pytest.fixture(scope="module")
def scratch() -> Iterator[str]:
    previous = os.environ.get("FBI_DATABASE_URL")
    _drop()
    with psycopg.connect(ADMIN_URL, autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{SCRATCH}"')
    dsn = _dsn(SCRATCH)
    os.environ["FBI_DATABASE_URL"] = dsn.replace("postgresql://", "postgresql+psycopg://")
    try:
        command.upgrade(_cfg(), _parent())
        yield dsn
    finally:
        _drop()
        if previous is None:
            os.environ.pop("FBI_DATABASE_URL", None)
        else:
            os.environ["FBI_DATABASE_URL"] = previous


def _groups(answer: SearchV2Private) -> dict[str, list[str]]:
    return {name: [h.label for h in getattr(answer.groups, name).items]
            for name in type(answer.groups).model_fields}


def test_0145_builds_nothing_then_the_search_finds_by_three_passes_and_goes_back_clean(scratch: str) -> None:
    with psycopg.connect(scratch, autocommit=True) as c:
        ids = _seed(c)
        before = _shape(c)
    command.upgrade(_cfg(), "0145")
    with psycopg.connect(scratch) as c:
        assert _shape(c) == before, "not a column more or less in any table"
        exts: dict[str, str] = dict(c.execute("SELECT extname, extversion FROM pg_extension WHERE extname IN ('unaccent', 'pg_trgm')"
                              ).fetchall())
        assert set(exts) == {"unaccent", "pg_trgm"}
        assert c.execute("SELECT core.search_key('  Atlético-Ejemplo, F.C. '), core.search_key('Иван Примеров'), "
                         "core.search_key('...')").fetchone() == ("atletico ejemplo f c", "иван примеров", None)
        assert c.execute("SELECT provolatile FROM pg_proc WHERE proname = 'search_key'").fetchone() == ("i",)
        assert c.execute("SELECT relispopulated FROM pg_class WHERE relname = 'search_entries'").fetchone() == (False,), \
            "the migration builds nothing"
        indexes = {r[0] for r in c.execute("SELECT indexname FROM pg_indexes WHERE tablename = 'search_entries'")}
        assert indexes == {"search_entries_key", "search_entries_prefix", "search_entries_words", "search_entries_trgm"}

        empty = service.build(c, "Atlético")
        assert empty.freshness.stale and empty.freshness.stale_reason == "indice_sin_construir"
        assert empty.groups.teams.missing_reason == "no_entregado" and empty.groups.teams.expected_piece == "AD-I01"
        assert empty.groups.news.expected_piece == "AD-G01"
        c.rollback()

        c.execute("REFRESH MATERIALIZED VIEW core.search_entries")
        c.commit()
        c.execute("REFRESH MATERIALIZED VIEW CONCURRENTLY core.search_entries")
        c.commit()

        accents = service.build(c, "atletico")
        assert _groups(accents)["teams"] == ["Atlético Ejemplo"]
        assert accents.groups.teams.items[0].match == "prefijo"
        assert [f.id for f in accents.groups.fixtures.items] == [ids["fixture"]]
        assert accents.groups.fixtures.items[0].label == "Atlético Ejemplo v Deportivo Ficticio"
        assert accents.groups.players.missing_reason == "sin_resultados"
        assert accents.groups.news.missing_reason == "no_entregado"

        # IA-502: a name corrected since the refresh is shown as its page shows it, found by the one the index still has
        c.execute("UPDATE core.teams SET name = 'Atlético Corregido' WHERE name = 'Atlético Ejemplo'")
        renamed = service.build(c, "atletico ejemplo").groups.teams.items[0]
        assert (renamed.label, renamed.matched) == ("Atlético Corregido", "Atlético Ejemplo")
        c.rollback()

        # IA-506: a club the provider files under two ids is one hit, the one that plays, and its matches are those of both
        twin = c.execute("INSERT INTO core.teams (provider_team_id, name, country) VALUES (9204, 'Atletico Ejemplo', 'Ejemplandia') "
                         "RETURNING id").fetchone()
        assert twin
        abroad = c.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at) "
                           "SELECT 9302, competition_season_id, away_team_id, %s, now() - interval '500 days' FROM core.fixtures WHERE id = %s "
                           "RETURNING id", (twin[0], ids["fixture"])).fetchone()
        assert abroad
        c.execute("REFRESH MATERIALIZED VIEW core.search_entries")
        found = service.build(c, "atletico ejemplo").groups
        assert [h.id for h in found.teams.items] == [ids["atletico"]] and [f.id for f in found.fixtures.items] == [ids["fixture"], abroad[0]]
        c.rollback()

        words = service.build(c, "jai rod")
        assert words.groups.players.items[0].id == ids["player"]
        assert words.groups.players.items[0].match == "palabras"
        assert words.groups.players.items[0].matched == "Jaime David Rodríguez Ficticio"
        assert words.groups.players.items[0].sublabel == "Atlético Ejemplo", "a player shows his current team"

        typo = service.build(c, "deportvo ficticio")
        assert typo.groups.teams.items[0].label == "Deportivo Ficticio"
        assert typo.groups.teams.items[0].match == "trigramas"

        groups = _groups(service.build(c, "ejemplandia"))
        assert groups["national_teams"] == ["Ejemplandia"] and groups["teams"] == []
        assert _groups(service.build(c, "nemesio"))["venues"] == ["Estadio Nemesio Ejemplo"]
        assert _groups(service.build(c, "entrenador"))["coaches"] == ["C. Entrenador"]
        assert _groups(service.build(c, "wilmar arbitro"))["referees"] == ["Wilmar Árbitro"]
        assert _groups(service.build(c, "liga fict"))["competitions"] == ["Liga Ficticia"]
        assert _groups(service.build(c, "иван"))["players"] == ["Иван Примеров"]

        lost = service.build(c, "deportivx fictixio zzz")
        assert all(not getattr(lost.groups, g).items for g in ("teams", "players"))
        assert [s.text for s in lost.did_you_mean.items][:1] == ["Deportivo Ficticio"], "«¿Quisiste decir…?»"
        assert service.build(c, "atletico").did_you_mean.missing_reason == "sin_resultados"

        public = to_public(accents, SearchV2).model_dump(mode="json")
        assert "index" not in public and "score" not in public["groups"]["teams"]["items"][0]
        assert leaks(public, public_schema=SearchV2.model_json_schema(mode="serialization"),
                     private_schema=SearchV2Private.model_json_schema(mode="serialization")) == []

        # The plan reads the indexes, never the whole view (seqscan off so that a tiny table does not hide it).
        c.execute("SET enable_seqscan = off")
        plan = "\n".join(r[0] for r in c.execute("EXPLAIN " + repo.ENTITIES_SQL, repo.asked("atletico", 8, sheet=[(45, "Atlético Cup", True)])).fetchall())
        assert "search_entries_prefix" in plan and "search_entries_words" in plan and "search_entries_trgm" in plan
        assert "Seq Scan on search_entries" not in plan
        c.rollback()

    command.downgrade(_cfg(), _parent())
    with psycopg.connect(scratch, autocommit=True) as c:
        assert _shape(c) == before
        assert c.execute("SELECT count(*) FROM pg_class WHERE relname = 'search_entries'").fetchone() == (0,)
        assert c.execute("SELECT count(*) FROM pg_proc WHERE proname = 'search_key'").fetchone() == (0,)
        assert c.execute("SELECT count(*) FROM pg_extension WHERE extname IN ('unaccent', 'pg_trgm')").fetchone() == (0,)
    command.upgrade(_cfg(), "head")


COLUMNS = "kind, entity_id, label, sublabel, popularity, matched_name, name_key, alias_type, alias_rank"


def test_0198_a_refresh_writes_only_what_changed_and_a_short_query_reads_the_index_alone(scratch: str) -> None:
    """IA-530: ``indexed_at`` was in every row, so every night wrote again a million of them, in no order."""
    from scripts import search_index

    command.downgrade(_cfg(), "0197")
    with psycopg.connect(scratch, autocommit=True) as c:
        if c.execute("SELECT count(*) FROM core.teams WHERE provider_team_id = 9201").fetchone() == (0,):
            _seed(c)
        c.execute("DROP ROLE IF EXISTS search_reader_ia530")
        c.execute("CREATE ROLE search_reader_ia530")
        c.execute("GRANT SELECT ON core.search_entries TO search_reader_ia530")
        c.execute("REFRESH MATERIALIZED VIEW core.search_entries")
        before = c.execute(f"SELECT {COLUMNS} FROM core.search_entries ORDER BY 1, 2, 7").fetchall()
        old = c.execute("SELECT ctid, kind, entity_id, name_key FROM core.search_entries").fetchall()
        c.execute("REFRESH MATERIALIZED VIEW CONCURRENTLY core.search_entries")
        assert not set(old) & set(c.execute("SELECT ctid, kind, entity_id, name_key FROM core.search_entries").fetchall()), "every row was another one"
    command.upgrade(_cfg(), "0198")
    try:
        with psycopg.connect(scratch, autocommit=True) as c:
            assert before and c.execute(f"SELECT {COLUMNS} FROM core.search_entries ORDER BY 1, 2, 7").fetchall() == before, "the same rows"
            columns = [r[0] for r in c.execute("SELECT attname FROM pg_attribute WHERE attrelid = 'core.search_entries'::regclass AND attnum > 0 "
                                               "ORDER BY attnum")]
            assert columns == [*(x.strip() for x in COLUMNS.split(",")), "indexed_at"]
            assert c.execute("SELECT count(*) FROM core.search_entries WHERE indexed_at IS NOT NULL").fetchone() == (0,), "for the code of before"
            assert c.execute("SELECT has_table_privilege('search_reader_ia530', 'core.search_entries', 'SELECT')").fetchone() == (True,)
            assert {r[0] for r in c.execute("SELECT indexname FROM pg_indexes WHERE tablename = 'search_entries'")} == {
                "search_entries_key", "search_entries_prefix", "search_entries_words", "search_entries_trgm"}
            assert c.execute("SELECT count(*) FROM pg_class WHERE relname LIKE 'search_entries%%_next'").fetchone() == (0,)
            keys = [r[0] for r in c.execute("SELECT name_key FROM core.search_entries ORDER BY ctid")]
            assert keys == sorted(keys), "in the order of the names"

            # a night with one new name: one row more, and the others are where they were
            rows = set(c.execute("SELECT ctid, kind, entity_id, name_key FROM core.search_entries").fetchall())
            c.execute("INSERT INTO core.players (provider_player_id, name) VALUES (9499, 'Saturnino Nuevo')")
        with psycopg.connect(scratch) as c:
            assert search_index.refresh(c, apply=True, force=True) == 0
            now = set(c.execute("SELECT ctid, kind, entity_id, name_key FROM core.search_entries").fetchall())
            assert rows < now and {r[3] for r in now - rows} == {"saturnino nuevo"}
            state = repo.index_state(c)
            assert state is not None and state["populated"] and state["indexed_at"] is not None, "its ANALYZE is when"
            assert service.build(c, "sa").freshness.stale is False

            # two letters: from the index, without the table. A VACUUM marks a page only when no open snapshot of this database is older than
            # its rows, and an autovacuum's ANALYZE of another table holds one for a moment: it is asked again until it has marked them
            c.commit()
            c.autocommit = True
            for _ in range(40):
                if c.execute("SELECT relallvisible = relpages FROM pg_class WHERE oid = 'core.search_entries'::regclass").fetchone() == (True,):
                    break
                time.sleep(0.25)
                c.execute("VACUUM core.search_entries")
            c.autocommit = False
            c.execute("SET LOCAL enable_seqscan = off")
            c.execute("SET LOCAL enable_bitmapscan = off")
            plan = "\n".join(r[0] for r in c.execute("EXPLAIN (ANALYZE, COSTS OFF, TIMING OFF, SUMMARY OFF) " + repo.ENTITIES_SQL, repo.asked("sa", 8)).fetchall())
            assert "Index Only Scan using search_entries_prefix" in plan and "Heap Fetches: 0" in plan, plan
            assert _groups(service.build(c, "sa"))["players"] == ["Saturnino Nuevo"]
            c.rollback()
        command.downgrade(_cfg(), "0197")
        with psycopg.connect(scratch, autocommit=True) as c:
            assert c.execute("SELECT count(DISTINCT indexed_at), count(*) > 0 FROM core.search_entries").fetchone() == (1, True)
            assert c.execute("SELECT has_table_privilege('search_reader_ia530', 'core.search_entries', 'SELECT')").fetchone() == (True,)
    finally:
        command.upgrade(_cfg(), "head")
        with psycopg.connect(scratch, autocommit=True) as c:
            c.execute("DROP OWNED BY search_reader_ia530")
            c.execute("DROP ROLE search_reader_ia530")


def test_be166_the_refresh_measures_the_loads_the_names_come_from(scratch: str) -> None:
    """With two hundred thousand names and more the planner needs to know that there are eight loads in force, not one: nobody else tells it."""
    from scripts import search_index

    command.upgrade(_cfg(), "head")
    with psycopg.connect(scratch) as c:
        c.execute("DELETE FROM core.entity_id_loads")
        c.execute("INSERT INTO core.entity_id_loads (source, release, rules_version, loaded_by) SELECT 'core', 'sync-' || i, 'entid-v1', 'test' "
                  "FROM generate_series(1, 8) i")
        c.commit()

        def in_force() -> int:
            row = c.execute("EXPLAIN (FORMAT JSON) SELECT 1 FROM core.entity_id_loads WHERE status = 'active'").fetchone()
            assert row is not None
            return int(row[0][0]["Plan"]["Plan Rows"])

        assert in_force() < 8
        assert search_index.refresh(c, apply=False, force=True) == 0
        assert in_force() < 8, "a dry run touches nothing"
        assert search_index.refresh(c, apply=True, force=True) == 0
        assert in_force() == 8


def test_the_routes_answer_c10_public_and_private(scratch: str) -> None:
    from fbi.api.app import create_app
    from fbi.api.deps import get_db
    from fbi.api.security import optional_principal

    command.upgrade(_cfg(), "head")
    with psycopg.connect(scratch, autocommit=True) as c:
        if c.execute("SELECT count(*) FROM core.teams WHERE provider_team_id = 9201").fetchone() == (0,):
            _seed(c)
        c.execute("REFRESH MATERIALIZED VIEW core.search_entries")
    conn = psycopg.connect(scratch)
    app = create_app()
    app.dependency_overrides[optional_principal] = lambda: principal("SUPER_ADMIN")
    app.dependency_overrides[get_db] = lambda: conn
    try:
        with TestClient(app, headers=SAME_SITE) as client:
            public = client.get("/api/v1/search/v2", params={"q": "Atlético"})
            assert public.status_code == 200, public.text
            data = public.json()["data"]
            assert data["contract"] == "C-10" and data["projection"] == "public"
            assert data["groups"]["teams"]["items"][0]["label"] == "Atlético Ejemplo"
            assert "score" not in data["groups"]["teams"]["items"][0] and "index" not in data
            private = client.get("/api/v1/admin/search/v2", params={"q": "Atlético"})
            assert private.status_code == 200, private.text
            pdata = private.json()["data"]
            assert pdata["projection"] == "private" and pdata["index"]["built"] is True
            assert 0 < pdata["groups"]["teams"]["items"][0]["score"] <= 1
            assert client.get("/api/v1/search/v2", params={"q": "a"}).status_code == 422
            old = client.get("/api/v1/search", params={"q": "Atlético"})
            assert old.status_code == 200 and isinstance(old.json()["data"], list), "/search keeps its list"
    finally:
        conn.close()
