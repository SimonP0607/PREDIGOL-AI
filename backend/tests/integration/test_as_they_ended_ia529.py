"""IA-529 in a real database: the last results of a side as they ended, in the chronicle's facts, in the structured reading and in the match centre's form,
while the packet's own figures - what the models read - stay at the 90 minutes.

The transaction is rolled back."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import psycopg
import pytest

from fbi.ai import as_ended, views
from fbi.ai.packet import PacketBuilder
from fbi.api.services import reading, story

from .conftest import Seed
from .h2h_world import AT, KICKOFF, World

pytestmark = pytest.mark.integration


def world(db: psycopg.Connection[Any], seed: Seed) -> tuple[World, int]:
    """Side 0, newest first: 1-1 at home, out on penalties; lost 4-3 away in extra time; won 2-1 at home in extra time; won 2-0 at home; 0-0 away."""
    w = World(db, seed)
    w.fixture("cup", 0, 2, AT - timedelta(days=4), "PEN", result=(1, 1), pens=(2, 4))
    w.fixture("cup", 2, 0, AT - timedelta(days=11), "AET", result=(4, 3), extra=(1, 0))
    w.fixture("cup", 0, 2, AT - timedelta(days=18), "AET", result=(2, 1), extra=(1, 0))
    w.fixture("league", 0, 2, AT - timedelta(days=25), result=(2, 0))
    w.fixture("league", 2, 0, AT - timedelta(days=32), result=(0, 0))
    for days, result in ((5, (1, 0)), (12, (0, 0)), (19, (0, 2))):
        w.fixture("league", 1, 2, AT - timedelta(days=days), result=result)
    return w, w.fixture("league", 0, 1, KICKOFF, "NS")


def test_the_last_results_are_read_as_they_ended(db: psycopg.Connection[Any], seed: Seed) -> None:
    w, _ = world(db, seed)
    got = story.recent_results(db, home_id=w.team[0], away_id=w.team[1], kickoff=KICKOFF, at=AT)
    mine = [(r.venue, r.goals_for, r.goals_against, r.extra_time, r.shootout) for r in got if r.side == "home"]
    assert mine == [("home", 1, 1, False, (2, 4)), ("away", 3, 4, True, None), ("home", 2, 1, True, None), ("home", 2, 0, False, None), ("away", 0, 0, False, None)]
    assert [(r.goals_for, r.goals_against, r.extra_time, r.shootout) for r in got if r.side == "away"] == [(1, 0, False, None), (0, 0, False, None), (0, 2, False, None)]
    # the other side of the shoot-out won it
    other = story.recent_results(db, home_id=w.team[2], away_id=w.team[1], kickoff=KICKOFF, at=AT - timedelta(days=3, hours=20))
    assert next(r for r in other if r.side == "home").shootout == (4, 2)


def test_the_models_keep_the_ninety_minutes_and_the_reader_is_told_how_they_ended(db: psycopg.Connection[Any], seed: Seed) -> None:
    w, match = world(db, seed)
    packet = PacketBuilder(db).build(match, at=AT)
    assert packet is not None
    content = packet.content
    assert content["form"]["home"]["sequence"] == "DWDDD", "after 90 minutes, oldest first"
    side = content["dossier"]["teams"]["home"]
    assert side["results"] == "DDDWD" and side["streaks"]["unbeaten"] == 5 and (side["home"]["wins"], side["home"]["draws"]) == (1, 2)
    ended = content["as_ended"]
    assert ended["version"] == as_ended.VERSION and set(ended) == {"version", "home"}, "extra time changed no match of the other side"
    assert ended["home"]["form"]["sequence"] == "DWWLD" and ended["home"]["venue"] == {"n": 3, "wins": 2, "draws": 1, "losses": 0}
    assert ended["home"]["streaks"] == {"unbeaten": 1, "winless": 2}
    assert any(s["block"] == "as_ended" and s["version"] == as_ended.VERSION for s in packet.sources)
    assert "as_ended" not in views.model_view(content), "no model is given it"

    r = reading.Reading()
    reading.data(r, content)
    told = {(f.code, f.params["side"]): f.params for f in r.sections["data"] if "side" in f.params}
    assert told["form", "home"]["sequence"] == "DWWLD" and told["venue_record", "home"]["wins"] == 2
    assert ("streak_unbeaten", "home") not in told, "five without a defeat was false: it lost the last but one 4-3"
    st = story.story_of(db, content=content, home_id=w.team[0], away_id=w.team[1], kickoff=KICKOFF, data_at=AT)
    results = {f.ref: f.params for f in st.facts if f.code == "result"}
    assert results["P:results.home.1"]["shootout"] == "lost" and results["P:results.home.2"]["outcome"] == "L"


def test_a_match_with_nothing_of_it_has_no_block(db: psycopg.Connection[Any], seed: Seed) -> None:
    w = World(db, seed)
    w.fixture("cup", 0, 2, AT - timedelta(days=4), "PEN", result=(1, 1), pens=(2, 4))
    w.fixture("league", 0, 2, AT - timedelta(days=9), result=(2, 1))
    w.fixture("league", 1, 2, AT - timedelta(days=9), result=(2, 1))
    packet = PacketBuilder(db).build(w.fixture("league", 0, 1, KICKOFF, "NS"), at=AT)
    assert packet is not None and "as_ended" not in packet.content, "a shoot-out is a draw in the figures: nothing changes"
