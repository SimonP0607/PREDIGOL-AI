"""BE-133 against a real database and over the real application: ``GET /players/{id}/matches?scope=all`` answers the player's latest
appearances of every competition (lámina J02, «Todas las competiciones»), each sheet read with the first matches of its own competition
season, each match naming its competition and season, and the splits of the latest 5 and 10; 422 with a competition or a season, or a
``limit`` out of 1 to 20."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import psycopg
import pytest

from fbi.api.cache import clear as clear_cache
from fbi.api.problem import ApiError
from fbi.api.services import player_matches as svc

from .conftest import Seed
from .test_player_matches_api_be126 import AT, INSERT, ROUTE, client, world
from .test_stats_documents_db import T0

pytestmark = pytest.mark.integration
CUP_DAYS = (85.5, 88.5, 91.0)
"""Copa EA: three matches of the forward between the last ones of Liga EA, the last one after them."""


def cup(db: psycopg.Connection[Any], seed: Seed) -> list[int]:
    """Copa EA 2034: three finished matches (1-1), the forward on the home side with his passes; his goal only in the second one, and
    no shots in the whole cup."""
    cur = db.cursor()
    cur.execute("INSERT INTO core.competitions (provider_league_id, name, country, type, entity_scope, competition_type, is_tracked) "
                "VALUES (987002, 'Copa EA', 'Colombia', 'cup', 'club', 'domestic_cup', true) RETURNING id")
    comp = cur.fetchone()[0]  # type: ignore[index]
    cur.execute("INSERT INTO core.competition_seasons (competition_id, season, is_current) VALUES (%s, 2034, true) RETURNING id", (comp,))
    cs = cur.fetchone()[0]  # type: ignore[index]
    cur.execute("SELECT id FROM core.teams WHERE provider_team_id IN (987100, 987101) ORDER BY provider_team_id")
    home, away = (int(r[0]) for r in cur.fetchall())
    fixtures = []
    for n, days in enumerate(CUP_DAYS, start=1):
        ko = T0 + timedelta(days=days)
        cur.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, "
                    "status_short, status_group) VALUES (%s, %s, %s, %s, %s, 'FT', 'finished') RETURNING id",
                    (9872000 + n, cs, home, away, ko))
        fid = int(cur.fetchone()[0])  # type: ignore[index]
        fixtures.append(fid)
        cur.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, ht_goals_home, ht_goals_away, settled_at) "
                    "VALUES (%s, 1, 1, 0, 0, %s)", (fid, ko + timedelta(hours=2)))
        cur.execute(INSERT, (fid, 987701, "home", "Delantero BE126", 90, 6.5, False, False, 1 if n == 2 else None, None, 15,
                             seed.payload_hash, ko))
    return fixtures


def test_his_latest_matches_of_every_competition_each_read_with_its_own_season(db: psycopg.Connection[Any], seed: Seed) -> None:
    clear_cache()
    _cs, ids, league = world(db, seed)
    cups = cup(db, seed)
    got = svc.build(db, ids["Delantero BE126"], scope="all", at=AT)
    assert got.scope == "all" and got.competition is None and got.season is None
    assert [(c.competition.name, c.season, c.matches) for c in got.choices] == [("Copa EA", 2034, 3), ("Liga EA", 2034, 90)]
    order = [cups[2], league[89], league[88], cups[1], league[87], league[86], league[85], cups[0], league[84], league[83]]
    assert [m.fixture_id for m in got.matches] == order, "the latest first, both competitions mixed"
    by = {m.fixture_id: m for m in got.matches}
    labels = [(None if m.competition is None else m.competition.name, m.season) for m in (by[f] for f in cups)]
    assert labels == [("Copa EA", 2034)] * 3
    last = by[league[89]]
    assert last.competition is not None and last.competition.name == "Liga EA" and last.season == 2034
    assert (by[cups[2]].goals_for, by[cups[2]].goals_against, by[cups[2]].result) == (1, 1, "D") and by[cups[2]].rating == 6.5
    assert by[cups[0]].figures.goals is None, "before the cup's first goal: the league's first goal does not count"
    assert by[cups[1]].figures.goals == 1 and by[cups[2]].figures.goals == 0, "after the cup's first goal the NULL is a 0"
    assert all(by[f].figures.shots_total is None for f in cups), "the cup never records a shot: not measured"
    assert by[league[88]].figures.shots_total == 0 and by[league[89]].figures.shots_total == 2, "the league reads its own firsts"
    assert [s.key for s in got.splits] == ["last5", "last10"]
    last5, last10 = got.splits
    goals5 = next(f for f in last5.figures if f.key == "goals")
    assert last5.matches == 5 and last5.minutes == 390, "the 90th of the league was from the bench (30 minutes)"
    assert goals5.total == 2 and goals5.matches_with_data == 5 and goals5.per90 == 0.462 and goals5.short_sample is True
    goals10 = next(f for f in last10.figures if f.key == "goals")
    assert last10.matches == 10 and last10.minutes == 840
    assert goals10.total == 4 and goals10.matches_with_data == 9 and goals10.minutes_with_data == 750 and goals10.per90 == 0.48
    shots10 = next(f for f in last10.figures if f.key == "shots_total")
    assert shots10.matches_with_data == 7 and shots10.total == 8, "the three cup matches do not measure shots"


def test_the_limit_and_what_does_not_go_with_all(db: psycopg.Connection[Any], seed: Seed) -> None:
    clear_cache()
    _cs, ids, league = world(db, seed)
    cups = cup(db, seed)
    assert [m.fixture_id for m in svc.build(db, ids["Delantero BE126"], scope="all", limit=3, at=AT).matches] == [
        cups[2], league[89], league[88]]
    assert len(svc.build(db, ids["Delantero BE126"], scope="all", limit=500, at=AT).matches) == svc.ALL_LIMIT_MAX
    early = svc.build(db, ids["Delantero BE126"], scope="all", limit=3, at=T0 + timedelta(days=86.5))
    assert [m.fixture_id for m in early.matches] == [league[85], cups[0], league[84]], "nothing after the moment asked"
    for given in ({"competition_id": 1}, {"season": 2034}):
        with pytest.raises(ApiError) as e:
            svc.build(db, ids["Delantero BE126"], scope="all", at=AT, **given)
        assert e.value.status == 422
    season = svc.build(db, ids["Delantero BE126"], at=AT)
    assert season.scope == "season" and season.competition is not None and season.competition.name == "Copa EA"
    assert len(season.splits) == 7 and all(m.competition is None and m.season is None for m in season.matches), "BE-126 as it was"


def test_a_player_without_appearances_has_no_matches_and_no_splits(db: psycopg.Connection[Any], seed: Seed) -> None:
    clear_cache()
    world(db, seed)
    cur = db.cursor()
    cur.execute("INSERT INTO core.players (provider_player_id, name, position) VALUES (987704, 'Suplente BE133', 'Defender') RETURNING id")
    got = svc.build(db, int(cur.fetchone()[0]), scope="all", at=AT)  # type: ignore[index]
    assert got.matches == [] and got.splits == [] and got.choices == []
    with pytest.raises(ApiError) as e:
        svc.build(db, 2**61, scope="all", at=AT)
    assert e.value.status == 404


def test_the_route_with_all(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    clear_cache()
    _cs, ids, _league = world(db, seed)
    cups = cup(db, seed)
    url = ROUTE.format(p=ids["Delantero BE126"])
    monkeypatch.delenv("FBI_PROFILES", raising=False)
    assert client(db).get(url + "?scope=all").status_code == 404
    monkeypatch.setenv("FBI_PROFILES", "1")
    monkeypatch.setattr(svc, "_now", lambda: AT)
    answer = client(db).get(url + "?scope=all")
    assert answer.status_code == 200, answer.text
    data = answer.json()["data"]
    assert data["scope"] == "all" and data["competition"] is None and data["season"] is None and len(data["matches"]) == 10
    assert data["matches"][0]["fixture_id"] == cups[2] and data["matches"][0]["competition"]["name"] == "Copa EA"
    assert data["matches"][0]["season"] == 2034 and [s["key"] for s in data["splits"]] == ["last5", "last10"]
    assert len(client(db).get(url + "?scope=all&limit=4").json()["data"]["matches"]) == 4
    for bad in ("?scope=all&season=2034", "?scope=all&competition_id=1", "?scope=all&limit=21", "?scope=all&limit=0", "?scope=todo"):
        assert client(db).get(url + bad).status_code == 422, bad
    plain = client(db).get(url).json()["data"]
    assert plain["scope"] == "season" and plain["matches"][0]["competition"] is None and len(plain["splits"]) == 7
