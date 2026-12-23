"""IA-515 in a real database: the packet keeps the matches each side has played and those of the clubs its distances are measured to
(``table_games``), from the very table the stakes read; no model is given that block; the story keeps it for what the code writes.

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
from fbi.narrative import job as un
from tests.integration.conftest import Seed
from tests.integration.test_next_phase_secured_ia376 import built, game_of, league_phase

pytestmark = pytest.mark.integration


def test_the_packet_keeps_the_matches_played_and_no_model_is_given_them(db: psycopg.Connection[Any], seed: Seed,
                                                                        monkeypatch: pytest.MonkeyPatch) -> None:
    """The league phase of IA-376 (10, 9, 7, 6, 3 and 0 points; the first four go through), with the 5th one match behind the others:
    the 4th, 3 points above it, has played one more than the club that opens the places out of the next phase."""
    monkeypatch.setenv(ctx.PLACES_SWITCH, "on")
    _lg, games, ko = league_phase(db, 99975, played={5: 3})
    fid, side = game_of(games, 5)
    got = built(db, fid, ko)
    block = got.content["table_games"]
    other = "away" if side == "home" else "home"
    assert block["version"] == packets.TABLE_GAMES and block[side]["played"] == 3 and block[other]["played"] == 4
    assert block[side]["above"] == 1 and block[side]["rival"] == ["above"], "the last club of the zone above is the 4th, today's rival"
    assert block[side]["leader"] == 1 and block[side]["second"] is None and block[side]["three"] is True
    assert block[side]["matches"] == 5, "its matches of the stage, on a calendar known to be whole"
    assert {"block": "table_games", "derived_from": ["standings"], "as_of": got.as_of.isoformat(),
            "version": packets.TABLE_GAMES} in got.sources
    # the story reads it, and the code writes it: the club that marks the line is the other side, so the sentence of the two says it
    home, away = (got.content["fixture"][s]["name"] for s in ("home", "away"))
    mine, rival = (away, home) if side == "away" else (home, away)
    played = story_service.played_facts(got.content)
    assert [(f.ref, f.params["games"], f.params["gap"]) for f in played] == [(f"P:standings.{side}.played", 1, 3)]
    assert not any("above" in f.params for f in story_service.games_facts(got.content) if f.section == side)
    whole = story_service.story_facts(got.content, [], [])
    told = [x["text"] for x in un.code_told(un.NarrativeInput(
        fixture_id=fid, packet_id=1, data_at=got.as_of, story_hash=whole.hash, home=home, away=away, competition="x",
        facts=whole.facts, news=(), caps=dict(whole.caps)))["es"]]
    assert f"{mine} es 5.º en la tabla, a 3 puntos de la zona de clasificación a la siguiente fase." in told
    assert told[-1] == f"{mine} ha jugado un partido menos que {rival}.", told
    # NO MODEL IS GIVEN THE BLOCK: the pick reviewer reads the packet it read, with the hash it had; the brief, the same
    bare = {k: v for k, v in got.content.items() if k != "table_games"}
    without = packets.Packet(got.fixture_id, got.as_of, bare, got.sources, got.missing, got.quality)
    assert "table_games" not in views.review_view(got.content) and views.review_view(got.content) == views.review_view(bare)
    assert views.review_hash(got, views.review_view(got.content)) == views.review_hash(without, views.review_view(bare))
    assert "table_games" not in views.model_view(got.content) and views.model_view(got.content) == views.model_view(bare)
    assert got.hash != without.hash
    assert got.content["stakes"] == built(db, fid, ko).content["stakes"] and "played" not in got.content["stakes"][side]
    # stored and read back as the reading reads it, it is the same block
    packet_id = store_packet(db, got, built_at=got.as_of)
    row = db.execute("SELECT content->'table_games' FROM ai.match_packets WHERE id = %s", (packet_id,)).fetchone()
    assert row is not None and row[0] == block and "table_games" in reading_service.PACKET_BLOCKS


def test_every_side_on_the_same_matches_has_a_block_and_no_fact(db: psycopg.Connection[Any], seed: Seed,
                                                                monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(ctx.PLACES_SWITCH, "on")
    _lg, games, ko = league_phase(db, 99971)
    fid, side = game_of(games, 4)
    got = built(db, fid, ko)
    block = got.content["table_games"]
    # the 4th: the last club of the tier above its own has played the same four; the two sides below it have no zone to measure to
    assert block[side]["played"] == 4 and block[side]["above"] == 0 and block[side]["below"] is None and block[side]["matches"] == 5
    assert story_service.games_facts(got.content) == [] and story_service.played_facts(got.content) == []
    # the last match of the stage for both sides is IA-372's sentence, not a count of the matches left
    assert story_service.left_facts(got.content) == []
    assert [f.code for f in story_service.last_facts(got.content)] == [story_service.LAST_CODE] * 2
