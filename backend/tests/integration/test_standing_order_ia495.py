"""IA-494 and IA-495 against a real database: a reader's table, a team's place and a match's packet carry the places of the regulation where the
provider orders level clubs otherwise than the official table (Hungary, NB I: most wins first), and the morning watch reads the seasons, the
rulebooks and the calendar without writing."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.ai import competition_watch
from fbi.api.services import center
from fbi.competitions import standing_order as so
from tests.integration.conftest import Seed
from tests.integration.helpers import scalar
from tests.integration.test_competition_tables_asof import Season, packet

pytestmark = pytest.mark.integration

START = datetime(2026, 8, 1, 18, tzinfo=UTC)
WEEK = timedelta(days=7)
WINNER, DRAWER = 1, 2
"""Team 1 has 3 points with one win and the worse goal difference; team 2, 3 points with three draws. The provider puts 2 first; Hungary, 1."""


def hungary(db: psycopg.Connection[Any]) -> tuple[Season, int, datetime, datetime]:
    s = Season(db, 271, "NB I")
    played = [(1, 3, (1, 0)), (3, 1, (3, 0)), (4, 1, (2, 0)), (2, 5, (1, 1)), (5, 2, (0, 0)), (2, 6, (2, 2)), (4, 3, (1, 0)), (6, 5, (0, 0))]
    for i, (home, away, goals) in enumerate(played):
        s.match(f"Regular Season - {i // 3 + 1}", home, away, START + (i // 3) * WEEK, played=True, goals=goals)
    ko = START + 4 * WEEK
    fixture = s.match("Regular Season - 4", 1, 2, ko, played=False)
    at = START + 3 * WEEK
    # points, played, wins, draws, losses, goals for, goals against - as the provider orders them: by goal difference when level
    table = [(4, 6, 2, 2, 0, 0, 3, 0, "Champions League"), (3, 3, 3, 1, 0, 2, 3, 2, "Conference League"), (2, 3, 3, 0, 3, 0, 3, 3, None),
             (5, 3, 3, 0, 3, 0, 1, 1, None), (1, 3, 3, 1, 0, 2, 1, 5, None), (6, 2, 2, 0, 2, 0, 2, 2, "Relegation")]
    with db.cursor() as cur:
        for rank, (n, points, games, w, d, lost, gf, ga, words) in enumerate(table, start=1):
            cur.execute('INSERT INTO core.standings (competition_season_id, team_id, snapshot_at, rank, points, played, wins, draws, losses, '
                        'goals_for, goals_against, goals_diff, "group", description, home_played, home_wins, home_draws, home_losses, '
                        "home_goals_for, home_goals_against) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'NB I', %s, 0, 0, 0, 0, 0, 0)",
                        (s.cs, s.team[n], at, rank, points, games, w, d, lost, gf, ga, gf - ga, words))
    return s, fixture, ko, at


def test_the_table_of_a_reader_has_the_places_of_the_regulation(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    s, fixture, ko, _at = hungary(db)
    comp = int(scalar(db.execute("SELECT competition_id FROM core.competition_seasons WHERE id = %s", (s.cs,))))
    monkeypatch.delenv("FBI_COMPETITION_TABLES", raising=False)
    off = center.competition_table(db, comp, season=2026).data
    assert off is not None
    as_given = [(r.rank, r.team_id, r.description) for r in off.rows]
    assert [t for _r, t, _d in as_given] == [s.team[n] for n in (4, 3, 2, 5, 1, 6)], "the provider's table as it comes"

    monkeypatch.setenv("FBI_COMPETITION_TABLES", "1")
    on = center.competition_table(db, comp, season=2026).data
    assert on is not None
    assert [(r.rank, r.team_id) for r in on.rows] == [(i, s.team[n]) for i, n in enumerate((4, 3, 1, 2, 5, 6), start=1)], "more wins first"
    assert [r.description for r in on.rows] == [d for _r, _t, d in as_given], "the words stay on their places"
    points = {r.team_id: (r.points, r.played, r.goals_for, r.goals_against) for r in on.rows}
    assert points == {r.team_id: (r.points, r.played, r.goals_for, r.goals_against) for r in off.rows}, "the figures are the provider's"

    lines = packet(db, fixture, ko).content["standings"]
    assert (lines["home"]["rank"], lines["away"]["rank"]) == (3, 4), "the chronicle tells the official places"
    monkeypatch.delenv("FBI_COMPETITION_TABLES")
    lines = packet(db, fixture, ko).content["standings"]
    assert (lines["home"]["rank"], lines["away"]["rank"]) == (5, 3)


def test_a_table_whose_figures_are_not_the_results_is_served_as_it_comes(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    s, _fixture, _ko, at = hungary(db)
    monkeypatch.setenv("FBI_COMPETITION_TABLES", "1")
    assert so.places(db, s.cs, at, league=271, season=2026), "in order while the figures agree"
    db.execute("UPDATE core.standings SET goals_for = goals_for + 1 WHERE competition_season_id = %s AND team_id = %s", (s.cs, s.team[6]))
    assert so.places(db, s.cs, at, league=271, season=2026) == {}
    assert so.places(db, s.cs, at, league=39, season=2026) == {}, "a league whose provider order is the official one is never touched"


def test_the_morning_watch_reads_the_seasons_the_rulebooks_and_the_calendar(db: psycopg.Connection[Any], seed: Seed) -> None:
    s, _fixture, _ko, _at = hungary(db)
    db.execute("UPDATE core.competitions SET is_tracked = true, country = 'Hungary' WHERE provider_league_id = 271")
    now = START + 3 * WEEK + timedelta(hours=2)
    tables = competition_watch.table_items(db, at=now)
    assert [w.finding for w in tables if w.league_id == 271] == [], "Hungary's other order is known: not said every morning"
    db.execute("UPDATE core.standings SET points = points - 2 WHERE competition_season_id = %s AND team_id = %s", (s.cs, s.team[4]))
    docked = [w for w in competition_watch.table_items(db, at=now) if w.league_id == 271]
    assert [w.finding for w in docked] == ["points_differ"] and "Team 271-4: 4 puntos en el proveedor y 6" in docked[0].detail

    comp = scalar(db.execute("SELECT competition_id FROM core.competition_seasons WHERE id = %s", (s.cs,)))
    db.execute("INSERT INTO core.competition_seasons (competition_id, season, start_date, end_date) VALUES (%s, 2027, '2026-09-05', '2027-05-30')", (comp,))
    seasons = [w for w in competition_watch.season_items(db, at=now) if w.league_id == 271]
    assert [w.finding for w in seasons] == ["starts_soon"] and "temporada 2027, empieza el 05-09-2026; falta: reglamento" in seasons[0].detail

    left = s.match("Regular Season - 2", 5, 6, START + WEEK, played=False)
    db.execute("UPDATE core.fixtures SET status_short = 'ABD', status_group = 'cancelled' WHERE id = %s", (left,))
    s.match("Regular Season - 3", 6, 1, START + 2 * WEEK, played=False)  # the provider wrote it again, two weeks later
    s.match("Regular Season - 3", 6, 1, START + 6 * WEEK, played=False)
    open_ones = [w for w in competition_watch.result_items(db, at=START + WEEK + timedelta(days=5)) if w.league_id == 271]
    assert [w.finding for w in open_ones] == ["result_missing"] and "Team 271-5 - Team 271-6 del 08-08-2026 (abandonado)" in open_ones[0].detail
    assert [w for w in competition_watch.result_items(db, at=now + timedelta(days=1)) if "271-6 - Team 271-1" in w.detail] == []

    found = competition_watch.watch_items(db, at=datetime(2027, 1, 20, 6, tzinfo=UTC))
    assert found is not None and any(w.finding == "review_planned" for w in found), "the readings with a date of the repository's own calendar"
