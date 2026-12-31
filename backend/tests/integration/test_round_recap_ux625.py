"""UX-625 on a database: the last match day of a real season, Colombia's women's league of 2026, as its page tells it."""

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
from fbi.api.services import center
from fbi.api.services import round_recap as svc
from tests.integration.signed_in import SAME_SITE, signed_in

from .conftest import Seed

pytestmark = pytest.mark.integration

WOMEN = json.loads((Path(__file__).parents[1] / "fixtures" / "competitions" / "ia514_no_provider_table.json").read_text(encoding="utf-8"))["leagues"]["712"]
LAST = 16


@pytest.fixture(autouse=True)
def _no_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_API_CACHE", "0")
    monkeypatch.setenv("FBI_PROFILES", "1")


def number(row: Any) -> int:
    assert row is not None
    return int(row[0])


@pytest.fixture
def league(db: psycopg.Connection) -> tuple[int, dict[int, int]]:
    """Its sixteen match days played, a week apart and the last two days ago; the groups for the title, next week."""
    comp = number(db.execute(
        "INSERT INTO core.competitions (provider_league_id, name, country, type, entity_scope, competition_type, is_tracked) VALUES "
        "(712, 'Liga Femenina', 'Colombia', 'league', 'club', 'domestic_league', true) ON CONFLICT (provider_league_id) DO UPDATE SET "
        "name = EXCLUDED.name RETURNING id").fetchone())
    clubs = {int(k): number(db.execute(
        "INSERT INTO core.teams (provider_team_id, name) VALUES (%s, %s) ON CONFLICT (provider_team_id) DO UPDATE SET name = EXCLUDED.name "
        "RETURNING id", (int(k), v)).fetchone()) for k, v in WOMEN["clubs"].items()}
    cs = number(db.execute("INSERT INTO core.competition_seasons (competition_id, season, is_current) VALUES (%s, 2026, true) RETURNING id",
                           (comp,)).fetchone())
    ended = datetime.now(UTC) - timedelta(days=2)
    for fixture, round_, _status, home, away, gh, ga, _ph, _pa in WOMEN["matches"]:
        stage, _, n = round_.rpartition(" - ")
        if stage not in ("Regular Season", "Promotion Group"):
            continue
        played = stage == "Regular Season"
        at = ended - timedelta(days=7 * (LAST - int(n))) if played else ended + timedelta(days=7 * int(n))
        fid = number(db.execute(
            "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, status_group, "
            "status_short, round) VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
            (fixture, cs, clubs[home], clubs[away], at, "finished" if played else "scheduled", "FT" if played else "NS", round_)).fetchone())
        if played:
            db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away) VALUES (%s, %s, %s)", (fid, gh, ga))
    return comp, clubs


def places(db: psycopg.Connection, comp: int) -> dict[int, int]:
    data = center.competition_table(db, comp).data
    assert data is not None
    return {r.team_id: r.rank for t in data.tables if t.stage == "Regular Season" for r in t.rows}


def take_back(db: psycopg.Connection, comp: int, label: str) -> None:
    db.execute("DELETE FROM core.fixture_results r USING core.fixtures f JOIN core.competition_seasons cs ON cs.id = f.competition_season_id "
               "WHERE r.fixture_id = f.id AND cs.competition_id = %s AND f.round = %s", (comp, label))
    db.execute("UPDATE core.fixtures f SET status_group = 'scheduled', status_short = 'NS', kickoff_at = now() + interval '1 day' "
               "FROM core.competition_seasons cs WHERE cs.id = f.competition_season_id AND cs.competition_id = %s AND f.round = %s", (comp, label))


