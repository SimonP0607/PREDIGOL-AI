"""UX-392 over the real application: ``GET /competitions/{id}/format`` - the regulation of the season as codes, with the followed competitions
by PrediGol's own ids and the ones it does not follow by their name; null for a competition with neither sheet nor regulation; 404 for one
that does not exist; the season before while the new one has no regulation; and nothing for who has not signed in."""

from __future__ import annotations

from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from fbi.api.app import create_app
from fbi.api.cache import clear as clear_cache
from fbi.api.deps import get_db
from tests.integration.helpers import scalar
from tests.integration.signed_in import SAME_SITE, signed_in

pytestmark = pytest.mark.integration
ROUTE = "/api/v1/competitions/{c}/format"


def competition(db: psycopg.Connection[Any], league: int, name: str, country: str, *seasons: int, tracked: bool = True) -> int:
    with db.cursor() as cur:
        cur.execute("INSERT INTO core.competitions (provider_league_id, name, country, type, entity_scope, competition_type, is_tracked) "
                    "VALUES (%s, %s, %s, 'league', 'club', 'domestic_league', %s) RETURNING id", (league, name, country, tracked))
        found = scalar(cur)
        for s in seasons:
            cur.execute("INSERT INTO core.competition_seasons (competition_id, season, is_current) VALUES (%s, %s, %s)", (found, s, s == max(seasons)))
    return found


def client(db: psycopg.Connection[Any]) -> TestClient:
    clear_cache()
    app = signed_in(create_app(), "USER")
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app, headers=SAME_SITE)


def test_the_colombian_league_with_what_is_followed_and_what_is_not(db: psycopg.Connection[Any]) -> None:
    liga = competition(db, 239, "Primera A", "Colombia", 2025, 2026)
    second = competition(db, 240, "Primera B", "Colombia", 2026)
    libertadores = competition(db, 13, "CONMEBOL Libertadores", "World", 2026)
    competition(db, 11, "CONMEBOL Sudamericana", "World", 2026, tracked=False)
    answer = client(db).get(ROUTE.format(c=liga))
    assert answer.status_code == 200, answer.text
    body = answer.json()
    data = body["data"]
    assert body["status"] == "ok" and data["version"] == "competition-format-v1" and data["competition_id"] == liga
    assert (data["season"], data["current_season"], data["organiser"]) == (2026, 2026, "DIMAYOR")
    first = data["tournaments"][0]["steps"][0]
    assert first["kind"] == "league" and first["rounds"] == ["Apertura"] and first["teams"] == 20
    assert [(p["kind"], p["first"], p["last"], p["enters"]) for p in first["places"]] == [("next_phase", 1, 8, "Quarter-finals")]
    links = {(x["via"], x["competition"]["name"]): x["competition"]["id"] for x in data["links"]}
    assert links[("relegation", "Primera B")] == second and links[("qualification", "CONMEBOL Libertadores")] == libertadores
    assert links[("qualification", "Copa Sudamericana")] is None  # not followed: the name its sheet gives, without a link
    spots = data["tables"][0]["spots"][0]
    assert spots["to"] == {"id": libertadores, "name": "CONMEBOL Libertadores", "country": "World"}
    assert data["source"]["url"].startswith("https://") and data["source"]["read_on"] and data["text"] is None


def test_a_season_opened_before_its_regulation_is_read_shows_the_one_before(db: psycopg.Connection[Any]) -> None:
    liga = competition(db, 239, "Primera A", "Colombia", 2026, 2027)
    data = client(db).get(ROUTE.format(c=liga)).json()["data"]
    assert (data["season"], data["current_season"]) == (2026, 2027) and all(c["season"] >= 2026 for c in data["changes"])


def test_a_competition_nobody_read_about_and_one_that_does_not_exist(db: psycopg.Connection[Any]) -> None:
    other = competition(db, 987_654, "Una liga", "Colombia", 2026)
    answer = client(db).get(ROUTE.format(c=other))
    assert answer.status_code == 200 and answer.json()["data"] is None
    assert client(db).get(ROUTE.format(c=999_999_999)).status_code == 404


