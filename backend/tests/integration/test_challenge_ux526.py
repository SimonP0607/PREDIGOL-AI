"""El reto del día (UX-526) through the API and a real database.

* A player is hidden once a day: at a club of the leagues most followed today, seen lately, with a story for the game, and not repeated.
* What is closed never leaves the server: neither the country, nor a club, nor who he is.
* Each miss opens a clue; the fifth ends the game; the same player twice costs nothing; another man of his name and country is him.
* A game goes on where it was left, and is the reader's alone; the export tells it and anonymising the account deletes it.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from fbi.api import cache
from fbi.api.app import create_app
from fbi.api.services import challenge_choice as choice
from fbi.auth import service, throttle
from fbi.auth.settings import reset as reset_session_settings
from fbi.core.clock import FrozenClock, SystemClock, set_clock
from fbi.core.config import reset_cache
from fbi.customer import challenge as store
from tests.integration.helpers import forget_memberships, forget_sign_in_failures, scalar
from tests.integration.signed_in import SAME_SITE

pytestmark = pytest.mark.integration

READER = "lectora.ux526@example.org"
OTHER = "otro.ux526@example.org"
PASSWORD = "Quiet-harbour-2026-long"  # gitleaks:allow - the password of the test accounts this module creates
AT = datetime(2026, 12, 28, 15, 0, tzinfo=UTC)
"""Ten in the morning in Colombia."""
FOLLOWED = (7_726_039, 7_726_239)
"""The leagues most followed, here: with numbers of their own, so that no other file's league is in the way."""
TODAY = date(2026, 12, 28)
URL, GUESS, NAMES = "/api/v1/me/challenge", "/api/v1/me/challenge/guess", "/api/v1/challenge/players"
CLUBS = {"Junior": 7_726_001, "Tolima": 7_726_002, "Genk": 7_726_003, "Porto": 7_726_004, "Arsenal": 7_726_005, "Everton": 7_726_006,
         "Porto B": 7_726_007, "Selección": 7_726_008}


def _wipe(conn: psycopg.Connection[Any]) -> None:
    conn.execute("DELETE FROM customer.challenge_plays")
    conn.execute("DELETE FROM customer.daily_challenges")


class World:
    """Two leagues, their clubs and a few men with their clubs."""

    def __init__(self, conn: psycopg.Connection[Any]) -> None:
        self.conn, self.men = conn, {}  # type: ignore[var-annotated]
        self.teams = {name: int(scalar(conn.execute(
            "INSERT INTO core.teams (provider_team_id, name, is_national, logo_url) VALUES (%s, %s, %s, %s) RETURNING id",
            (number, name, name == "Selección", f"https://img.example/{number}.png")))) for name, number in CLUBS.items()}
        for league, name, home, away in ((FOLLOWED[0], "Liga del reto", "Arsenal", "Everton"), (FOLLOWED[1], "Primera del reto", "Junior", "Tolima")):
            season = int(scalar(conn.execute(
                "INSERT INTO core.competition_seasons (competition_id, season, is_current) VALUES ((INSERT_ID), 2026, true) RETURNING id"
                .replace("(INSERT_ID)", str(scalar(conn.execute(
                    "INSERT INTO core.competitions (provider_league_id, name, type, entity_scope, competition_type, is_tracked) "
                    "VALUES (%s, %s, 'league', 'club', 'domestic_league', true) RETURNING id", (league, name))))))))
            for i, (h, a) in enumerate(((home, away), (away, home))):
                conn.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, "
                             "status_group, status_short) VALUES (%s, %s, %s, %s, %s, 'scheduled', 'NS')",
                             (7_726_500 + (league - 7_726_000) * 10 + i, season, self.teams[h], self.teams[a], AT + timedelta(days=5 + i)))

    def man(self, name: str, first: str | None, clubs: list[tuple[str, int]], *, country: str | None = "Colombia", seen: date = date(2026, 12, 20),
            matches: int = 30, born: str | None = "1997-01-13", left: bool = False) -> int:
        number = 7_726_100 + len(self.men)
        pid = int(scalar(self.conn.execute(
            "INSERT INTO core.players (provider_player_id, name, firstname, lastname, birth_date, nationality, position, photo_url) "
            "VALUES (%s, %s, %s, %s, %s, %s, 'Attacker', %s) RETURNING id",
            (number, name, first, first and "Díaz Marulanda", born, country, f"https://img.example/p{number}.png"))))
        for i, (club, year) in enumerate(clubs):
            last = i == len(clubs) - 1
            end = None if last and not left else date(clubs[i + 1][1] if not last else 2026, 7, 1)
            self.conn.execute("INSERT INTO core.player_spells (provider_player_id, ordinal, provider_team_id, team_name, valid_from, valid_to, source, "
                              "matches, last_evidence, version) VALUES (%s, %s, %s, %s, %s, %s, 'transfer', %s, %s, 'spells-v2')",
                              (number, i, CLUBS[club], club, date(year, 7, 1), end, matches, seen if last else date(year, 12, 1)))
        self.men[name] = pid
        return pid


