"""Elo rankings one rating pool at a time: senior men, women, youth never play each other.

On 5 Oct 2026 the Rankings page put Barcelona W (2126) second, above Manchester City (2111): two numbers from walks
that never meet, ranked as if they could."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import psycopg

from fbi.api.services.rankings import rankings
from tests.integration.helpers import scalar

KO = datetime(2030, 2, 1, 15, 0, tzinfo=UTC)


def _team_with_rating(cur: psycopg.Cursor, run: int, comp_name: str, team: str, rating: float, n: int) -> None:
    cur.execute("INSERT INTO core.competitions (provider_league_id, name, type, entity_scope, competition_type) "
                "VALUES (%s, %s, 'league', 'club', 'domestic_league') RETURNING id", (970000 + n, comp_name))
    comp = scalar(cur)
    cur.execute("INSERT INTO core.competition_seasons (competition_id, season) VALUES (%s, 2030) RETURNING id", (comp,))
    season = scalar(cur)
    cur.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (%s, %s) RETURNING id", (980000 + n, team))
    home = scalar(cur)
    cur.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (%s, %s) RETURNING id",
                (990000 + n, f"{team} rival"))
    away = scalar(cur)
    cur.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, "
                "kickoff_at) VALUES (%s, %s, %s, %s, %s) RETURNING id", (960000 + n, season, home, away, KO))
    fixture = scalar(cur)
    cur.execute("INSERT INTO features.elo_ratings (elo_version, run_id, team_id, fixture_id, kickoff_at, rating_before, "
                "rating_after, expected_score, actual_score, k_factor, margin_multiplier, computed_at) "
                "VALUES ('elo-pool-test', %s, %s, %s, %s, %s, %s, 0.5, 1, 20, 1, '2030-02-02')",
                (run, home, fixture, KO, rating - 10, rating))


def test_each_pool_ranks_only_its_own_teams(migrated_database: str) -> None:
    with psycopg.connect(migrated_database) as conn:
        try:
            with conn.cursor() as cur:
                cur.execute("INSERT INTO raw.ingestion_runs (job_name, job_type, status, finished_at) "
                            "VALUES ('t', 'elo_refresh', 'completed', now()) RETURNING id")
                run = scalar(cur)
                _team_with_rating(cur, run, "Pool Test League", "Pool City", 2111, 1)
                _team_with_rating(cur, run, "Pool Test League Women", "Pool Barcelona W", 2126, 2)
                _team_with_rating(cur, run, "Friendlies Pool", "Pool Hungary U18", 1900, 3)
                _team_with_rating(cur, run, "Pool Test Cup", "Pool United W", 1700, 4)

            def names(pool: str) -> list[str]:
                body = rankings(conn, competition_id=None, limit=50, pool=pool).data
                assert body is not None and body.elo_version == "elo-pool-test"
                return [r.team for r in body.rows]

            assert names("men") == ["Pool City"], "a women's or a youth side is not ranked among senior men"
            assert names("women") == ["Pool Barcelona W", "Pool United W"], "by its league, or by its ' W' name"
            assert names("youth") == ["Pool Hungary U18"], "a U18 side in a friendly is still youth"
            assert names("all") == ["Pool Barcelona W", "Pool City", "Pool Hungary U18", "Pool United W"]
            assert names("bogus") == ["Pool City"], "an unknown pool falls back to senior men"
        finally:
            conn.rollback()


def _walk(cur: psycopg.Cursor, run: int, version: str, team: int, season: int, first: int, ratings: list[float], computed: str) -> None:
    """One team's walk: match after match, a week apart, each one leaving the rating given."""
    before = 1500.0
    for i, after in enumerate(ratings):
        cur.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (%s, %s) RETURNING id", (first + i, f"Walk rival {first + i}"))
        away = scalar(cur)
        kickoff = KO + timedelta(days=7 * i)
        cur.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, "
                    "kickoff_at) VALUES (%s, %s, %s, %s, %s) RETURNING id", (first + i, season, team, away, kickoff))
        cur.execute("INSERT INTO features.elo_ratings (elo_version, run_id, team_id, fixture_id, kickoff_at, rating_before, "
                    "rating_after, expected_score, actual_score, k_factor, margin_multiplier, computed_at) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, 0.5, 1, 20, 1, %s)",
                    (version, run, team, scalar(cur), kickoff, before, after, computed))
        before = after


def test_the_last_rating_of_the_newest_run_with_its_matches_and_its_last_five(migrated_database: str) -> None:
    """UX-378: the page reads the ranking off the index; it must say what reading the whole run said."""
    with psycopg.connect(migrated_database) as conn:
        try:
            with conn.cursor() as cur:
                cur.execute("INSERT INTO core.competitions (provider_league_id, name, type, entity_scope, competition_type) "
                            "VALUES (971001, 'Walk League', 'league', 'club', 'domestic_league') RETURNING id")
                comp = scalar(cur)
                cur.execute("INSERT INTO core.competition_seasons (competition_id, season) VALUES (%s, 2030) RETURNING id", (comp,))
                season = scalar(cur)
                team: dict[str, int] = {}
                for n, name in enumerate(("Walk A", "Walk B", "Walk C")):
                    cur.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (%s, %s) RETURNING id", (981001 + n, name))
                    team[name] = scalar(cur)
                runs = []
                for _ in range(2):
                    cur.execute("INSERT INTO raw.ingestion_runs (job_name, job_type, status, finished_at) "
                                "VALUES ('t', 'elo_refresh', 'completed', now()) RETURNING id")
                    runs.append(scalar(cur))
                newest, older = runs
                # The run computed last is the one shown, whatever its number and its version's name are.
                _walk(cur, older, "elo-walk-z", team["Walk A"], season, 991000, [1990.0], "2030-06-01")
                _walk(cur, newest, "elo-walk-a", team["Walk A"], season, 991100, [1510.0, 1520.0, 1515.0, 1530.0, 1540.0, 1560.0], "2030-06-02")
                _walk(cur, newest, "elo-walk-a", team["Walk B"], season, 991200, [1600.0, 1610.0, 1560.0], "2030-06-02")
                _walk(cur, newest, "elo-walk-a", team["Walk C"], season, 991300, [1490.0, 1480.0, 1470.0, 1460.0, 1450.0], "2030-06-02")

            body = rankings(conn, competition_id=None, limit=50, pool="men").data
            assert body is not None and (body.elo_version, body.run_id) == ("elo-walk-a", newest)
            said = [(r.rank, r.team, r.rating, r.matches, r.change_last5) for r in body.rows]
            assert said == [
                (1, "Walk A", 1560.0, 6, 50.0),  # 1560 now, 1510 before its fifth match back
                (2, "Walk B", 1560.0, 3, None),  # the same rating: the team known first goes first; three matches have no last five
                (3, "Walk C", 1450.0, 5, -50.0),
            ]
            assert body.rows[0].last_match_at == KO + timedelta(days=35) and body.rows[0].last_competition == "Walk League"
            assert [r.team for r in rankings(conn, competition_id=comp, limit=2, pool="men").data.rows] == ["Walk A", "Walk B"]  # type: ignore[union-attr]
            assert rankings(conn, competition_id=comp + 1, limit=2, pool="men").data.rows == []  # type: ignore[union-attr]
        finally:
            conn.rollback()
