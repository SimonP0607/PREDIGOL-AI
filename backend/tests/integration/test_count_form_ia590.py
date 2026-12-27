"""IA-590 in a real database: the packet keeps, of the corners, the cards, the shots and the goals of the first half, the line of the match's competition
and how many of each side's last matches went over it, as they were known at the packet's moment (``count_form``); no model is given that block; the
reading hands it to the story; and the rows what followed is counted from (``scripts.count_patterns.ROWS_SQL``) are the same matches.

The transaction is rolled back."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest
from psycopg.rows import dict_row
from scripts import count_patterns as script

from fbi.ai import count_form, views
from fbi.ai import packet as packets
from fbi.ai.packet import store_packet
from fbi.api.services import reading as reading_service
from fbi.api.services import story as story_service
from tests.integration.conftest import Seed
from tests.integration.helpers import scalar
from tests.integration.test_coverage_job import payload
from tests.integration.test_market_form_ia538 import played
from tests.integration.test_side_told_ia521 import PLAYED, built, season

pytestmark = pytest.mark.integration


def counts(db: psycopg.Connection[Any], fid: int, *, corners: tuple[int, int], cards: tuple[int, int] = (2, 2), reds: tuple[int, int] = (0, 0),
           half: tuple[int, int] | None = (1, 0), read: datetime | None = None, shots: int | None = 11) -> None:
    """The counts of a finished match, read by PrediGol three hours after its kick-off unless ``read``."""
    ko = scalar(db.execute("SELECT kickoff_at FROM core.fixtures WHERE id = %s", (fid,)))
    db.execute("UPDATE core.fixture_results SET ht_goals_home = %s, ht_goals_away = %s WHERE fixture_id = %s", (*(half or (None, None)), fid))
    told = payload(db)
    for i, side in enumerate(("home", "away")):
        db.execute("INSERT INTO core.fixture_team_stats (fixture_id, team_side, source, corners, shots, yellow_cards, red_cards, payload_hash, fetched_at) "
                   "VALUES (%s, %s, 'api-football', %s, %s, %s, %s, %s, %s)",
                   (fid, side, corners[i], shots, cards[i], reds[i], told, read or ko + timedelta(hours=3)))


def test_the_packet_counts_each_side_against_the_line_of_the_competition_as_it_was_known(db: psycopg.Connection[Any], seed: Seed) -> None:
    lg, games, _pairs, ko = season(db, 99541)  # eight rounds of six matches, every one 1-0
    fid = games[PLAYED + 1][0]
    done = [int(r[0]) for r in db.execute("SELECT id FROM core.fixtures WHERE competition_season_id = %s AND status_group = 'finished' ORDER BY id",
                                          (lg.cs,)).fetchall()]
    assert len(done) == 48
    for i, x in enumerate(done):  # half of the matches with eleven corners and half with nine; five cards, a red among them; no shots
        counts(db, x, corners=(6, 5) if i % 2 else (5, 4), cards=(2, 2), reds=(1, 0), shots=None)
    got = built(db, fid, ko)
    assert got.content["count_form"] == {"v": count_form.VERSION, "days": 365, "counts": {}}, "48 matches: the competition has no line yet"
    assert {"block": "count_form", "table": "core.fixture_team_stats", "as_of": got.as_of.isoformat(), "version": count_form.VERSION} in got.sources
    assert story_service.count_facts(got.content) == []

    before = int(scalar(db.execute("INSERT INTO core.competition_seasons (competition_id, season) VALUES (%s, 2025) RETURNING id", (lg.comp,))))
    for days in (200, 201, 202, 203):  # the season before, within the year: twelve corners each, one goal more before half-time
        counts(db, played(db, lg, before, ko - timedelta(days=days), (2, 2)), corners=(6, 6), half=(1, 1))
    late = played(db, lg, lg.cs, ko - timedelta(days=5), (3, 3))
    counts(db, late, corners=(20, 20), read=ko)  # its counts were not known at the packet's moment; its goals before half-time were
    longer = played(db, lg, lg.cs, ko - timedelta(days=6), (3, 1), at_90=(1, 1))
    counts(db, longer, corners=(15, 15))  # extra time: the figures are of the 120 minutes and the markets end at 90; its first half counts
    again = built(db, fid, ko)
    form = again.content["count_form"]["counts"]
    assert set(form) == {"corners", "cards", "goals_1h"}, "nobody gave the shots of fifty matches"
    corners = form["corners"]
    assert (corners["line"], corners["league"]) == (9.5, {"n": 52, "over": 28}) and form["cards"]["league"]["n"] == 52
    assert (form["cards"]["line"], form["cards"]["league"]["over"]) == (4.5, 48), "two yellows a side and a red: five; four in the season before"
    assert (form["goals_1h"]["line"], form["goals_1h"]["league"]) == (1.5, {"n": 54, "over": 4}), "a goal before half-time in all, two in four"
    home = corners["home"]
    team = scalar(db.execute("SELECT home_team_id FROM core.fixtures WHERE id = %s", (fid,)))
    mine = db.execute(
        "SELECT h.corners + a.corners FROM core.fixtures f JOIN core.fixture_team_stats h ON h.fixture_id = f.id AND h.team_side = 'home' "
        "JOIN core.fixture_team_stats a ON a.fixture_id = f.id AND a.team_side = 'away' WHERE f.status_group = 'finished' AND f.id <> ALL(%s) "
        "AND %s IN (f.home_team_id, f.away_team_id) ORDER BY f.kickoff_at DESC LIMIT 10", ([late, longer], team)).fetchall()
    assert home["last"] is False, "two of its last matches have no corners at 90 minutes"
    assert home["n"] == len(mine) and home["over"] == sum(r[0] > 9.5 for r in mine) and home["total"] == sum(r[0] for r in mine)

    # NO MODEL IS GIVEN THE BLOCK: the pick reviewer reads the packet it read, with the hash it had; the brief, the same
    bare = {k: v for k, v in again.content.items() if k != "count_form"}
    without = packets.Packet(again.fixture_id, again.as_of, bare, again.sources, again.missing, again.quality)
    assert "count_form" not in views.review_view(again.content) and views.review_view(again.content) == views.review_view(bare)
    assert views.review_hash(again, views.review_view(again.content)) == views.review_hash(without, views.review_view(bare))
    assert views.model_view(again.content) == views.model_view(bare) and again.hash != without.hash
    # stored and read back as the reading reads it, it is the same block
    store_packet(db, again, built_at=again.as_of)
    basis = reading_service.reading_basis(db, fid, at=again.as_of + timedelta(minutes=1))
    assert basis.content.get("count_form") == again.content["count_form"], "the reading hands it to the story"


def test_what_followed_is_counted_from_the_same_matches(db: psycopg.Connection[Any], seed: Seed) -> None:
    lg, _games, _pairs, ko = season(db, 99542)
    db.execute("UPDATE core.competitions SET is_tracked = true WHERE provider_league_id = 99542")
    done = [int(r[0]) for r in db.execute("SELECT id FROM core.fixtures WHERE competition_season_id = %s AND status_group = 'finished' ORDER BY id",
                                          (lg.cs,)).fetchall()]
    for x in done[:-1]:
        counts(db, x, corners=(6, 5), reds=(1, 0))
    longer = played(db, lg, lg.cs, ko - timedelta(days=6), (3, 1), at_90=(1, 1))
    counts(db, longer, corners=(15, 15))
    with db.cursor(row_factory=dict_row) as cur:
        rows = cur.execute(script.ROWS_SQL, {"from": ko - timedelta(days=300), "until": ko}).fetchall()
    mine = {r["id"]: r for r in rows if r["id"] in [*done, longer]}
    assert set(mine) == {*done, longer} and all(r["t"] for r in mine.values())
    assert {c: script.value(mine[longer], c) for c in count_form.COUNTS} == {"corners": None, "cards": None, "shots": None, "goals_1h": 1}, "extra time"
    first = mine[done[0]]
    assert {c: script.value(first, c) for c in count_form.COUNTS} == {"corners": 11, "cards": 5, "shots": 22, "goals_1h": 1}
    assert {c: script.value(mine[done[-1]], c) for c in count_form.COUNTS} == dict.fromkeys(count_form.COUNTS), "a match with no figures has none"
    assert [r["k"] for r in rows] == sorted(r["k"] for r in rows)