@pytest.fixture(scope="module")
def database(migrated_database: str) -> Iterator[str]:
    mp = pytest.MonkeyPatch()
    mp.setenv("FBI_DATABASE_URL", migrated_database.replace("postgresql://", "postgresql+psycopg://"))
    mp.setenv("FBI_AUTH_MFA_ROLES", "")
    mp.setattr(choice, "LEAGUES", FOLLOWED)
    reset_cache()
    reset_session_settings()
    with psycopg.connect(migrated_database, autocommit=True) as conn:
        _wipe(conn)
        forget_memberships(conn)
        conn.execute("DELETE FROM auth.users WHERE email = ANY(%s)", ([READER, OTHER],))
    for email in (READER, OTHER):
        service.create_user_unattended(email=email, display_name=email.split("@")[0], role="USER", password=PASSWORD, language="es",
                                       timezone="Europe/Madrid")
    yield migrated_database
    with psycopg.connect(migrated_database, autocommit=True) as conn:  # the files after this one empty the accounts, and one asks for no index
        _wipe(conn)
        conn.execute("REFRESH MATERIALIZED VIEW core.search_entries WITH NO DATA")
    mp.undo()
    reset_cache()
    reset_session_settings()


@pytest.fixture(scope="module")
def world(database: str) -> dict[str, int]:
    """Only «L. Díaz» can be hidden; every other man lacks one thing."""
    with psycopg.connect(database, autocommit=True) as conn:
        w = World(conn)
        w.man("L. Díaz", "Luis Fernando", [("Junior", 2016), ("Genk", 2018), ("Porto", 2020), ("Porto B", 2021), ("Arsenal", 2022)])
        long_story = [("Junior", 2014), ("Tolima", 2016), ("Genk", 2018), ("Everton", 2020)]
        w.man("Vendido Pérez", None, long_story, left=True)
        w.man("Lejano Mora", None, [*long_story[:3], ("Porto", 2020)])  # a club of no league most followed
        w.man("Olvidado Ruiz", None, long_story, seen=date(2026, 6, 1))
        w.man("Suplente Gil", None, long_story, matches=2)
        w.man("Fiel Castro", None, [("Junior", 2012)])
        w.man("Anónimo Paz", None, long_story, country=None)
        w.man("Luis Díaz", None, [("Tolima", 2020)], born="2001-05-05")  # another man of his name and country
        w.man("Luis Díaz", None, [("Tolima", 2021)], born="1990-05-05", country="Chile")
        w.men["El otro"], w.men["El chileno"] = (int(r[0]) for r in conn.execute(
            "SELECT id FROM core.players WHERE name = 'Luis Díaz' ORDER BY nationality DESC").fetchall())
        conn.execute("REFRESH MATERIALIZED VIEW core.search_entries")
        return dict(w.men)


@pytest.fixture()
def fresh(database: str, world: dict[str, int]) -> Iterator[None]:
    throttle.reset_all()
    forget_sign_in_failures()
    choice._FAILED.clear()
    cache.clear()
    with psycopg.connect(database, autocommit=True) as conn:
        _wipe(conn)
    set_clock(FrozenClock(AT))
    yield
    set_clock(SystemClock())


def client(email: str = READER) -> TestClient:
    c = TestClient(create_app(), headers=SAME_SITE)
    r = c.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    return c


def read(c: TestClient) -> dict[str, Any]:
    r = c.get(URL)
    assert r.status_code == 200, r.text
    return dict(r.json()["data"])


def say(c: TestClient, player: int, day: date = TODAY) -> dict[str, Any]:
    r = c.post(GUESS, json={"day": day.isoformat(), "player_id": player})
    assert r.status_code == 200, r.text
    return dict(r.json()["data"])


