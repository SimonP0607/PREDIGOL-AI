"""BE-126 against a real database and over the real application: ``GET /players/{id}/matches`` answers every appearance of the player in
a competition season with its figures read by the rule of BE-125 - the same as C-13's pass - its result, side and rating, and the splits
that add them up; 404 while ``FBI_PROFILES`` is off, for an unknown player or a competition season he did not play."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from fbi.api.app import create_app
from fbi.api.cache import clear as clear_cache
from fbi.api.contracts.intelligence.base import Missing
from fbi.api.deps import get_db
from fbi.api.problem import ApiError
from fbi.api.services import player_matches as svc
from fbi.api.services import stats_profile
from fbi.stats import data as sd
from fbi.stats import job
from tests.integration.signed_in import SAME_SITE, signed_in

from .conftest import Seed
from .test_stats_documents_db import T0, _league, _season

pytestmark = pytest.mark.integration
ROUTE = "/api/v1/players/{p}/matches"
AT = T0 + timedelta(days=120)
INSERT = ("INSERT INTO core.fixture_player_stats (fixture_id, source, provider_player_id, team_side, player_name, minutes, rating, "
          "is_captain, is_substitute, goals, shots_total, passes_total, payload_hash, fetched_at) "
          "VALUES (%s, 'api-football', %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)")


def world(db: psycopg.Connection[Any], seed: Seed) -> tuple[int, dict[str, int], list[int]]:
    """Liga EA (90 matches, the home side wins 2-1). Home side, every match: a forward (passes; a goal every third match and two shots
    every second one, NULL otherwise; on the bench every tenth, 30 minutes; his extras in the first ten, an offside in the fourth) and a
    midfielder (passes only). Away side, the first five: a defender whose sheet is all NULL."""
    cs, _ids, _ = _league(db, seed)
    cur = db.cursor()
    ids = {}
    for provider, name, position in ((987701, "Delantero BE126", "Attacker"), (987702, "Medio BE126", "Midfielder"),
                                     (987703, "Defensa BE126", "Defender")):
        cur.execute("INSERT INTO core.players (provider_player_id, name, position) VALUES (%s, %s, %s) RETURNING id", (provider, name, position))
        ids[name] = cur.fetchone()[0]  # type: ignore[index]
    cur.execute("SELECT id, kickoff_at FROM core.fixtures WHERE competition_season_id = %s AND status_group = 'finished' ORDER BY kickoff_at",
                (cs,))
    fixtures = []
    for k, (fid, ko) in enumerate(cur.fetchall(), start=1):
        fixtures.append(int(fid))
        bench = k % 10 == 0
        cur.execute(INSERT, (fid, 987701, "home", "Delantero BE126", 30 if bench else 90, 7.2, k == 1, bench, 1 if k % 3 == 0 else None,
                             2 if k % 2 == 0 else None, 20, seed.payload_hash, ko))
        cur.execute(INSERT, (fid, 987702, "home", "Medio BE126", 90, None, False, False, None, None, 30, seed.payload_hash, ko))
        if k <= 5:
            cur.execute(INSERT, (fid, 987703, "away", "Defensa BE126", 90, None, False, False, None, None, None, seed.payload_hash, ko))
        if k <= 10:
            cur.execute("INSERT INTO core.fixture_player_extras (fixture_id, provider_player_id, observed_at, team_side, offsides, "
                        "dribbled_past, penalties_won, penalties_committed, penalties_saved, payload_hash, normalizer_version) "
                        "VALUES (%s, 987701, %s, 'home', %s, NULL, NULL, NULL, NULL, %s, 't')",
                        (fid, ko + timedelta(hours=3), 1 if k == 4 else None, seed.payload_hash))
    return cs, ids, fixtures


def test_every_sheet_with_the_rule_its_result_and_the_splits(db: psycopg.Connection[Any], seed: Seed) -> None:
    clear_cache()
    cs, ids, fixtures = world(db, seed)
    got = svc.build(db, ids["Delantero BE126"], at=AT)
    assert got.player_name == "Delantero BE126" and got.competition is not None and got.competition.name == "Liga EA"
    assert got.season == 2034 and [(c.season, c.matches) for c in got.choices] == [(2034, 90)]
    assert len(got.matches) == 90 and got.matches[0].fixture_id == fixtures[-1], "the latest first"
    by_k = {fixtures.index(m.fixture_id) + 1: m for m in got.matches}
    first = by_k[1]
    assert first.figures.goals is None and first.figures.shots_total is None, "before the season's first goal and first shot"
    assert first.detailed and first.captain is True and first.venue == "home" and first.started
    assert (first.goals_for, first.goals_against, first.result) == (2, 1, "W") and first.rating == 7.2
    assert by_k[4].figures.goals == 0 and by_k[4].figures.shots_total == 2 and by_k[4].figures.offsides == 1
    assert by_k[3].figures.offsides is None, "before the season's first offside"
    assert by_k[5].figures.offsides == 0, "his extras were sent: the NULL is a 0"
    assert by_k[11].figures.offsides is None, "no extras for that match: not measured"
    assert by_k[10].started is False and by_k[10].minutes == 30
    assert by_k[6].figures.tackles is None, "a counter the season never records"
    season = next(s for s in got.splits if s.key == "season")
    goals = next(f for f in season.figures if f.key == "goals")
    assert goals.total == 30 and goals.matches_with_data == 88 and goals.minutes_with_data == 7380
    assert goals.per90 == 0.366 and goals.short_sample is False, "30 * 90 / 7380"
    conversion = next(r for r in season.ratios if r.key == "conversion_pct")
    assert conversion.numerator == 30 and conversion.denominator == 88 and conversion.matches_with_data == 88, "goals and shots both measured"
    bench = next(s for s in got.splits if s.key == "bench")
    assert bench.matches == 9 and bench.minutes == 270

    job.write_season(db, sd.load_season(db, _season(db, cs)), 7, AT - timedelta(hours=1))
    c13 = stats_profile.build_player(db, ids["Delantero BE126"], at=AT).entities[0].player
    assert not isinstance(c13, Missing)
    assert next(f for f in c13.figures if f.key == "goals").value == goals.per90, "the season's per 90 is C-13's figure"


def test_a_sheet_without_detail_stays_null(db: psycopg.Connection[Any], seed: Seed) -> None:
    clear_cache()
    _cs, ids, _ = world(db, seed)
    got = svc.build(db, ids["Defensa BE126"], at=AT)
    assert len(got.matches) == 5 and all(not m.detailed and m.figures.goals is None and m.figures.passes_total is None for m in got.matches)
    assert next(f for f in got.splits[0].figures if f.key == "goals").total is None


def test_unknown_player_or_season_is_404(db: psycopg.Connection[Any], seed: Seed) -> None:
    clear_cache()
    _cs, ids, _ = world(db, seed)
    with pytest.raises(ApiError) as e:
        svc.build(db, 2**61, at=AT)
    assert e.value.status == 404
    with pytest.raises(ApiError):
        svc.build(db, ids["Delantero BE126"], season=2033, at=AT)
    midfielder = svc.build(db, ids["Medio BE126"], competition_id=None, season=2034, at=AT)
    assert len(midfielder.matches) == 90 and midfielder.matches[0].figures.goals == 0


def client(db: psycopg.Connection[Any]) -> TestClient:
    app = signed_in(create_app(), "USER")
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app, headers=SAME_SITE)


def test_the_route_follows_the_profiles_switch(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    clear_cache()
    _cs, ids, _ = world(db, seed)
    monkeypatch.delenv("FBI_PROFILES", raising=False)
    assert client(db).get(ROUTE.format(p=ids["Delantero BE126"])).status_code == 404
    monkeypatch.setenv("FBI_PROFILES", "1")
    monkeypatch.setattr(svc, "_now", lambda: AT)
    answer = client(db).get(ROUTE.format(p=ids["Delantero BE126"]))
    assert answer.status_code == 200, answer.text
    data = answer.json()["data"]
    assert data["version"] == "player-matches-v1" and len(data["matches"]) == 90 and data["min_minutes"] == 450
    assert data["rule"].startswith("Una cifra que el proveedor deja vacía") and data["source"] == "Datos de API-Football."
    assert [s["key"] for s in data["splits"]] == ["season", "last5", "last10", "home", "away", "starter", "bench"]
    assert client(db).get(ROUTE.format(p=ids["Delantero BE126"]) + "?season=2033").status_code == 404
