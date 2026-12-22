"""IA-508, on a database: which season the page of a competition tells while the provider has opened the next one, and who won the cup that gives a
place. On 22-dec-2026 the provider had 2027 open in 23 competitions: the Libertadores had lost its scorers and Colombia was about to lose the
tables that decided its year.
"""

from __future__ import annotations

from typing import Any

import psycopg
import pytest

from fbi.api.services import center
from fbi.api.services import season_tables as svc
from fbi.competitions import rules as rl
from fbi.competitions import table_read as tr
from tests.integration.conftest import Seed


@pytest.fixture(autouse=True)
def _no_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_API_CACHE", "0")


def number(row: Any) -> int:
    assert row is not None
    return int(row[0])


def a_season(db: psycopg.Connection, competition: int, season: int, *, current: bool = True) -> int:
    return number(db.execute("INSERT INTO core.competition_seasons (competition_id, season, is_current) VALUES (%s, %s, %s) RETURNING id",
                             (competition, season, current)).fetchone())


def a_match(db: psycopg.Connection, cs: int, number_: int, home: int, away: int, *, status: str = "FT", score: tuple[int, int] | None = (1, 0),
            pens: tuple[int, int] | None = None, round_: str = "Regular Season - 1", days: int = 0) -> int:
    fixture = number(db.execute(
        "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, status_group, status_short, "
        "round) VALUES (%s, %s, %s, %s, now() + make_interval(days => %s), %s, %s, %s) RETURNING id",
        (number_, cs, home, away, days, "scheduled" if status == "NS" else "finished", status, round_)).fetchone())
    if status != "NS" and score is not None:
        db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, pen_home, pen_away) VALUES (%s, %s, %s, %s, %s)",
                   (fixture, *score, *(pens or (None, None))))
    return fixture


def a_goal(db: psycopg.Connection, seed: Seed, fixture: int) -> None:
    db.execute("INSERT INTO core.fixture_events (fixture_id, source, seq, minute, team_side, provider_player_id, player_name, event_type, detail, "
               "payload_hash, fetched_at) VALUES (%s, 'api-football', 0, 10, 'home', 9650, 'F. Montero', 'Goal', 'Normal Goal', %s, now())",
               (fixture, seed.payload_hash))


def test_the_leaders_are_the_last_season_s_until_the_new_one_has_a_match_played(db: psycopg.Connection, seed: Seed) -> None:
    db.execute("UPDATE core.competition_seasons SET is_current = false WHERE id = %s", (seed.season_id,))
    a_goal(db, seed, a_match(db, seed.season_id, 9201, seed.home_team_id, seed.away_team_id, days=-40))
    opened = a_season(db, seed.competition_id, 2026)
    a_match(db, opened, 9202, seed.home_team_id, seed.away_team_id, status="NS", days=40)

    data = center.competition_reference(db, seed.competition_id).data
    assert data is not None and data.season == 2026, "the page is of the season the provider has opened"
    assert [(x.kind, x.season, x.matches, x.rows[0].name) for x in data.leaders.data] == [("topscorers", 2025, 1, "F. Montero")]
    asked = center.competition_reference(db, seed.competition_id, season=2026).data
    assert asked is not None and asked.leaders.data == [], "a season asked by its number is told as it is"

    a_match(db, opened, 9203, seed.home_team_id, seed.away_team_id, score=(0, 0), days=-1)
    begun = center.competition_reference(db, seed.competition_id).data
    assert begun is not None and begun.leaders.data == [], "once it is being played, the last season's list is not its own"


def test_the_leaders_of_the_season_being_played_say_no_other_season(db: psycopg.Connection, seed: Seed) -> None:
    a_goal(db, seed, a_match(db, seed.season_id, 9204, seed.home_team_id, seed.away_team_id, days=-3))
    data = center.competition_reference(db, seed.competition_id).data
    assert data is not None and data.season == 2025 and [x.season for x in data.leaders.data] == [None]


def test_the_tables_are_of_the_newest_season_played(db: psycopg.Connection, seed: Seed) -> None:
    def newest() -> int:
        row = db.execute(svc.COMPETITION_SQL, {"c": seed.competition_id}).fetchone()
        assert row is not None
        return int(row[2])

    db.execute("DELETE FROM core.fixture_results WHERE fixture_id = %s", (seed.fixture_id,))
    db.execute("UPDATE core.fixtures SET status_group = 'scheduled', status_short = 'NS' WHERE competition_season_id = %s", (seed.season_id,))
    opened = a_season(db, seed.competition_id, 2026)
    assert newest() == 2025, "a season with no match on its calendar is not one to tell"
    a_match(db, opened, 9205, seed.home_team_id, seed.away_team_id, status="NS", days=40)
    assert newest() == 2026, "with none played, the newest with a calendar"
    a_match(db, seed.season_id, 9206, seed.home_team_id, seed.away_team_id, days=-40)
    assert newest() == 2025
    a_match(db, opened, 9207, seed.home_team_id, seed.away_team_id, days=-1)
    assert newest() == 2026


def test_the_cup_that_gives_a_place_is_won_on_its_own_calendar(db: psycopg.Connection, seed: Seed) -> None:
    cup = number(db.execute("INSERT INTO core.competitions (provider_league_id, name, type, entity_scope, competition_type) "
                            "VALUES (241, 'Copa Colombia', 'cup', 'club', 'domestic_cup') RETURNING id").fetchone())
    cs = a_season(db, cup, 2026)
    america, once = (number(db.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (%s, %s) RETURNING id", x).fetchone())
                     for x in ((1138, "America de Cali"), (1136, "Once Caldas")))
    liga = rl.rules_for(239, 2026)
    assert isinstance(liga, rl.Coded)
    a_match(db, cs, 9208, america, once, round_="Final", days=-7)
    second = a_match(db, cs, 9209, once, america, status="NS", round_="Final", days=1)
    assert tr.cup_winners(db, liga.rules, 2026) == {}
    db.execute("UPDATE core.fixtures SET status_group = 'finished', status_short = 'PEN' WHERE id = %s", (second,))
    db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, pen_home, pen_away) VALUES (%s, 1, 0, 4, 3)", (second,))
    assert tr.cup_winners(db, liga.rules, 2026) == {"Copa BetPlay DIMAYOR 2026": 1136}