def test_the_last_match_day_with_its_results_who_moved_and_who_leads(db: psycopg.Connection, league: tuple[int, dict[int, int]]) -> None:
    comp, clubs = league
    told = svc.recap(db, comp)
    assert told is not None
    assert (told.round, told.matchday, told.season, told.moved, len(told.matches)) == ("Regular Season - 16", 16, 2026, 0, 8)
    real = {(clubs[h], clubs[a]): (gh, ga) for _f, r, _s, h, a, gh, ga, _ph, _pa in WOMEN["matches"] if r == "Regular Season - 16"}
    assert {(m.home.id, m.away.id): (m.score.home, m.score.away) for m in told.matches} == real
    assert all(m.forecast is None for m in told.matches), "no forecast was made of them: none is said"
    assert told.next is not None and (told.next.round, told.next.matchday, told.next.matches) == ("Promotion Group - 1", 1, 4)
    assert told.eleven is None, "no ratings"

    after = places(db, comp)
    take_back(db, comp, "Regular Season - 16")
    before = places(db, comp)
    moved = {t: (before[t], after[t]) for t in after if before[t] != after[t]}
    assert moved and told.moves is not None
    assert {m.team.id: (m.before, m.after) for m in told.moves} == moved, "the page's own table, with the match day and without it"
    steps = [abs(m.before - m.after) for m in told.moves]
    assert steps == sorted(steps, reverse=True)
    assert told.lead is not None and told.lead.leader.id == next(t for t, place in after.items() if place == 1)
    assert told.lead.before.id == next(t for t, place in before.items() if place == 1)
    assert told.lead.stage_over and not told.lead.champion, "the regular season is over, and its first place is not the title"


def test_the_one_before_is_told_while_the_last_is_not_over_and_nothing_of_the_last_is_counted(db: psycopg.Connection, league: tuple[int, dict[int, int]]) -> None:
    comp, _clubs = league
    whole = svc.recap(db, comp)
    one = db.execute("SELECT f.id FROM core.fixtures f JOIN core.competition_seasons cs ON cs.id = f.competition_season_id "
                     "WHERE cs.competition_id = %s AND f.round = 'Regular Season - 16' ORDER BY f.id LIMIT 1", (comp,)).fetchone()
    db.execute("UPDATE core.fixtures SET status_group = 'live', status_short = '2H' WHERE id = %s", (number(one),))
    told = svc.recap(db, comp)
    assert whole is not None and told is not None and (told.matchday, len(told.matches)) == (15, 8)
    assert told.lead is not None and not told.lead.stage_over
    take_back(db, comp, "Regular Season - 16")
    after = places(db, comp)
    assert told.moves is not None and all(after[m.team.id] == m.after for m in told.moves), "the seven results of the 16th are not in it"


def _provider_table(db: psycopg.Connection, comp: int, order: list[int], played: int = 0) -> None:
    """The provider's table of the regular season, its clubs in ``order``: with the figures of ours, and ``played`` matches more."""
    data = center.competition_table(db, comp).data
    assert data is not None
    rows = {r.team_id: r for t in data.tables if t.stage == "Regular Season" for r in t.rows}
    cs = number(db.execute("SELECT id FROM core.competition_seasons WHERE competition_id = %s AND season = 2026", (comp,)).fetchone())
    for rank, club in enumerate(order, start=1):
        r = rows[club]
        db.execute("INSERT INTO core.standings (competition_season_id, team_id, snapshot_at, rank, points, played, wins, draws, losses, goals_for, "
                   "goals_against, \"group\") VALUES (%s, %s, now(), %s, %s, %s, %s, %s, %s, %s, %s, 'Liga Femenina')",
                   (cs, club, rank, r.points, r.played + played, r.wins, r.draws, r.losses, r.goals_for, r.goals_against))


@pytest.mark.parametrize("swap, played, told_too", [(False, 0, True), (True, 0, False), (True, 1, True)])
def test_the_two_tabs_never_say_two_things(db: psycopg.Connection, league: tuple[int, dict[int, int]], swap: bool, played: int, told_too: bool) -> None:
    comp, _clubs = league
    order = [t for t, _p in sorted(places(db, comp).items(), key=lambda x: x[1])]
    if swap:
        order[4], order[5] = order[5], order[4]
    _provider_table(db, comp, order, played)
    told = svc.recap(db, comp)
    assert told is not None and (told.moves is not None) is told_too and (told.lead is not None) is told_too


def test_no_regulation_no_table_and_the_rest_is_told(db: psycopg.Connection, league: tuple[int, dict[int, int]]) -> None:
    comp, _clubs = league
    db.execute("UPDATE core.competitions SET provider_league_id = 999712 WHERE id = %s", (comp,))
    told = svc.recap(db, comp)
    assert told is not None and told.moves is None and told.lead is None and len(told.matches) == 8