def test_it_is_for_who_has_signed_in(db: psycopg.Connection[Any]) -> None:
    clear_cache()
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    assert TestClient(app, headers=SAME_SITE).get(ROUTE.format(c=1)).status_code == 401


def test_the_days_of_each_phase_are_the_ones_of_its_matches_and_the_sheet_gives_its_names(db: psycopg.Connection[Any]) -> None:
    liga = competition(db, 239, "Primera A", "Colombia", 2026)
    matches = [("Apertura - 1", "2026-01-24T20:00:00+00:00", "finished"), ("Apertura - 19", "2026-05-17T20:00:00+00:00", "finished"),
               ("Apertura - 19", "2026-05-30T01:00:00+00:00", "cancelled"), ("Clausura - 1", "2026-07-11T20:00:00+00:00", "finished")]
    with db.cursor() as cur:
        cur.execute("SELECT id FROM core.competition_seasons WHERE competition_id = %s AND season = 2026", (liga,))
        season = scalar(cur)
        clubs = []
        for n in (1, 2):
            cur.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (%s, %s) RETURNING id", (990_000 + n, f"Club {n}"))
            clubs.append(scalar(cur))
        for n, (label, kickoff, status) in enumerate(matches):
            cur.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, round, "
                        "status_group) VALUES (%s, %s, %s, %s, %s, %s, %s)", (880_000 + n, season, *clubs, kickoff, label, status))
    data = client(db).get(ROUTE.format(c=liga)).json()["data"]
    (apertura, quarters, *_), (clausura, *_) = (t["steps"] for t in data["tournaments"])
    assert (apertura["first"], apertura["last"], apertura["now"]) == ("2026-01-24T20:00:00Z", "2026-05-17T20:00:00Z", False)  # not the cancelled one
    assert clausura["first"] == clausura["last"] == "2026-07-11T20:00:00Z" and quarters["first"] is None and not quarters["now"]
    assert data["official"] == "Categoría Primera A" and "Liga BetPlay" in data["aka"] and "Primera A" not in data["aka"]
    assert (data["confederation"], data["division"], data["reserves"]) == ("CONMEBOL", 1, "barred")
    average = data["tables"][1]
    assert (average["per_match"], average["adds"], average["ties_over"]) == (True, "first", "season") and len(average["clubs"]) == 3
    assert data["documents"] and all(d["url"] != data["source"]["url"] for d in data["documents"])


def test_the_final_at_one_ground_says_where(db: psycopg.Connection[Any]) -> None:
    champions = competition(db, 2, "UEFA Champions League", "World", 2026)
    with db.cursor() as cur:
        cur.execute("SELECT id FROM core.competition_seasons WHERE competition_id = %s AND season = 2026", (champions,))
        season = scalar(cur)
        clubs = []
        for n in (1, 2):
            cur.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (%s, %s) RETURNING id", (991_000 + n, f"Club {n}"))
            clubs.append(scalar(cur))
        for n, (label, kickoff, ground) in enumerate([("Semi-finals", "2027-04-27T19:00:00+00:00", "Allianz Arena"),
                                                      ("Final", "2027-06-05T19:00:00+00:00", "Puskás Aréna")]):
            cur.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, round, "
                        "status_group, venue_name, venue_city) VALUES (%s, %s, %s, %s, %s, %s, 'scheduled', %s, 'Budapest')",
                        (881_000 + n, season, *clubs, kickoff, label, ground))
    steps = client(db).get(ROUTE.format(c=champions)).json()["data"]["tournaments"][0]["steps"]
    assert steps[-1]["venue"] == {"name": "Puskás Aréna", "city": "Budapest"} and steps[-1]["first"] == "2027-06-05T19:00:00Z"
    assert all(s["venue"] is None for s in steps[:-1])  # a tie of two matches has no ground of its own
