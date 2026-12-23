"""IA-376 in a real database: the packet says which side of a league phase can no longer finish outside the places of the
competition's next phase (``table_secured``), only from a table that agrees with its calendar, and no model is given that block; the
readers' chronicle carries the sentence the code writes of it, and the day the block first reaches a match the chronicle already shown
is kept, with no call.

The transaction is rolled back."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.ai import context as ctx
from fbi.ai import packet as packets
from fbi.ai import views
from fbi.ai.packet import PacketBuilder, store_packet
from fbi.api.services import reading as reading_service
from fbi.api.services import story as story_service
from tests.integration.conftest import Seed
from tests.integration.test_competition_phases_db import rr
from tests.integration.test_match_forecast import World, world  # noqa: F401  (the fixture and the data)
from tests.integration.test_packet_settled_ia347 import START, WEEK, League
from tests.integration.test_user_narrative import (  # noqa: F401  (``frozen`` is a fixture)
    MODEL,
    RUN_AT,
    STORY,
    Model,
    answer,
    count,
    frozen,
    match,
    narrative,
    newer_packet,
    run,
)

pytestmark = pytest.mark.integration

TOP = "Promotion - Conference League (Play Offs: 1/8-finals)"
NEXT = "Promotion - Conference League (Play Offs: 1/16-finals)"
WORDS = {1: TOP, 2: TOP, 3: NEXT, 4: NEXT}
"""A league phase of six worded as the provider words the Conference League's: two to the round of 16, two to the knock-out play-offs,
two out."""
RECORDS = {1: (3, 1, 0), 2: (3, 0, 1), 3: (2, 1, 1), 4: (2, 0, 2), 5: (1, 0, 3), 6: (0, 0, 4)}
"""Four rounds of five played, by side: wins, draws, defeats - 10, 9, 7, 6, 3 and 0 points. The 3rd, 7 points: only the 1st, the 2nd
and the 4th (9) can end level or above it - 4th at worst, the zone's last place. The 4th, 6: the 5th reaches 6 too, level - it may
end 5th on a tie-break."""


def league_phase(db: psycopg.Connection[Any], league: int, *, played: dict[int, int] | None = None, before: bool = True
                 ) -> tuple[League, dict[tuple[int, int], int], datetime]:
    """A league phase of six sides, one round each against the others (five), four played and the fifth to play, with the season before
    (whose calendar says the stage is whole) when ``before``. The table: ``POINTS``, every side four matches played unless ``played``
    says otherwise. Returns the matches of the fifth round by (home, away)."""
    lg = League(db, league, 6)
    pairs = rr(list(lg.team))
    if before:
        lg.before("League Stage", pairs)
    games = lg.rounds(lg.cs, "League Stage", pairs, START, 4)
    ko = START + 4 * WEEK
    with db.cursor() as cur:
        for n, (w, d, lost) in RECORDS.items():
            cur.execute('INSERT INTO core.standings (competition_season_id, team_id, snapshot_at, rank, points, played, wins, draws, '
                        'losses, goals_for, goals_against, "group", description, home_played, home_wins, home_draws, home_losses, '
                        "home_goals_for, home_goals_against, away_played, away_wins, away_draws, away_losses) "
                        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 0, 0, 'UEFA Conference League', %s, %s, %s, %s, %s, 0, 0, 0, 0, 0, 0)",
                        (lg.cs, lg.team[n], ko - timedelta(days=2), n, 3 * w + d, (played or {}).get(n, w + d + lost), w, d, lost,
                         WORDS.get(n), w + d + lost, w, d, lost))
    return lg, dict(zip(pairs[4], games[5], strict=True)), ko


def built(db: psycopg.Connection[Any], fixture: int, ko: datetime) -> packets.Packet:
    got = PacketBuilder(db).build(fixture, at=ko - timedelta(hours=3))
    assert got is not None
    return got


def game_of(games: dict[tuple[int, int], int], side: int) -> tuple[int, str]:
    """The fifth-round match of ``side`` and whether it plays it at home."""
    for (home, away), fid in games.items():
        if side in (home, away):
            return fid, "home" if side == home else "away"
    raise AssertionError(side)


def test_the_packet_says_which_side_is_through_and_no_model_is_given_it(db: psycopg.Connection[Any], seed: Seed,
                                                                       monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(ctx.PLACES_SWITCH, "on")
    _lg, games, ko = league_phase(db, 99976)
    fid, side = game_of(games, 3)
    got = built(db, fid, ko)
    block = got.content["table_secured"]
    assert (block["version"], block["basis"], block[side]) == (packets.TABLE_SECURED, "whole_calendar", True)
    assert got.content["stakes"][side]["zone"] == "playoff" and got.content["stakes"][side]["settled"] is False
    assert {"block": "table_secured", "derived_from": ["standings"], "as_of": got.as_of.isoformat(),
            "version": packets.TABLE_SECURED} in got.sources
    # the story reads it, and the code writes it
    facts = story_service.secured_facts(got.content)
    name = got.content["fixture"][side]["name"]
    assert [(f.ref, f.params["team"]) for f in facts] == [(f"P:table_secured.{side}", name)]
    # NO MODEL IS GIVEN THE BLOCK: the pick reviewer reads the packet it read, with the hash it had; the brief, the same
    bare = {k: v for k, v in got.content.items() if k != "table_secured"}
    without = packets.Packet(got.fixture_id, got.as_of, bare, got.sources, got.missing, got.quality)
    assert "table_secured" not in views.review_view(got.content) and views.review_view(got.content) == views.review_view(bare)
    assert views.review_hash(got, views.review_view(got.content)) == views.review_hash(without, views.review_view(bare))
    assert "table_secured" not in views.model_view(got.content) and views.model_view(got.content) == views.model_view(bare)
    assert got.hash != without.hash
    # stored and read back as the reading reads it, it is the same block
    packet_id = store_packet(db, got, built_at=got.as_of)
    row = db.execute("SELECT content->'table_secured' FROM ai.match_packets WHERE id = %s", (packet_id,)).fetchone()
    assert row is not None and row[0] == block and "table_secured" in reading_service.PACKET_BLOCKS
    # the 4th, level with what the 5th can reach, has not; and a side out of those places is never in the block
    fid4, side4 = game_of(games, 4)
    four = built(db, fid4, ko).content
    assert four.get("table_secured", {}).get(side4) is not True
    assert story_service.secured_facts(four) == [] or all(f.section != side4 for f in story_service.secured_facts(four))


def test_nothing_is_said_from_a_table_behind_its_calendar_or_a_calendar_not_known_whole(
        db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(ctx.PLACES_SWITCH, "on")
    # the table has not counted the 6th's last match (3 played, 4 finished on the calendar): a match behind, nothing is said
    _lg, games, ko = league_phase(db, 99977, played={6: 3})
    fid, _side = game_of(games, 3)
    got = built(db, fid, ko)
    assert "table_secured" not in got.content and not any(s.get("block") == "table_secured" for s in got.sources)
    # no season before: the calendar is not known to be the whole stage (IA-347)
    _lg, games, ko = league_phase(db, 99978, before=False)
    fid, _side = game_of(games, 3)
    assert "table_secured" not in built(db, fid, ko).content


PLAYOFF: dict[str, Any] = {
    "home": {"rank": 3, "zone": "playoff", "gap_up": 2, "zone_above": "playoff", "gap_down": None, "zone_below": None,
             "remaining": 1, "settled": False, "pressure": "playoff"},
    "away": {"rank": 6, "zone": None, "gap_up": 6, "zone_above": "playoff", "gap_down": None, "zone_below": None,
             "remaining": 1, "settled": True, "pressure": "settled"}}
"""A league phase's last match day: Manchester United 3rd, in the places of the next phase; Liverpool last, nothing left to play for."""
THROUGH = "Manchester United ya está clasificado para la siguiente fase del torneo."