def clubs(game: dict[str, Any]) -> list[tuple[int, str | None, str | None]]:
    return [(s["since"], s["club"] and s["club"]["name"], s["opens"]) for s in game["stops"]]


def test_the_day_begins_with_three_clues_and_says_nothing_else(database: str, world: dict[str, int], fresh: None) -> None:
    r = client().get(URL)
    game = r.json()["data"]
    assert (game["number"], game["day"], game["state"], game["tries"], game["tries_used"]) == (1, "2026-12-28", "open", 5, 0)
    assert game["next_at"].startswith("2026-12-29T05:00:00"), "Colombia's midnight, whatever the reader's time zone"
    assert (game["position"], game["age"], game["country"], game["answer"], game["missed"]) == ("Attacker", 29, None, None, [])
    assert clubs(game) == [(2016, "Junior", None), (2018, None, "miss"), (2020, None, "miss"), (2022, None, "last")]
    assert game["record"] == {"streak": 0, "played": 0, "solved": 0, "mean_tries": None}
    for secret in ("Díaz", "Luis", "Colombia", "Genk", "Porto", "Arsenal", str(CLUBS["Arsenal"]), "p7726100"):
        assert secret not in r.text, secret


def test_each_miss_opens_a_clue_and_the_right_one_ends_it(database: str, world: dict[str, int], fresh: None) -> None:
    c = client()
    first = say(c, world["Fiel Castro"])
    assert first["country"] == "Colombia" and [x[1] for x in clubs(first)] == ["Junior", None, None, None]
    assert first["missed"] == [{"id": world["Fiel Castro"], "name": "Fiel Castro"}] and first["answer"] is None
    assert say(c, world["Fiel Castro"]) == first, "the same player twice costs nothing"
    second = say(c, world["Suplente Gil"])
    assert [x[1] for x in clubs(second)] == ["Junior", "Genk", None, None] and second["stops"][1]["club"]["logo_url"].endswith("7726003.png")
    assert read(client()) == second, "it goes on where it was left"
    won = say(c, world["L. Díaz"])
    assert (won["state"], won["tries_used"], len(won["missed"])) == ("solved", 3, 2)
    assert won["answer"] == {"id": world["L. Díaz"], "name": "Luis Díaz", "country": "Colombia", "photo_url": "https://img.example/p7726100.png"}
    assert clubs(won) == [(2016, "Junior", None), (2018, "Genk", None), (2020, "Porto", None), (2022, "Arsenal", None)], "and no reserve side"
    assert won["record"] == {"streak": 1, "played": 1, "solved": 1, "mean_tries": 3.0}
    again = c.post(GUESS, json={"day": "2026-12-28", "player_id": world["Lejano Mora"]})
    assert again.status_code == 409 and again.json()["error"]["code"] == "challenge_finished"
    theirs = read(client(OTHER))
    assert theirs["state"] == "open" and theirs["record"]["played"] == 0, "another reader's game is theirs alone"


def test_the_fifth_miss_ends_it_and_says_who_he_was(database: str, world: dict[str, int], fresh: None) -> None:
    c = client()
    wrong = [world[n] for n in ("Fiel Castro", "Suplente Gil", "Lejano Mora", "Olvidado Ruiz", "El chileno")]
    fourth = [say(c, p) for p in wrong[:4]][-1]
    assert [x[1] for x in clubs(fourth)] == ["Junior", "Genk", "Porto", "Arsenal"] and fourth["state"] == "open" and fourth["answer"] is None
    lost = say(c, wrong[4])
    assert (lost["state"], lost["tries_used"], len(lost["missed"]), lost["answer"]["name"]) == ("lost", 5, 5, "Luis Díaz")
    assert lost["record"] == {"streak": 1, "played": 1, "solved": 0, "mean_tries": None}, "a day played is a day in a row"


def test_another_man_of_his_name_and_country_is_him(database: str, world: dict[str, int], fresh: None) -> None:
    won = say(client(), world["El otro"])
    assert won["state"] == "solved" and won["answer"]["id"] == world["L. Díaz"] and won["missed"] == []


