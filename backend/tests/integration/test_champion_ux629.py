"""UX-629 on a database: who won the finals of December 2026 in Colombia, its league and its cup, as their pages tell it."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from fbi.api.app import create_app
from fbi.api.deps import get_db
from fbi.api.services import champion as svc
from fbi.competitions import builder
from tests.integration.signed_in import SAME_SITE, signed_in

pytestmark = pytest.mark.integration

FIXTURES = Path(__file__).parents[1] / "fixtures" / "competitions"
END = json.loads((FIXTURES / "ia508_colombia_2026_end.json").read_text(encoding="utf-8"))
CLUBS = {int(k): v for k, v in json.loads((FIXTURES / "239_primera_a_2024_2026.json").read_text(encoding="utf-8"))["teams"].items()}
SANTA_FE, BUCARAMANGA, ONCE_CALDAS, AMERICA = 1139, 1131, 1136, 1138
GROUP = {"FT": "finished", "AET": "finished", "PEN": "finished", "NS": "scheduled"}


@pytest.fixture(autouse=True)
def _no_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_API_CACHE", "0")


def one(db: psycopg.Connection, sql: str, *params: Any) -> int:
    row = db.execute(sql, params).fetchone()
    assert row is not None
    return int(row[0])


class Season:
    """The last rounds of a real season, a match every three days and the last one two days ago."""

    def __init__(self, db: psycopg.Connection, league: int, name: str, kind: str, type_: str, matches: list[list[Any]]) -> None:
        self.db, self.ended = db, datetime.now(UTC) - timedelta(days=2)
        self.comp = one(db, "INSERT INTO core.competitions (provider_league_id, name, country, type, entity_scope, competition_type, is_tracked) "
                        "VALUES (%s, %s, 'Colombia', %s, 'club', %s, true) ON CONFLICT (provider_league_id) DO UPDATE SET name = EXCLUDED.name, "
                        "competition_type = EXCLUDED.competition_type RETURNING id", league, name, type_, kind)
        self.clubs = {k: one(db, "INSERT INTO core.teams (provider_team_id, name) VALUES (%s, %s) ON CONFLICT (provider_team_id) DO UPDATE SET "
                             "name = EXCLUDED.name RETURNING id", k, CLUBS[k]) for k in {m[i] for m in matches for i in (4, 5)}}
        self.cs = self.season(2026)
        self.matches = {m[1]: self.add(m[1], m[2], m[3], m[4], m[5], tuple(m[6:10]), self.ended - timedelta(days=3 * (len(matches) - 1 - i)))
                        for i, m in enumerate(matches)}
        self.build()

    def season(self, year: int) -> int:
        return one(self.db, "INSERT INTO core.competition_seasons (competition_id, season, is_current) VALUES (%s, %s, %s) RETURNING id",
                   self.comp, year, year == 2026)

    def add(self, provider: int, round_: str, status: str, home: int, away: int, score: tuple[Any, ...] | None, at: datetime, *,
            cs: int | None = None) -> int:
        fid = one(self.db, "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, "
                  "status_group, status_short, round) VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
                  provider, cs or self.cs, self.clubs[home], self.clubs[away], at, GROUP[status], status, round_)
        if score is not None:
            self.db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, ft_goals_home, ft_goals_away, pen_home, "
                            "pen_away) VALUES (%s, %s, %s, %s, %s, %s, %s)", (fid, score[0], score[1], *score))
        return fid

    def build(self) -> None:
        builder.build_one(self.db, self.cs, now=datetime.now(UTC))

    def told(self) -> Any:
        return svc.champion(self.db, self.comp)


@pytest.fixture
def league(db: psycopg.Connection) -> Season:
    return Season(db, 239, "Primera A", "domestic_league", "league", END["primera_a"])


def test_the_champion_of_the_clausura_and_how_it_won_the_final(league: Season) -> None:
    told = league.told()
    assert told is not None
    assert (told.round, told.season, told.decided_by) == ("Clausura - Final", 2026, "penalties")
    assert (told.champion.id, told.champion.name) == (league.clubs[SANTA_FE], "Santa Fe")
    assert told.runner_up.id == league.clubs[BUCARAMANGA]
    assert (told.goals.champion, told.goals.runner_up) == (3, 3), "0-2 at home and 3-1 away"
    assert (told.shootout.champion, told.shootout.runner_up) == (4, 3)
    assert [(m.home.name, m.score.home, m.score.away, m.away.name) for m in told.matches] == [
        ("Santa Fe", 0, 2, "Bucaramanga"), ("Bucaramanga", 1, 3, "Santa Fe")], "in the order they were played"
    assert all(m.forecast is None for m in told.matches), "no forecast was made of them: none is said"
    assert told.next is None


def test_the_cup_has_its_champion_too(db: psycopg.Connection) -> None:
    cup = Season(db, 241, "Copa Colombia", "domestic_cup", "cup", END["copa"])
    told = cup.told()
    assert told is not None
    assert (told.round, told.champion.id, told.runner_up.id) == ("Final", cup.clubs[ONCE_CALDAS], cup.clubs[AMERICA])
    assert ((told.goals.champion, told.goals.runner_up), (told.shootout.champion, told.shootout.runner_up)) == ((1, 1), (4, 3))


def test_it_says_when_the_competition_comes_back_and_stops_once_it_is_played_again(league: Season) -> None:
    year = league.season(2027)
    first = datetime.now(UTC) + timedelta(days=15)
    new = [league.add(9_900_000 + i, "Apertura - 1", "NS", h, a, None, first + timedelta(hours=i), cs=year)
           for i, (h, a) in enumerate(((SANTA_FE, AMERICA), (BUCARAMANGA, 1128)))]
    told = league.told()
    assert told is not None and told.next is not None
    assert (told.next.round, told.next.matchday, told.next.matches) == ("Apertura - 1", 1, 2)

    league.db.execute("UPDATE core.fixtures SET status_group = 'live', status_short = '1H', kickoff_at = now() WHERE id = %s", (new[0],))
    assert league.told() is None, "the new tournament is what is worth telling"


def test_nothing_is_said_while_the_final_is_open_nor_when_its_winner_is_in_doubt(league: Season) -> None:
    league.db.execute("UPDATE core.ties t SET winner_check = 'contradicted' FROM core.fixtures f WHERE f.tie_id = t.id AND f.id = %s",
                      (league.matches[1655702],))
    assert league.told() is None, "its goals say one club and the provider's mark the other"

    league.db.execute("DELETE FROM core.fixture_results WHERE fixture_id = %s", (league.matches[1655702],))
    league.db.execute("UPDATE core.fixtures SET status_group = 'scheduled', status_short = 'NS', kickoff_at = now() + interval '1 day' "
                      "WHERE id = %s", (league.matches[1655702],))
    league.build()
    assert league.told() is None, "the second leg is still to be played, and no other final gives a title"


def test_the_route_answers_a_reader_and_null_where_there_is_no_final(db: psycopg.Connection, league: Season) -> None:
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    signed_in(app)
    client = TestClient(app, headers=SAME_SITE)
    answer = client.get(f"/api/v1/competitions/{league.comp}/champion")
    assert answer.status_code == 200
    assert answer.json()["data"]["champion"]["name"] == "Santa Fe"
    assert client.get("/api/v1/competitions/987654321/champion").json()["data"] is None
