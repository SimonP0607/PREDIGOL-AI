"""IA-354 in a real database: the packet carries what each result of the match alone would make of each side's place in its table
(``table_moves``), only where the table's arithmetic is known - and no model is given that block; the readers' chronicle carries the
sentence the code writes of it, and the day the block first reaches a match the chronicle already shown is kept, with no call.

The transaction is rolled back."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.ai import context as ctx
from fbi.ai import packet as packets
from fbi.ai import views
from fbi.ai.packet import Packet, PacketBuilder, store_packet
from fbi.ai.providers.base import JsonRequest
from fbi.ai.providers.fake import FakeProvider
from fbi.api.services import reading as reading_service
from fbi.api.services import story as story_service
from fbi.narrative import job as un
from tests.integration.conftest import Seed
from tests.integration.test_ai_decision_layer import brief_reply
from tests.integration.test_brief_material import AT as BRIEF_AT
from tests.integration.test_brief_material import briefs, card, read
from tests.integration.test_brief_material import content as brief_content
from tests.integration.test_match_forecast import World, world  # noqa: F401  (the fixture and the data)
from tests.integration.test_packet_settled_ia347 import DOWN, START, TITLE, WEEK, League, double
from tests.integration.test_user_narrative import (  # noqa: F401  (``frozen`` is a fixture)
    MODEL,
    MOVED,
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

PREMISE = un.OTHERS_AS_TODAY[0]
RECORDS = {1: (6, 1, 2), 2: (5, 3, 1), 3: (4, 2, 3), 6: (3, 3, 3), 4: (2, 3, 4), 5: (2, 2, 5)}
"""Nine rounds of a league of six, by side: wins, draws, defeats - 19, 18, 14, 12, 9 and 8 points. The table is in that order; the
last place goes down. The tenth round is 2-1, 6-3 and 5-4: the 2nd at home to the leader, and the last at home to the side above it."""


def last_round(db: psycopg.Connection[Any], league: int, *, counts: bool = True, a_win: int = 3) -> tuple[League, dict[tuple[int, int], int], datetime]:
    """The league before its tenth round, with the table of ``RECORDS``. Returns the matches of that round by (home, away)."""
    lg = League(db, league, 6)
    pairs = double(list(lg.team))
    lg.before("Regular Season", pairs)
    games = lg.rounds(lg.cs, "Regular Season", pairs, START, 9)
    ko = START + 9 * WEEK
    words = {1: TITLE, 6: DOWN}
    with db.cursor() as cur:
        for rank, (side, (w, d, lost)) in enumerate(RECORDS.items(), 1):
            away = (0, 0, 0, 0) if counts else (None, None, None, None)
            cur.execute('INSERT INTO core.standings (competition_season_id, team_id, snapshot_at, rank, points, played, wins, draws, '
                        'losses, goals_for, goals_against, "group", description, home_played, home_wins, home_draws, home_losses, '
                        "home_goals_for, home_goals_against, away_played, away_wins, away_draws, away_losses) "
                        "VALUES (%s, %s, %s, %s, %s, 9, %s, %s, %s, 0, 0, 'Regular Season', %s, 9, %s, %s, %s, 0, 0, %s, %s, %s, %s)",
                        (lg.cs, lg.team[side], ko - timedelta(days=2), rank, a_win * w + d, w, d, lost, words.get(rank), w, d, lost, *away))
    return lg, dict(zip(pairs[9], games[10], strict=True)), ko


def built(db: psycopg.Connection[Any], fixture: int, ko: datetime) -> packets.Packet:
    got = PacketBuilder(db).build(fixture, at=ko - timedelta(hours=3))
    assert got is not None
    return got


def test_the_packet_carries_what_each_result_would_make_of_each_sides_place_and_no_model_is_given_it(
        db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(ctx.PLACES_SWITCH, "off")
    _lg, games, ko = last_round(db, 99954)
    # the last, 8 points, at home to the side above it, 9: a six-pointer on the line
    low = built(db, games[(5, 4)], ko)
    block = low.content["table_moves"]
    assert (block["version"], block["basis"], block["group"]) == (packets.TABLE_MOVES, "this_match_alone", "Regular Season")
    assert set(block["home"]) == set(block["away"]) == {"win", "draw", "loss"}
    assert block["home"]["win"]["places"] == [{"rank": 5, "zone": None, "place": None}], "11 points against 9"
    assert block["home"]["draw"]["places"] == block["home"]["loss"]["places"] == [{"rank": 6, "zone": "relegation", "place": None}]
    assert block["away"]["loss"] == {"places": [{"rank": 6, "zone": "relegation", "place": None}],
                                     "from_there_down": {"zones": ["relegation"], "shifting": False}}
    assert [x["rank"] for x in block["away"]["win"]["places"]] == [4, 5], "12 points: level with the 4th"
    assert {"block": "table_moves", "derived_from": ["standings"], "as_of": low.as_of.isoformat(), "version": packets.TABLE_MOVES} in low.sources
    # the places are the ones the scenarios of the match already count (what the match page shows): one arithmetic, read twice
    after = low.content["scenarios"]["table"]["after"]
    for side, results in (("home", {"win": "home_win", "draw": "draw", "loss": "away_win"}),
                          ("away", {"win": "away_win", "draw": "draw", "loss": "home_win"})):
        for result, key in results.items():
            ranks = [x["rank"] for x in block[side][result]["places"]]
            assert ranks == list(range(after[key][side]["rank_best"], after[key][side]["rank_worst"] + 1)), (side, result)
    assert "table_moves" not in low.missing and low.version == packets.PACKET_VERSION
    # the story reads it: a fall that is one whatever the others do, and a climb under its condition
    names = {side: low.content["fixture"][side]["name"] for side in ("home", "away")}
    told = story_service.move_facts(low.content)
    assert [(f.ref, f.params["kind"], f.params["on"], f.params["zone_now"], f.params["zone"]) for f in told] == [
        ("P:table_moves.home.win", "up", "win", "relegation", None), ("P:table_moves.away.loss", "down", "loss", None, "relegation")]
    assert [un.side_move(names[f.section], f) for f in told] == [
        (f"{PREMISE}{names['home']} saldría de la zona de descenso si gana.",
         f"{un.OTHERS_AS_TODAY[1]}{names['home']} would climb out of the relegation zone with a win."),
        (f"{names['away']} caería a la zona de descenso si pierde.", f"{names['away']} would drop into the relegation zone with a defeat.")]
    # the 2nd, one point behind, at home to the leader
    top = built(db, games[(2, 1)], ko)
    assert [(f.ref, f.params["zone_now"], f.params["zone"]) for f in story_service.move_facts(top.content)] == [
        ("P:table_moves.home.win", None, "title"), ("P:table_moves.away.loss", "title", None)]
    # a match that moves nobody to another zone has the block and no fact
    mid = built(db, games[(6, 3)], ko)
    assert "table_moves" in mid.content and story_service.move_facts(mid.content) == []
    # NO MODEL IS GIVEN THE BLOCK: the pick reviewer reads the packet it read, with the hash it had; the brief, the same
    bare = {k: v for k, v in low.content.items() if k not in views.CODE_BLOCKS}  # IA-515: ``table_games`` is one more
    without = packets.Packet(low.fixture_id, low.as_of, bare, low.sources, low.missing, low.quality)
    assert "table_moves" not in views.review_view(low.content) and views.review_view(low.content) == views.review_view(bare)
    assert views.review_hash(low, views.review_view(low.content)) == views.review_hash(without, views.review_view(bare))
    assert views.model_view(low.content) == bare and low.hash != without.hash
    # stored and read back as the reading reads it, it is the same block
    packet_id = store_packet(db, low, built_at=low.as_of)
    row = db.execute("SELECT content->'table_moves' FROM ai.match_packets WHERE id = %s", (packet_id,)).fetchone()
    assert row is not None and row[0] == block and "table_moves" in reading_service.PACKET_BLOCKS
    # with the places of stakes-v6 riding the packet, each reading has its exact place
    monkeypatch.setenv(ctx.PLACES_SWITCH, "on")
    on = built(db, games[(5, 4)], ko).content["table_moves"]
    assert on["home"]["loss"]["places"] == [{"rank": 6, "zone": "relegation", "place": "relegation"}]


def test_a_table_whose_arithmetic_is_not_known_has_no_such_block(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(ctx.PLACES_SWITCH, "off")
    # a table whose rows do not say how its points were made (no wins and draws at home and away)
    _lg, games, ko = last_round(db, 99955, counts=False)
    got = built(db, games[(5, 4)], ko)
    assert "table_moves" not in got.content and got.content["scenarios"]["table"] is not None and got.content["stakes"]["home"] is not None
    assert not any(s.get("block") == "table_moves" for s in got.sources) and story_service.move_facts(got.content) == []
    # … and one that counts two points a win
    _lg, games, ko = last_round(db, 99956, a_win=2)
    assert "table_moves" not in built(db, games[(5, 4)], ko).content


UP: dict[str, Any] = {
    "version": packets.TABLE_MOVES, "basis": "this_match_alone", "group": "Premier League",
    "home": {"win": {"places": [{"rank": 4, "zone": "europe", "place": None}],
                     "from_there_down": {"zones": [None, "europe", "relegation"], "shifting": False}},
             "draw": {"places": [{"rank": 4, "zone": "europe", "place": None}, {"rank": 5, "zone": None, "place": None}],
                      "from_there_down": {"zones": [None, "europe", "relegation"], "shifting": False}},
             "loss": {"places": [{"rank": 5, "zone": None, "place": None}],
                      "from_there_down": {"zones": [None, "relegation"], "shifting": False}}},
    "away": {r: {"places": [{"rank": 1, "zone": "title", "place": None}],
                 "from_there_down": {"zones": [None, "europe", "relegation", "title"], "shifting": False}} for r in ("win", "draw", "loss")},
}
"""The table of ``MOVED`` after each result: Manchester United, 5th and one point off the 4th, is 4th with a win and level with it
with a draw; Liverpool leads whatever happens."""
CLIMB = f"{PREMISE}Manchester United entraría en plazas internacionales si gana."


def test_the_chronicle_tells_what_the_match_would_change_and_the_day_it_first_can_no_model_is_called(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    """IA-354, the deploy and the days after it. A chronicle written before the packet carried the block is the chronicle of a story
    without the move; the first packet with the block makes another story that differs only in what the code writes itself: the
    chronicle is carried to it (IA-353) with the new sentence at the end of its lead - no call, nothing paid. A match written with the
    block has the sentence from its first chronicle; and when the table moves and the climb is no longer one, the sentence goes the
    same way it came."""
    fid, _, ids = match(db, world, seed, content={**STORY, "stakes": MOVED})
    model = Model(answer(ids))
    assert run(db, model).counts["ok"] == 1
    assert "table_move" not in model.asked[0].user and "table_rank" not in model.asked[0].user
    table = ["Manchester United es 5.º en la tabla, a 1 punto de las plazas internacionales.", "Liverpool es líder de la tabla."]
    before = narrative(db, monkeypatch, fid, mode="on")
    assert before is not None and [x["text"] for x in before["es"][0]["sentences"]][1:] == table
    spent = count(db, "ai.user_usage")
    # the first packet with the block: the same match, the same table
    newer_packet(db, fid, 10, table_moves=UP)
    turn = timedelta(minutes=10)
    again = run(db, Model(), later=turn)  # a model with no answer: asking it would fail the match
    assert again.counts == {"carried": 1, "due": 0} and again.cost_usd == 0, again.counts
    assert count(db, "ai.user_usage") == spent, "no call, nothing paid"
    shown = narrative(db, monkeypatch, fid, mode="on")
    assert shown is not None
    lead = shown["es"][0]["sentences"]
    assert [x["text"] for x in lead][1:] == [*table, CLIMB]
    assert lead[-1]["refs"] == ["P:table_moves.home.win"]
    assert [x["text"] for x in shown["en"][0]["sentences"]][-1] == (
        f"{un.OTHERS_AS_TODAY[1]}Manchester United would move into the international places with a win.")
    assert [s["sentences"] for s in shown["es"][1:]] == [s["sentences"] for s in before["es"][1:]], "the model's own, word for word"
    rows = db.execute("SELECT model, cost_usd, content->'told', reading_hash FROM ai.user_narratives WHERE fixture_id = %s ORDER BY id",
                      (fid,)).fetchall()
    assert [(r[0], r[1]) for r in rows] == [(MODEL, rows[0][1]), ("recheck", 0)] and rows[0][2] == rows[1][2] and rows[0][3] != rows[1][3]
    # the structured reading is what it was: the move is no fact of it, and the web is sent no new code
    basis = reading_service.reading_basis(db, fid, at=RUN_AT + turn)
    assert basis is not None and "table_moves" in basis.content
    facts = reading_service.Reading()
    reading_service.context(facts, basis.content)
    assert story_service.MOVE_CODE not in {f.code for sec in facts.sections.values() for f in sec}
    # judged again at the next run, it stands
    assert run(db, Model(), later=2 * turn).counts == {"due": 0}
    # the table moves - the 4th won its own match, four points away now - and the climb is no longer one: the sentence goes, no call
    away = {"home": {**MOVED["home"], "gap_up": 4}, "away": MOVED["away"]}
    gone = {**UP, "home": dict.fromkeys(("win", "draw", "loss"), UP["home"]["loss"])}
    newer_packet(db, fid, 15, stakes=away, table_moves=gone)
    later = run(db, Model(), later=3 * turn)
    assert later.counts == {"carried": 1, "due": 0} and count(db, "ai.user_usage") == spent, later.counts
    shown = narrative(db, monkeypatch, fid, mode="on")
    assert shown is not None and [x["text"] for x in shown["es"][0]["sentences"]][1:] == [
        "Manchester United es 5.º en la tabla, a 4 puntos de las plazas internacionales.", "Liverpool es líder de la tabla."]


def test_the_brief_is_not_given_the_block_and_the_block_alone_never_pays_for_a_brief(db: psycopg.Connection[Any], seed: Seed) -> None:
    """The brief reads the packet whole - all of it but the blocks only code reads (``views.CODE_BLOCKS``). And a packet that differs
    from the one a brief was written for only in that block is the same material: the brief is reused, no model is called."""
    asked: list[JsonRequest] = []

    def answer(r: JsonRequest) -> dict[str, Any]:
        asked.append(r)
        return brief_reply()

    model = FakeProvider(answer, name="anthropic")
    with_block = Packet(seed.fixture_id, BRIEF_AT, brief_content(seed, table_moves=UP))
    first = read(db, model, with_block)
    assert first.engine == "llm" and len(asked) == 1 and briefs(db, seed) == 1
    sent = asked[0].shared + asked[0].user
    assert "table_moves" not in sent and "this_match_alone" not in sent and '"stakes"' in sent and '"market"' in sent
    stored = db.execute("SELECT content ? 'table_moves' FROM ai.match_packets WHERE fixture_id = %s ORDER BY id DESC LIMIT 1",
                        (seed.fixture_id,)).fetchone()
    assert stored is not None and stored[0] is True, "the packet itself keeps the block"
    # the same match a few minutes later, the block gone (or new): another packet, the same material - no second call
    without = Packet(seed.fixture_id, BRIEF_AT + timedelta(minutes=5), brief_content(seed))
    assert without.hash != with_block.hash
    again = read(db, model, without, cards=card(), at=BRIEF_AT + timedelta(minutes=5))
    assert len(asked) == 1 and again.reused and again.reuse == "material", "the block is no part of what a brief is paid for"
    assert again.id == first.id and briefs(db, seed) == 1, "no call, no new row"

