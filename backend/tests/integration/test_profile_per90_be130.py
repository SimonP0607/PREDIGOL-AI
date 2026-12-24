"""BE-130: the rates per 90 of the player's profile read the provider's NULL with the rule of the rest of his page (``fbi.people.player_sheet``,
BE-125): what a man did not do in a match counts its minutes too. The league is the one of ``GET /players/{id}/matches`` (BE-126)."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.api.cache import clear as clear_cache
from fbi.api.contracts.intelligence.base import Missing
from fbi.api.repositories import Conn, fetch_all
from fbi.api.repositories import profiles as q
from fbi.api.services import player_matches, profiles
from fbi.people import per90, player_sheet
from tests.integration.conftest import Seed
from tests.integration.test_player_matches_api_be126 import AT, world

pytestmark = pytest.mark.integration


def rates(db: psycopg.Connection[Any], player: int) -> dict[str, Any]:
    block = profiles.build_player(db, player, at=AT).player
    assert block is not None
    return {i.metric: i for i in block.per90.items}


def test_a_rate_counts_the_minutes_of_the_matches_in_which_he_did_nothing(db: psycopg.Connection[Any], seed: Seed) -> None:
    clear_cache()
    _cs, ids, _ = world(db, seed)
    got = rates(db, ids["Delantero BE126"])
    his = player_matches.build(db, ids["Delantero BE126"], at=AT)
    season = {f.key: f for f in next(s for s in his.splits if s.key == "season").figures}
    for metric, key in (("goals", "goals"), ("shots", "shots_total")):
        assert (got[metric].count, got[metric].matches, got[metric].minutes_sample) == (season[key].total, season[key].matches_with_data, season[key].minutes_with_data)
        assert got[metric].value == pytest.approx(season[key].per90, abs=0.0051), "the figure of his matches' page"
    assert (got["goals"].count, got["goals"].matches, got["goals"].minutes_sample, got["goals"].value) == (30, 88, 7380, 0.37), "it was 30 in 30 matches"
    assert isinstance(got["assists"].value, Missing) and got["assists"].value.missing_reason == "sin_datos", "a counter the season never records"


def test_the_season_and_the_last_matches_say_the_same(db: psycopg.Connection[Any], seed: Seed) -> None:
    clear_cache()
    _cs, ids, _ = world(db, seed)
    player = profiles.build_player(db, ids["Delantero BE126"], at=AT).player
    assert player is not None
    assert [m.goals for m in player.form_last10.items] == [1, 0, 0, 1, 0, 0, 1, 0, 0, 1], "a match in which he did not score, not «no se sabe»"
    assert [m.shots for m in player.form_last10.items] == [2, 0, 2, 0, 2, 0, 2, 0, 2, 0] and all(isinstance(m.assists, Missing) for m in player.form_last10.items)
    lines = player.season.items
    assert sum(line.goals for line in lines) == 30 and sum(line.matches for line in lines) == 90, "one line for each club"  # type: ignore[misc]
    idle = profiles.build_player(db, ids["Medio BE126"], at=AT).player
    assert idle is not None and {line.goals for line in idle.season.items} == {0} and rates(db, ids["Medio BE126"])["goals"].value == 0


def test_a_sheet_without_detail_measures_nothing(db: psycopg.Connection[Any], seed: Seed) -> None:
    clear_cache()
    _cs, ids, _ = world(db, seed)
    db.execute("INSERT INTO core.fixture_player_stats (fixture_id, source, provider_player_id, team_side, player_name, minutes, passes_total, payload_hash, "
               "fetched_at) SELECT %s, source, 987702, 'away', 'Medio BE126', 90, 9, payload_hash, fetched_at FROM core.fixture_player_stats "
               "WHERE provider_player_id = 987703 LIMIT 1", (seed.fixture_id,))  # an away side's sheet with detail, in another match
    got = rates(db, ids["Defensa BE126"])
    assert all(isinstance(i.value, Missing) and i.value.missing_reason == "sin_datos" and i.matches == 0 for i in got.values())
    for man, minutes in ((987704, 0), (987705, 90)):  # one who did not play, and one without a file
        if minutes == 0:
            db.execute("INSERT INTO core.players (provider_player_id, name) VALUES (%s, 'Suplente BE130')", (man,))
        db.execute("INSERT INTO core.fixture_player_stats (fixture_id, source, provider_player_id, team_side, player_name, minutes, passes_total, "
                   "payload_hash, fetched_at) SELECT fixture_id, source, %s, team_side, 'Otro', %s, 9, payload_hash, fetched_at "
                   "FROM core.fixture_player_stats WHERE provider_player_id = 987703", (man, minutes))
    assert all(i.matches == 0 for i in rates(db, ids["Defensa BE126"]).values()), "nor the passes of a man C-13's pass leaves out"


def test_the_first_matches_are_asked_for_only_where_there_is_a_null(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    clear_cache()
    cs, _ids, _ = world(db, seed)
    asked: list[int] = []

    def firsts(_conn: Conn, season: int) -> dict[str, datetime]:
        asked.append(season)
        return {"goals": AT - timedelta(days=400)}

    monkeypatch.setattr(profiles, "season_firsts", firsts)
    rows = fetch_all(db, q.PLAYER_LINES, {"pid": 987701, "now": AT, "since": AT - timedelta(days=365)})
    assert len(rows) == 90 and all(r["detailed"] and r["cs_id"] == cs and r["team_side"] == "home" for r in rows)
    assert set(rows[0]) & set(player_sheet.ZERO_COUNTS) == set(profiles.SHEET_COUNTS) >= set(per90.COLUMN.values()), "every counter the lines bring"
    full = [{**r, **dict.fromkeys(profiles.SHEET_COUNTS, 1)} for r in rows]
    assert profiles.as_measured(db, full) == full and asked == []
    read = profiles.as_measured(db, rows)
    assert sum(r["goals"] for r in read) == 30 and {r["shots_total"] for r in read} == {2, None}, "only the counter the season has"
    assert set(asked) == {cs} and [r["goals"] for r in rows].count(None) == 60, "the rows given are not changed"
