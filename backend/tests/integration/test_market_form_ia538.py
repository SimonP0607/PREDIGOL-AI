"""IA-538 in a real database: the packet keeps what is usual in the match's own competition - of its matches of the year before the
kick-off, as they were known at the packet's moment and at 90 minutes, how many had more than 2.5 goals and in how many both sides
scored (``market_form``); no model is given that block; the story keeps a fact for each market of the match; and the count of what
matches like it went on to be (``market_patterns.MEASURE_SQL``) runs on the same tables.

The transaction is rolled back."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest
from psycopg.rows import dict_row

from fbi.ai import market_form, views
from fbi.ai import packet as packets
from fbi.ai.packet import store_packet
from fbi.api.services import market_patterns as mp
from fbi.api.services import reading as reading_service
from fbi.api.services import story as story_service
from tests.integration.conftest import Seed
from tests.integration.helpers import scalar
from tests.integration.test_packet_settled_ia347 import League
from tests.integration.test_side_told_ia521 import PLAYED, built, season

pytestmark = pytest.mark.integration


def played(db: psycopg.Connection[Any], lg: League, season_id: int, ko: datetime, final: tuple[int, int], *,
           at_90: tuple[int, int] | None = None, known: datetime | None = None) -> int:
    """A finished match of a season between the first two sides: its final score, the score at 90 minutes when it went on (``at_90``),
    and the moment its result was known (two hours after kick-off unless ``known``)."""
    lg.fx += 1
    fid = int(scalar(db.execute(
        "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, round, "
        "status_short, status_group) VALUES (%s, %s, %s, %s, %s, 'Regular Season - 1', %s, 'finished') RETURNING id",
        (lg.fx, season_id, lg.team[1], lg.team[2], ko, "FT" if at_90 is None else "AET"))))
    ft = at_90 or final
    db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, ft_goals_home, ft_goals_away, et_goals_home, "
               "et_goals_away, settled_at) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
               (fid, *final, *ft, *((final[0] - ft[0], final[1] - ft[1]) if at_90 is not None else (None, None)),
                known or ko + timedelta(hours=2)))
    return fid


def test_the_packet_counts_the_year_of_the_matchs_competition_as_it_was_known(db: psycopg.Connection[Any], seed: Seed) -> None:
    lg, games, _pairs, ko = season(db, 99538)  # eight rounds of six matches, every one 1-0
    fid = games[PLAYED + 1][0]
    got = built(db, fid, ko)
    assert got.content["market_form"] == {"v": market_form.VERSION, "days": 365, "league": {"n": 48, "over_2_5": 0, "btts": 0}}
    assert {"block": "market_form", "table": "core.fixture_results", "as_of": got.as_of.isoformat(),
            "version": market_form.VERSION} in got.sources
    assert not [f for f in story_service.market_facts(got.content) if "level" in f.params], "48 matches: no level yet"
    before = int(scalar(db.execute("INSERT INTO core.competition_seasons (competition_id, season) VALUES (%s, 2025) RETURNING id", (lg.comp,))))
    for days in (200, 201, 202, 364):  # the season before of the same competition, within the year
        played(db, lg, before, ko - timedelta(days=days), (2, 2))
    played(db, lg, before, ko - timedelta(days=366), (3, 3))  # … and a match of more than a year ago
    played(db, lg, lg.cs, ko - timedelta(days=5), (3, 3), known=ko)  # a result that was not known at the packet's moment
    played(db, lg, lg.cs, ko - timedelta(days=6), (3, 1), at_90=(1, 1))  # extra time: 1-1 at 90 minutes
    other = League(db, 99539, 2)  # another competition
    played(db, other, other.cs, ko - timedelta(days=7), (4, 4))
    again = built(db, fid, ko)
    assert again.content["market_form"]["league"] == {"n": 53, "over_2_5": 4, "btts": 5}, "the year, this competition, as known, at 90'"
    assert market_form.level(4, 53) == 35 and market_form.level(5, 53) == 35
    facts = story_service.market_facts(again.content)
    assert [(f.ref, f.code, f.params["usual"], f.params["level"]) for f in facts] == [
        ("P:markets.goals", story_service.MARKET_CODE, 8, 35), ("P:markets.btts", story_service.MARKET_CODE, 9, 35)], facts
    assert [(f.params["home"], f.params["home_n"], f.params["away"], f.params["away_n"], f.params.get("way")) for f in facts] == [
        (1, 10, 0, 8, None), (2, 10, 0, 8, None)], "the home side's ten: the 2-2 of the season before, and the 1-1 at 90 minutes"
    # NO MODEL IS GIVEN THE BLOCK: the pick reviewer reads the packet it read, with the hash it had; the brief, the same
    bare = {k: v for k, v in again.content.items() if k != "market_form"}
    without = packets.Packet(again.fixture_id, again.as_of, bare, again.sources, again.missing, again.quality)
    assert "market_form" not in views.review_view(again.content) and views.review_view(again.content) == views.review_view(bare)
    assert views.review_hash(again, views.review_view(again.content)) == views.review_hash(without, views.review_view(bare))
    assert views.model_view(again.content) == views.model_view(bare) and again.hash != without.hash
    # stored and read back as the reading reads it, it is the same block
    packet_id = store_packet(db, again, built_at=again.as_of)
    row = db.execute("SELECT content->'market_form' FROM ai.match_packets WHERE id = %s", (packet_id,)).fetchone()
    assert row is not None and row[0] == again.content["market_form"]
    basis = reading_service.reading_basis(db, fid, at=again.as_of + timedelta(minutes=1))
    assert basis.content.get("market_form") == again.content["market_form"], "the reading hands it to the story"


def test_the_count_of_what_followed_runs_on_the_same_matches(db: psycopg.Connection[Any], seed: Seed) -> None:
    """``MEASURE_SQL`` on a season of 48 matches 1-0 and a ninth round to play: no match has ten before it for both sides nor a
    competition of fifty, so it counts nothing - and it is read with the rule the packet uses."""
    _lg, _games, _pairs, ko = season(db, 99540)
    db.execute("UPDATE core.competitions SET is_tracked = true WHERE provider_league_id = 99540")
    params = {"since": (ko - timedelta(days=300)).date(), "until": ko, "half": ko - timedelta(days=150), "n": mp.N, "many": mp.MANY,
              "few": mp.FEW, "days": market_form.DAYS, "league_min": market_form.MIN_MATCHES, "band": market_form.BAND,
              "lowest": market_form.LOWEST, "highest": market_form.HIGHEST}
    with db.cursor(row_factory=dict_row) as cur:
        assert cur.execute(mp.MEASURE_SQL, params).fetchall() == [], "eight matches a side: none has its ten"
        cur.execute(mp.MEASURE_SQL, {**params, "n": 5, "league_min": 20})
        rows = cur.fetchall()
    assert rows and {r["market"] for r in rows} == {"goals", "btts"} and all(r["way"] == "few" and r["yes"] == 0 for r in rows), rows
    assert {r["level"] for r in rows} == {market_form.LOWEST}, "a competition where no match has three goals is at the lowest level"
    assert sum(r["matches"] for r in rows if r["market"] == "goals") == sum(r["matches"] for r in rows if r["market"] == "btts") > 0
    assert datetime.now(UTC) > ko - timedelta(days=4000)