def _sheets(db: psycopg.Connection, seed: Seed, comp: int, *, matches: int) -> dict[int, tuple[str, float]]:
    """A sheet for the twenty-two of each of the first ``matches`` of the last match day: their position and their rating by our id."""
    fixtures = db.execute("SELECT f.id FROM core.fixtures f JOIN core.competition_seasons cs ON cs.id = f.competition_season_id "
                          "WHERE cs.competition_id = %s AND f.round = 'Regular Season - 16' ORDER BY f.id", (comp,)).fetchall()
    line = ["Goalkeeper", *["Defender"] * 4, *["Midfielder"] * 3, *["Attacker"] * 3]
    out = {}
    for m, (fixture,) in enumerate(fixtures[:matches]):
        for i in range(22):
            provider, position, rating = 9_000_000 + 100 * m + i, line[i % 11], round(6.0 + (37 * m + 13 * i) % 40 / 10, 2)
            pid = number(db.execute("INSERT INTO core.players (provider_player_id, name, position) VALUES (%s, %s, %s) RETURNING id",
                                    (provider, f"J{m}-{i:02d}", position)).fetchone())
            db.execute("INSERT INTO core.fixture_player_stats (fixture_id, source, provider_player_id, team_side, player_name, payload_hash, fetched_at, "
                       "minutes, rating) VALUES (%s, 'api-football', %s, %s, 'x', %s, now(), 90, %s)",
                       (fixture, provider, "home" if i < 11 else "away", seed.payload_hash, rating))
            out[pid] = (position, rating)
    return out


def test_the_eleven_comes_from_the_ratings_of_its_matches(db: psycopg.Connection, seed: Seed, league: tuple[int, dict[int, int]]) -> None:
    comp, clubs = league
    rated = _sheets(db, seed, comp, matches=7)
    told = svc.recap(db, comp)
    assert told is not None and told.eleven is not None, "seven of its eight matches have them"
    lines = {"Goalkeeper": 1, **dict(zip(("Defender", "Midfielder", "Attacker"), map(int, told.eleven.formation.split("-")), strict=True))}
    for line, n in lines.items():
        best = sorted((r for position, r in rated.values() if position == line), reverse=True)[:n]
        assert [p.rating for p in told.eleven.players if p.position == line] == best, line
    assert all(p.team.id in clubs.values() for p in told.eleven.players)
    db.execute("DELETE FROM core.fixture_player_stats WHERE provider_player_id < 9000200 AND provider_player_id >= 9000000")
    few = svc.recap(db, comp)
    assert few is not None and few.eleven is None, "five of eight: most of the best may be in the other three"


def test_a_reader_gets_it_and_nobody_else(db: psycopg.Connection, league: tuple[int, dict[int, int]]) -> None:
    comp, _clubs = league
    path = f"/api/v1/competitions/{comp}/round-recap"
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    assert TestClient(app, headers=SAME_SITE).get(path).status_code == 401
    client = TestClient(signed_in(app, "USER"), headers=SAME_SITE)
    answer = client.get(path)
    assert answer.status_code == 200 and answer.json()["data"]["matchday"] == 16
    assert "odds" not in answer.text and "pick" not in answer.text, "nothing of a price: a reader of «Solo fútbol» gets it whole"
    assert client.get("/api/v1/competitions/999999999/round-recap").json()["data"] is None


def test_a_competition_without_a_match_day_has_none(db: psycopg.Connection, league: tuple[int, dict[int, int]]) -> None:
    comp, _clubs = league
    db.execute("UPDATE core.fixtures f SET kickoff_at = kickoff_at - interval '40 days' FROM core.competition_seasons cs "
               "WHERE cs.id = f.competition_season_id AND cs.competition_id = %s AND f.status_group = 'finished'", (comp,))
    assert svc.recap(db, comp) is None, "over a month ago"
    assert svc.recap(db, 2**40) is None


def test_friendlies_have_no_match_day(db: psycopg.Connection, league: tuple[int, dict[int, int]]) -> None:
    comp, _clubs = league
    db.execute("UPDATE core.competitions SET type = 'friendly' WHERE id = %s", (comp,))
    assert svc.recap(db, comp) is None
