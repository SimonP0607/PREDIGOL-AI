"""IA-389 in a real database: the packet says what its last match of the stage must give a side of a league phase to go through to
the competition's next phase whatever the others do (``table_enough``), only from a table that agrees with its calendar, and no model
is given that block; the story keeps it for the sentence the code writes.

The transaction is rolled back."""

from __future__ import annotations

from typing import Any

import psycopg
import pytest

from fbi.ai import context as ctx
from fbi.ai import packet as packets
from fbi.ai import views
from fbi.ai.packet import store_packet
from fbi.api.services import reading as reading_service
from fbi.api.services import story as story_service
from tests.integration.conftest import Seed
from tests.integration.test_next_phase_secured_ia376 import built, game_of, league_phase

pytestmark = pytest.mark.integration


def test_the_packet_says_what_a_side_needs_and_no_model_is_given_it(db: psycopg.Connection[Any], seed: Seed,
                                                                    monkeypatch: pytest.MonkeyPatch) -> None:
    """The league phase of IA-376 (10, 9, 7, 6, 3 and 0 points, one match left, the first four go through). The 4th, on 6, has not
    secured its place (the 5th can reach 6, level), but a draw is enough: 7, and the 5th reaches 6 at most. The 3rd is already
    through (IA-376): nothing more is said of it. The 5th, on 3, cannot go through whatever it does: a win leaves it level at best."""
    monkeypatch.setenv(ctx.PLACES_SWITCH, "on")
    _lg, games, ko = league_phase(db, 99973)
    fid, side = game_of(games, 4)
    got = built(db, fid, ko)
    block = got.content["table_enough"]
    assert (block["version"], block["basis"], block[side]) == (packets.TABLE_ENOUGH, "whole_calendar", "draw")
    assert got.content.get("table_secured", {}).get(side) is not True
    assert {"block": "table_enough", "derived_from": ["standings"], "as_of": got.as_of.isoformat(),
            "version": packets.TABLE_ENOUGH} in got.sources
    # the story reads it, and the code writes it
    facts = [f for f in story_service.enough_facts(got.content) if f.section == side]
    name = got.content["fixture"][side]["name"]
    assert [(f.ref, f.params["team"], f.params["result"]) for f in facts] == [(f"P:table_enough.{side}", name, "draw")]
    # NO MODEL IS GIVEN THE BLOCK: the pick reviewer reads the packet it read, with the hash it had; the brief, the same
    bare = {k: v for k, v in got.content.items() if k != "table_enough"}
    without = packets.Packet(got.fixture_id, got.as_of, bare, got.sources, got.missing, got.quality)
    assert "table_enough" not in views.review_view(got.content) and views.review_view(got.content) == views.review_view(bare)
    assert views.review_hash(got, views.review_view(got.content)) == views.review_hash(without, views.review_view(bare))
    assert "table_enough" not in views.model_view(got.content) and views.model_view(got.content) == views.model_view(bare)
    assert got.hash != without.hash
    # stored and read back as the reading reads it, it is the same block
    packet_id = store_packet(db, got, built_at=got.as_of)
    row = db.execute("SELECT content->'table_enough' FROM ai.match_packets WHERE id = %s", (packet_id,)).fetchone()
    assert row is not None and row[0] == block and "table_enough" in reading_service.PACKET_BLOCKS
    # the 3rd is already through and the 5th cannot be sure of anything: neither is in a block
    for team in (3, 5):
        fid_t, side_t = game_of(games, team)
        assert built(db, fid_t, ko).content.get("table_enough", {}).get(side_t) is None, team


def test_nothing_is_said_from_a_table_behind_its_calendar_or_a_calendar_not_known_whole(
        db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(ctx.PLACES_SWITCH, "on")
    _lg, games, ko = league_phase(db, 99974, played={6: 3})
    fid, _side = game_of(games, 4)
    got = built(db, fid, ko)
    assert "table_enough" not in got.content and not any(s.get("block") == "table_enough" for s in got.sources)
    _lg, games, ko = league_phase(db, 99972, before=False)
    fid, _side = game_of(games, 4)
    assert "table_enough" not in built(db, fid, ko).content
