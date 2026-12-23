"""IA-534 in a real database: the packet keeps where the rivals of each side's last five matches of the stage are in the table today
and the figure in which a side is alone at an end of it (``table_form``), from the table's own rows and from the provider's statistics
of the stage's matches as they were by the packet's moment; no model is given that block; the story keeps it and the code writes it in
each side's paragraph.

The transaction is rolled back."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import psycopg
import pytest

from fbi.ai import packet as packets
from fbi.ai import table_form, views
from fbi.ai.packet import store_packet
from fbi.api.services import story as story_service
from fbi.narrative import job as un
from tests.integration.conftest import Seed
from tests.integration.test_side_told_ia521 import PLAYED, SIDES, built, season

pytestmark = pytest.mark.integration

LAST = slice(PLAYED - table_form.FACED_N, PLAYED)


def by_hand(pairs: list[list[tuple[int, int]]], side: int) -> dict[str, Any]:
    """The ``faced`` of ``side``, counted by hand: the home side won every match, and the table is by points and then by number."""
    home = {n: sum(1 for games in pairs[:PLAYED] for h, _ in games if h == n) for n in range(1, SIDES + 1)}
    rank = {n: i for i, n in enumerate(sorted(home, key=lambda n: (-3 * home[n], n)), 1)}
    mine = [(h, a) for games in pairs[LAST] for h, a in games if side in (h, a)]
    wins = sum(1 for h, _ in mine if h == side)
    return {"n": 5, "ranks": sorted(rank[a if h == side else h] for h, a in mine), "teams": SIDES, "wins": wins, "draws": 0,
            "losses": 5 - wins}


def statistics(db: psycopg.Connection[Any], seed: Seed, cs: int, team: int, *, corners: int, at: Any, skip: int = 0) -> None:
    """The provider's statistics of every match of the season played so far, read at ``at``: five corners and four shots on target a
    side, but ``corners`` for ``team``; none for the first ``skip`` matches."""
    played = db.execute("SELECT id, home_team_id, away_team_id FROM core.fixtures WHERE competition_season_id = %s AND "
                        "status_group = 'finished' ORDER BY kickoff_at, id", (cs,)).fetchall()
    for fid, home, away in played[skip:]:
        for side, club in (("home", home), ("away", away)):
            db.execute("INSERT INTO core.fixture_team_stats (fixture_id, team_side, source, corners, shots_on_target, payload_hash, "
                       "fetched_at) VALUES (%s, %s, 'api-football', %s, 4, %s, %s)",
                       (fid, side, corners if club == team else 5, seed.payload_hash, at))


def test_the_packet_keeps_the_rivals_faced_and_the_figure_a_side_is_alone_in(db: psycopg.Connection[Any], seed: Seed) -> None:
    lg, games, pairs, ko = season(db, 99534)
    (scorer, cornered), (third, _) = pairs[PLAYED][0], pairs[PLAYED][1]
    db.execute("UPDATE core.standings SET goals_for = 30 WHERE competition_season_id = %s AND team_id = %s", (lg.cs, lg.team[scorer]))
    statistics(db, seed, lg.cs, lg.team[cornered], corners=9, at=ko - timedelta(days=1))
    seen = 0
    for (h, a), fid in zip(pairs[PLAYED], games[PLAYED + 1], strict=True):
        got = built(db, fid, ko)
        block = got.content["table_form"]
        assert block["version"] == table_form.VERSION and set(block) == {"version", "home", "away"}
        for side, mine in (("home", h), ("away", a)):
            assert block[side]["faced"] == by_hand(pairs, mine), (side, mine)
        alone = {side: block[side].get("standout") for side in ("home", "away")}
        if h == scorer:
            assert alone["home"] == {"metric": "goals_for", "end": "most", "value": 3.75, "total": 30, "n": PLAYED,
                                     "next": alone["home"]["next"], "teams": SIDES} and alone["home"]["next"] < 1
            assert alone["away"] == {"metric": "corners", "end": "most", "value": 9.0, "total": 9 * PLAYED, "n": PLAYED, "next": 5.0,
                                     "teams": SIDES}, "by the provider's statistics of the stage's matches"
            seen += 1
        elif h == third:
            assert alone == {"home": None, "away": None} or all(x is None or x["metric"].startswith("goals") for x in alone.values())
        assert {"block": "table_form", "derived_from": ["standings"], "table": "core.fixture_results", "as_of": got.as_of.isoformat(),
                "version": table_form.VERSION} in got.sources
        # NO MODEL IS GIVEN THE BLOCK: the pick reviewer reads the packet it read, with the hash it had; the brief, the same
        bare = {k: v for k, v in got.content.items() if k != "table_form"}
        without = packets.Packet(got.fixture_id, got.as_of, bare, got.sources, got.missing, got.quality)
        assert "table_form" not in views.review_view(got.content) and views.review_view(got.content) == views.review_view(bare)
        assert views.review_hash(got, views.review_view(got.content)) == views.review_hash(without, views.review_view(bare))
        assert views.model_view(got.content) == views.model_view(bare) and got.hash != without.hash
        # the story keeps the facts and the code writes them first in that side's paragraph
        whole = story_service.story_facts(got.content, [], [])
        names = {s: got.content["fixture"][s]["name"] for s in ("home", "away")}
        told = un.side_told(un.NarrativeInput(fixture_id=fid, packet_id=1, data_at=got.as_of, story_hash=whole.hash, home=names["home"],
                                              away=names["away"], competition="x", facts=whole.facts, news=(), caps=dict(whole.caps)))
        for side in ("home", "away"):
            first = told[side]["es"][0]
            assert first["refs"] == [f"P:table_form.{side}.faced"] and first["text"].startswith(
                f"En sus últimos 5 partidos de este torneo, {names[side]} ha sumado "), first
            if alone[side] is not None:
                assert told[side]["es"][1]["refs"] == [f"P:table_form.{side}.standout"]
                assert told[side]["es"][1]["text"].startswith("Ningún equipo de la tabla ")
        # stored and read back as the reading reads it, it is the same block
        packet_id = store_packet(db, got, built_at=got.as_of)
        row = db.execute("SELECT content->'table_form' FROM ai.match_packets WHERE id = %s", (packet_id,)).fetchone()
        assert row is not None and row[0] == block
    assert seen == 1


def test_only_what_was_known_by_the_packets_moment_and_what_squares_is_told(db: psycopg.Connection[Any], seed: Seed) -> None:
    lg, games, pairs, ko = season(db, 99535)
    (h, a), fid = pairs[PLAYED][0], games[PLAYED + 1][0]
    # statistics read AFTER the packet's moment are not the packet's: nobody is compared by them
    statistics(db, seed, lg.cs, lg.team[a], corners=9, at=ko + timedelta(days=1))
    block = built(db, fid, ko).content["table_form"]
    assert not any((block[s].get("standout") or {}).get("metric") in ("corners", "sot_for", "sot_against") for s in ("home", "away"))
    whole = {s: block[s]["faced"] for s in ("home", "away")}
    # one result of the home side is lost (the match was abandoned): its row counts eight matches, its results are seven
    lost = db.execute("SELECT f.id FROM core.fixtures f WHERE f.competition_season_id = %s AND f.status_group = 'finished' "
                      "AND %s IN (f.home_team_id, f.away_team_id) AND %s NOT IN (f.home_team_id, f.away_team_id) LIMIT 1",
                      (lg.cs, lg.team[h], lg.team[a])).fetchone()
    assert lost is not None
    db.execute("UPDATE core.fixtures SET status_short = 'ABD' WHERE id = %s", (lost[0],))
    less = built(db, fid, ko).content.get("table_form") or {}
    assert "faced" not in (less.get("home") or {}), "nothing is added up for the side whose results do not square with its row"
    assert less["away"]["faced"] == whole["away"], "the other side's results are still its row's"
    # a table that does not count three points a win is not read at all
    db.execute("UPDATE core.standings SET points = points + 1 WHERE competition_season_id = %s", (lg.cs,))
    assert "table_form" not in built(db, fid, ko).content


def test_a_table_where_the_provider_gives_the_statistics_of_some_matches_ranks_nobody_by_them(db: psycopg.Connection[Any], seed: Seed) -> None:
    lg, games, pairs, ko = season(db, 99536)
    (_, a), fid = pairs[PLAYED][0], games[PLAYED + 1][0]
    statistics(db, seed, lg.cs, lg.team[a], corners=9, at=ko - timedelta(days=1), skip=2 * (SIDES // 2))  # the first two rounds without
    block = built(db, fid, ko).content["table_form"]
    assert (block["away"].get("standout") or {}).get("metric") != "corners", "six matches of eight with statistics: under the least"
