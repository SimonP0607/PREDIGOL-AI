"""IA-514, on a database: the table of a season the provider gives none of - only while it gives none, only with a rulebook of that season."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import psycopg
import pytest

from fbi.api.services import center

pytestmark = pytest.mark.integration

WOMEN = json.loads((Path(__file__).parents[1] / "fixtures" / "competitions" / "ia514_no_provider_table.json").read_text(encoding="utf-8"))["leagues"]["712"]


@pytest.fixture(autouse=True)
def _no_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_API_CACHE", "0")


def number(row: Any) -> int:
    assert row is not None
    return int(row[0])


@pytest.fixture
def women(db: psycopg.Connection) -> tuple[int, dict[int, int]]:
    """Colombia's women's league of 2026 as production has it: its 158 matches, no table and 2025 without a match."""
    comp = number(db.execute(
        "INSERT INTO core.competitions (provider_league_id, name, country, type, entity_scope, competition_type, is_tracked) VALUES "
        "(712, 'Liga Femenina', 'Colombia', 'league', 'club', 'domestic_league', true) ON CONFLICT (provider_league_id) DO UPDATE SET "
        "name = EXCLUDED.name RETURNING id").fetchone())
    clubs = {int(k): number(db.execute(
        "INSERT INTO core.teams (provider_team_id, name) VALUES (%s, %s) ON CONFLICT (provider_team_id) DO UPDATE SET name = EXCLUDED.name "
        "RETURNING id", (int(k), v)).fetchone()) for k, v in WOMEN["clubs"].items()}
    cs = number(db.execute("INSERT INTO core.competition_seasons (competition_id, season, is_current) VALUES (%s, 2026, true) RETURNING id",
                           (comp,)).fetchone())
    for i, (fixture, round_, status, home, away, gh, ga, ph, pa) in enumerate(WOMEN["matches"]):
        fid = number(db.execute(
            "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, status_group, "
            "status_short, round) VALUES (%s, %s, %s, %s, now() - make_interval(hours => %s), 'finished', %s, %s) RETURNING id",
            (fixture, cs, clubs[home], clubs[away], 6000 - 24 * i, status, round_)).fetchone())
        db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, pen_home, pen_away) VALUES (%s, %s, %s, %s, %s)",
                   (fid, gh, ga, ph, pa))
    return comp, clubs


def test_the_season_has_its_tables_with_its_stages_and_says_who_made_them(db: psycopg.Connection, women: tuple[int, dict[int, int]]) -> None:
    comp, clubs = women
    data = center.competition_table(db, comp).data
    assert data is not None and data.computed and (data.season, data.seasons) == (2026, [2026])
    assert [(t.stage, t.label, len(t.rows)) for t in data.tables] == [
        ("Regular Season", "Regular Season", 16), ("Quadrangular", "Group A", 4), ("Quadrangular", "Group B", 4)]
    assert (data.tables[0].rows[0].team_id, data.tables[0].rows[0].points) == (clubs[15722], 39)
    assert {s.name: s.tables for s in data.stages} == {"Regular Season": 1, "Quadrangular": 2, "Semi-finals": 0, "Final": 0}
    assert len(data.rows) == 24


def test_the_provider_s_table_is_the_one_served_the_moment_there_is_one(db: psycopg.Connection, women: tuple[int, dict[int, int]]) -> None:
    comp, clubs = women
    cs = number(db.execute("SELECT id FROM core.competition_seasons WHERE competition_id = %s", (comp,)).fetchone())
    for rank, club in enumerate(sorted(clubs.values()), start=1):
        db.execute("INSERT INTO core.standings (competition_season_id, team_id, snapshot_at, rank, points, played, wins, draws, losses, goals_for, "
                   "goals_against, \"group\") VALUES (%s, %s, now(), %s, 10, 16, 3, 1, 12, 9, 20, 'Liga Femenina')",
                   (cs, club, rank))
    data = center.competition_table(db, comp).data
    assert data is not None and not data.computed and [t.label for t in data.tables] == ["Liga Femenina"]


def test_a_season_asked_with_no_match_or_no_rulebook_has_none(db: psycopg.Connection, women: tuple[int, dict[int, int]]) -> None:
    comp, _clubs = women
    assert center.competition_table(db, comp, season=2025).data is None
    db.execute("UPDATE core.competitions SET provider_league_id = 999712 WHERE id = %s", (comp,))
    assert center.competition_table(db, comp).data is None, "no rulebook: nothing is computed from an assumption"
