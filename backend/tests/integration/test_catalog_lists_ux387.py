"""UX-387 against a real database: the lists of competitions and of teams count what they counted, reading less."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.api.cache import clear as clear_cache
from fbi.api.services import catalog

pytestmark = pytest.mark.integration
AT = datetime(2034, 5, 1, 18, tzinfo=UTC)


class World:
    """Two competitions of a country, the first with two seasons, and four clubs; a third one without matches."""

    def __init__(self, db: psycopg.Connection[Any]) -> None:
        self.db, self.n = db, 987500
        self.league, self.cup, self.empty = (self.competition(987001 + i, name) for i, name in enumerate(("Liga Lista", "Copa Lista", "Vacía Lista")))
        old, now, cup = self.season(self.league, 2033, False), self.season(self.league, 2034, True), self.season(self.cup, 2034, True)
        self.a, self.b, self.c, self.d = (self.team(987201 + i, f"Lista {x}") for i, x in enumerate("ABCD"))
        self.match(old, self.a, self.d, 400)
        self.match(now, self.a, self.b, 9)
        self.match(now, self.b, self.a, 2)
        self.match(now, self.c, self.a, -5, played=False)
        self.match(cup, self.a, self.c, 4)
        clear_cache()

    def one(self, sql: str, args: tuple[Any, ...]) -> int:
        row = self.db.execute(sql, args).fetchone()
        assert row is not None
        return int(row[0])

    def competition(self, provider: int, name: str) -> int:
        return self.one("INSERT INTO core.competitions (provider_league_id, name, country, type, entity_scope, competition_type, is_tracked) "
                        "VALUES (%s, %s, 'Listalandia', 'league', 'club', 'domestic_league', false) RETURNING id", (provider, name))

    def season(self, competition: int, year: int, current: bool) -> int:
        return self.one("INSERT INTO core.competition_seasons (competition_id, season, is_current) VALUES (%s, %s, %s) RETURNING id", (competition, year, current))

    def team(self, provider: int, name: str) -> int:
        return self.one("INSERT INTO core.teams (provider_team_id, name) VALUES (%s, %s) RETURNING id", (provider, name))

    def match(self, season: int, home: int, away: int, days: int, played: bool = True) -> None:
        self.n += 1
        fixture = self.one("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, status_short, "
                           "status_group) VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id",
                           (self.n, season, home, away, AT - timedelta(days=days), *(("FT", "finished") if played else ("NS", "scheduled"))))
        if played:
            self.db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away) VALUES (%s, 1, 0)", (fixture,))


def test_the_competitions_with_their_seasons_matches_and_teams(db: psycopg.Connection[Any]) -> None:
    w = World(db)
    listed = catalog.list_competitions(db, tracked=None, q="listalandia", limit=50, offset=0)
    assert [(c.name, c.seasons, c.current_season, c.fixtures, c.teams) for c in listed.data] == [
        ("Copa Lista", 1, 2034, 1, 2), ("Liga Lista", 2, 2034, 4, 4), ("Vacía Lista", 0, None, 0, 0)], "the ones with matches first"
    page = catalog.list_competitions(db, tracked=None, q="Lista", limit=1, offset=1)
    assert ([c.name for c in page.data], page.meta.total, page.meta.count) == (["Liga Lista"], 3, 1), "a page is a slice of the list"
    assert catalog.list_competitions(db, tracked=True, q="Lista", limit=50, offset=0).data == []
    detail = catalog.competition_detail(db, w.league).data.competition
    assert (detail.fixtures, detail.teams, detail.seasons) == (4, 4, 2)


def test_each_competition_says_how_many_matches_it_has_today(db: psycopg.Connection[Any]) -> None:
    """UX-511: the list says what is on, by the product's day - 11 p. m. in Bogotá is today, one in the morning is tomorrow."""
    w = World(db)
    night = datetime.now(UTC).astimezone(catalog.DAY_TZ).replace(hour=23, minute=0, second=0, microsecond=0)
    season = w.season(w.empty, 2035, True)
    for at, group in ((night, "scheduled"), (night - timedelta(hours=22), "finished"), (night + timedelta(hours=2), "scheduled"),
                      (night - timedelta(hours=24), "finished"), (night - timedelta(hours=3), "postponed")):
        w.n += 1
        db.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, status_group) "
                   "VALUES (%s, %s, %s, %s, %s, %s)", (w.n, season, w.a, w.b, at, group))
    clear_cache()
    listed = {c.name: (c.today, c.priority_group) for c in catalog.list_competitions(db, tracked=None, q="Lista", limit=50, offset=0).data}
    assert listed == {"Vacía Lista": (2, 4), "Liga Lista": (0, 4), "Copa Lista": (0, 4)}, "the one of tomorrow and the one called off apart"
    assert catalog.competition_detail(db, w.empty).data.competition.today == 2


def test_the_teams_with_their_matches_and_their_results(db: psycopg.Connection[Any]) -> None:
    w = World(db)

    def rows(**asked: Any) -> list[tuple[str, int, int]]:
        found = catalog.list_teams(db, **{"q": None, "competition_id": None, "limit": 50, "offset": 0, **asked})
        return [(t.name, t.fixtures, t.results) for t in found.data]

    assert rows(q="lista") == [("Lista A", 5, 4), ("Lista B", 2, 2), ("Lista C", 2, 1), ("Lista D", 1, 1)], "home and away, the most played first"
    assert rows(q="Lista D") == [("Lista D", 1, 1)] and rows(q="lista", limit=1, offset=1) == [("Lista B", 2, 2)]
    assert rows(competition_id=w.league) == [("Lista A", 4, 3), ("Lista B", 2, 2), ("Lista C", 1, 0), ("Lista D", 1, 1)]
    assert rows(competition_id=w.cup, q="lista") == [("Lista A", 1, 1), ("Lista C", 1, 1)] and rows(competition_id=w.empty) == []
    assert catalog.team_detail(db, w.a).data.team.fixtures == 5