def test_the_chronicle_tells_it_and_the_day_it_first_can_no_model_is_called(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    """IA-376, the deploy and the days after it. A chronicle written before the packet carried the block is the chronicle of a story
    without it; the first packet with the block makes another story that differs only in what the code writes itself: the chronicle is
    carried to it (IA-353) with the new sentence at the end of its lead - no call, nothing paid."""
    fid, _, ids = match(db, world, seed, content={**STORY, "stakes": PLAYOFF})
    model = Model(answer(ids))
    assert run(db, model).counts["ok"] == 1
    assert story_service.SECURED_CODE not in model.asked[0].user
    before = narrative(db, monkeypatch, fid, mode="on")
    assert before is not None
    table = ["Manchester United es 3.º, en zona de clasificación a la siguiente fase.",
             "Liverpool es 6.º en la tabla y ya no se juega nada en ella.",
             "Es el último partido de los dos equipos en la liga."]  # IA-515: the Premier League has no «fase regular»
    assert [x["text"] for x in before["es"][0]["sentences"]][1:] == table
    spent = count(db, "ai.user_usage")
    # the first packet with the block: the same match, the same table
    newer_packet(db, fid, 10, table_secured={"version": packets.TABLE_SECURED, "basis": "whole_calendar", "home": True})
    turn = timedelta(minutes=10)
    again = run(db, Model(), later=turn)  # a model with no answer: asking it would fail the match
    assert again.counts == {"carried": 1, "due": 0} and again.cost_usd == 0, again.counts
    assert count(db, "ai.user_usage") == spent, "no call, nothing paid"
    shown = narrative(db, monkeypatch, fid, mode="on")
    assert shown is not None
    lead = shown["es"][0]["sentences"]
    assert [x["text"] for x in lead][1:] == [*table, THROUGH]
    assert lead[-1]["refs"] == ["P:table_secured.home"]
    assert shown["en"][0]["sentences"][-1]["text"] == (
        "Manchester United has already qualified for the next phase of the competition.")
    assert [s["sentences"] for s in shown["es"][1:]] == [s["sentences"] for s in before["es"][1:]], "the model's own, word for word"
    rows = db.execute("SELECT model, cost_usd FROM ai.user_narratives WHERE fixture_id = %s ORDER BY id", (fid,)).fetchall()
    assert [(r[0], r[1]) for r in rows] == [(MODEL, rows[0][1]), ("recheck", 0)]
    # the structured reading is what it was: the block is no fact of it, and the web is sent no new code
    basis = reading_service.reading_basis(db, fid, at=RUN_AT + turn)
    assert basis is not None and "table_secured" in basis.content
    facts = reading_service.Reading()
    reading_service.context(facts, basis.content)
    assert story_service.SECURED_CODE not in {f.code for sec in facts.sections.values() for f in sec}
    # judged again at the next run, it stands
    assert run(db, Model(), later=2 * turn).counts == {"due": 0}