def test_a_game_of_another_day_or_a_player_that_is_not_one(database: str, world: dict[str, int], fresh: None) -> None:
    c = client()
    read(c)
    late = c.post(GUESS, json={"day": "2026-12-27", "player_id": world["L. Díaz"]})
    assert late.status_code == 409 and late.json()["error"]["code"] == "challenge_over"
    nobody = c.post(GUESS, json={"day": "2026-12-28", "player_id": 987_654_321})
    assert nobody.status_code == 404 and nobody.json()["error"]["code"] == "player_not_found"
    assert read(c)["tries_used"] == 0
    assert TestClient(create_app(), headers=SAME_SITE).get(URL).status_code == 401


def test_he_is_not_repeated_within_a_year_and_a_day_without_one_says_so(database: str, world: dict[str, int], fresh: None) -> None:
    c = client()
    say(c, world["L. Díaz"])
    set_clock(FrozenClock(AT + timedelta(days=1)))
    r = c.get(URL).json()
    assert r["data"] is None and r["status"] == "empty", "nobody else can be hidden"
    with psycopg.connect(database, autocommit=True) as conn:
        conn.execute("DELETE FROM customer.challenge_plays")
        conn.execute("UPDATE customer.daily_challenges SET day = day - 400")
    choice._FAILED.clear()
    assert read(c)["state"] == "open", "a year later he can be again"


def test_the_player_of_a_day_is_written_once_and_the_histories_do_not_change_him(database: str, world: dict[str, int], fresh: None) -> None:
    c = client()
    before = say(c, world["Fiel Castro"])
    with psycopg.connect(database) as conn:
        conn.execute("UPDATE core.player_spells SET valid_from = valid_from - 365 WHERE provider_player_id = 7726100")
        conn.commit()
        store.hide(TODAY, world["Fiel Castro"], name="Fiel Castro", position="Attacker", born=TODAY, country="Colombia", stops=())
        assert read(c) == before
        conn.execute("UPDATE core.player_spells SET valid_from = valid_from + 365 WHERE provider_player_id = 7726100")
        conn.commit()


def test_the_next_days_are_chosen_ahead_one_a_turn(database: str, world: dict[str, int], fresh: None, monkeypatch: pytest.MonkeyPatch) -> None:
    with psycopg.connect(database) as conn:
        assert choice.ready(conn) == TODAY
        assert choice.ready(conn) is None, "nobody else can be hidden tomorrow"
        monkeypatch.setattr(choice, "UNUSED", timedelta(0))
        conn.rollback()
        conn.execute("SELECT 1")
        assert [choice.choose(conn, TODAY + timedelta(days=n)) for n in (1, 2)] == [True, True]
        conn.rollback()
        assert choice.ready(conn) is None, "they all have one"
        found = store.of_day(conn, TODAY + timedelta(days=2))
        assert found is not None and found.number == 3 and found.name == "Luis Díaz"


def test_the_players_to_say(database: str, world: dict[str, int], fresh: None) -> None:
    c = client()

    def told(q: str) -> list[dict[str, Any]]:
        r = c.get(NAMES, params={"q": q})
        assert r.status_code == 200, r.text
        return list(r.json()["data"])

    found = told("luis diaz")
    assert {(x["name"], x["country"], x["born"]) for x in found} >= {("Luis Díaz", "Colombia", 1997), ("Luis Díaz", "Colombia", 2001),
                                                                     ("Luis Díaz", "Chile", 1990)}
    assert "Fiel Castro" in {x["name"] for x in told("cas")} and "Fiel Castro" in {x["name"] for x in told("fiel cast")}
    assert "Olvidado Ruiz" in {x["name"] for x in told("olvidao")}, "one letter less"
    assert told("%%") == [] and told("zzzz") == []
    assert c.get(NAMES, params={"q": "a"}).status_code == 422
    assert set(found[0]) == {"id", "name", "country", "born"}


def test_the_export_tells_the_games_and_anonymising_the_account_deletes_them(database: str, world: dict[str, int], fresh: None) -> None:
    from fbi.customer import privacy

    c = client()
    say(c, world["Fiel Castro"])
    say(c, world["L. Díaz"])
    with psycopg.connect(database) as conn:
        user = int(scalar(conn.execute("SELECT id FROM auth.users WHERE email = %s", (READER,))))
        games = privacy.export(conn, user)["daily_challenge"]
        assert [(g["day"], g["solved"], g["tried"]) for g in games] == [("2026-12-28", True, ["Fiel Castro", "L. Díaz"])]
        store.forget(conn, user)
        assert scalar(conn.execute("SELECT count(*) FROM customer.challenge_plays WHERE user_id = %s", (user,))) == 0
        conn.rollback()
