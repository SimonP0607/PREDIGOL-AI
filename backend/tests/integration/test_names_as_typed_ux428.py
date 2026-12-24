"""UX-428 against a real database: a name is found as a person types it, with or without its accents, dots and capitals."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import psycopg
import pytest

from fbi.api.cache import clear as clear_cache
from fbi.api.repositories import fetch_value
from fbi.api.repositories.names import begins, holds
from fbi.api.services import catalog, search

pytestmark = pytest.mark.integration

CLUBS = ("Atlético Ñandú", "Boyacá Chiquilín", "F.C. San Póvora", "Beşikkale", "Bröndbø IF", "Łódzki 1908", "Llano 50% Más")


@pytest.fixture
def clubs(db: psycopg.Connection[Any]) -> dict[str, int]:
    """The clubs, a cup with an accent of a country with one, and a match of the first two."""
    def one(sql: str, *args: Any) -> int:
        row = db.execute(sql, args).fetchone()
        assert row is not None
        return int(row[0])

    ids = {name: one("INSERT INTO core.teams (provider_team_id, name, country) VALUES (%s, %s, 'Nubilandia') RETURNING id", 988100 + i, name)
           for i, name in enumerate(CLUBS)}
    cup = one("INSERT INTO core.competitions (provider_league_id, name, country, type, entity_scope, competition_type, is_tracked) "
              "VALUES (988001, 'Copa Ángel Nubífero', 'Nubilandia Única', 'cup', 'club', 'domestic_cup', false) RETURNING id")
    season = one("INSERT INTO core.competition_seasons (competition_id, season) VALUES (%s, 2034) RETURNING id", cup)
    one("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at) "
        "VALUES (988500, %s, %s, %s, %s) RETURNING id", season, ids["Atlético Ñandú"], ids["Boyacá Chiquilín"], datetime(2034, 5, 1, 18, tzinfo=UTC))
    clear_cache()
    return ids


@pytest.mark.parametrize(("typed", "found"), [
    ("atletico nandu", "Atlético Ñandú"), ("ATLÉTICO ÑAN", "Atlético Ñandú"), ("boyaca chiq", "Boyacá Chiquilín"), ("Boyacá", "Boyacá Chiquilín"),
    ("fc san povora", None), ("san povora", "F.C. San Póvora"), ("f c san", "F.C. San Póvora"), ("besikk", "Beşikkale"), ("brondbo", "Bröndbø IF"),
    ("lodzki", "Łódzki 1908"), ("  llano  50 ", "Llano 50% Más"), ("%", None), ("_", None), ("\\", None), ("ñ%ú", None)])
def test_a_club_is_found_as_it_is_typed(db: psycopg.Connection[Any], clubs: dict[str, int], typed: str, found: str | None) -> None:
    listed = {t.name for t in catalog.list_teams(db, q=typed, competition_id=None, limit=100, offset=0).data} & set(CLUBS)
    assert listed == ({found} if found else set())


def test_a_competition_is_found_by_its_name_and_by_its_country(db: psycopg.Connection[Any], clubs: dict[str, int]) -> None:
    for typed in ("copa angel", "Ángel nubi", "nubilandia unica", "ÚNICA"):
        assert [c.name for c in catalog.list_competitions(db, tracked=None, q=typed, limit=50, offset=0).data] == ["Copa Ángel Nubífero"], typed
    assert catalog.list_competitions(db, tracked=True, q="copa angel", limit=50, offset=0).data == []


def test_the_search_of_the_console_answers_the_same(db: psycopg.Connection[Any], clubs: dict[str, int]) -> None:
    got = search.search(db, "atletico nandu", 8).data
    assert [(h.type, h.label) for h in got] == [("team", "Atlético Ñandú"), ("fixture", "Atlético Ñandú v Boyacá Chiquilín")]
    assert [(h.type, h.label, h.sublabel) for h in search.search(db, "angel nubi", 8).data] == [("competition", "Copa Ángel Nubífero", "Nubilandia Única")]
    assert search.search(db, "%%", 8).data == [], "no wildcard of a search"


def test_a_list_is_planned_for_what_was_asked(db: psycopg.Connection[Any], clubs: dict[str, int]) -> None:
    """The whole list after several searches on the same connection: planned once for every value, it ran out of its 10 s with 245,000 matches."""
    for typed in ("atletico", "boyaca", "san povora", "besikk", "brondbo", "lodzki", "llano"):
        catalog.list_teams(db, q=typed, competition_id=None, limit=5, offset=0)
        catalog.list_competitions(db, tracked=None, q=typed, limit=5, offset=0)
    kept = [str(r[0]) for r in db.execute("SELECT statement FROM pg_prepared_statements").fetchall()]
    assert not [s for s in kept if "found AS MATERIALIZED" in s or "listed AS MATERIALIZED" in s]


def test_the_text_is_folded_once(db: psycopg.Connection[Any]) -> None:
    """The person's text in a subquery of its own: an InitPlan, run once whatever the number of names."""
    plan = "\n".join(r[0] for r in db.execute(f"EXPLAIN SELECT t.id FROM core.teams t WHERE {holds('t.name')}", {"q": "nandu"}).fetchall())
    assert "InitPlan" in plan, plan
    for name, typed, begun in (("Atlético Ñandú", "atletico", True), ("Atlético Ñandú", "nandu", False)):
        assert fetch_value(db, f"SELECT {begins('%(name)s::text')} AS ok", {"name": name, "q": typed}) is begun
