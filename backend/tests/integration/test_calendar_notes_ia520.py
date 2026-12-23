"""IA-520 on a built world: the packet's ``calendar_notes`` block - each side's run of matches on its side of the fixture list and its
next match, with the opponent -, read from the same calendars as ``schedule``; the story's facts of it and the sentences the code
writes. Two teams meet in a league PrediGol follows; the home side has also played a cup tie and has a continental one in three days,
known only from the list the provider gives for the team. The transaction is rolled back afterwards."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import psycopg
import pytest
from psycopg.types.json import Jsonb

from fbi.ai import packet as packet_module
from fbi.ai import views
from fbi.ai.packet import PacketBuilder
from fbi.api.services import reading, story
from fbi.narrative import job as un
from tests.integration.calendar_helpers import (
    AT,
    FRESH,
    KICKOFF,
    World,
    cup_tie,
    listed,
    next_provider_fixture,
    own_followed,
    read,
    world,
)
from tests.integration.conftest import Seed
from tests.unit.test_user_narrative import inp


def away_trip(w: World, side: str, days_before: float) -> dict[str, Any]:
    """A match the team played away, in a competition PrediGol does not follow."""
    me = w.home if side == "home" else w.away
    return listed(next_provider_fixture(), home=w.other, away=me, kickoff=KICKOFF - timedelta(days=days_before), short="FT",
                  goals=(0, 0), home_name="Other FC", away_name="Home FC" if side == "home" else "Away FC")


def built(db: psycopg.Connection[Any], w: World) -> dict[str, Any]:
    out = PacketBuilder(db).build(w.fixture_id, at=AT)
    assert out is not None
    return dict(out.content)


def test_the_block_the_facts_and_the_sentences(db: psycopg.Connection[Any], seed: Seed) -> None:
    w = world(db, home_last=8.0, away_last=3.9)
    coming = cup_tie(w, "home", days_after=3.0, league=2, name="Champions League")
    read(db, seed, w.home, [away_trip(w, "home", 12.0), own_followed(w, "home", 8.0), cup_tie(w, "home", days_before=2.0), coming], FRESH)
    read(db, seed, w.away, [own_followed(w, "away", 3.9)], FRESH)
    content = built(db, w)
    notes = content["calendar_notes"]
    assert notes["version"] == packet_module.CALENDAR_NOTES == "calendar-notes-v3"
    assert notes["home"] == {"whole": True, "run": {"home": True, "before": 2, "bounded": True},
                             "next": {"days": 3.0, "competition": "Champions League", "type": None, "home": True,
                                      "opponent": "Other FC", "other": True, "round": "Round of 16", "league": 2, "season": 2026}}
    assert notes["away"] == {"whole": True, "run": {"home": False, "before": 1, "bounded": False}, "next": None}, \
        "its one match of the window was away: the run is not known to end there"
    assert content["schedule"]["flags"] == ["home_short_rest"] and content["schedule"]["home"]["rest_days"] == 2.0
    assert "calendar_notes" not in views.model_view(content) and "schedule" in views.model_view(content), "no model is given it"
    facts = story.calendar_facts(content)
    assert [(f.code, f.ref) for f in facts] == [(story.CALENDAR_REST_CODE, "P:schedule.home.rest_days"),
                                                (story.CALENDAR_RUN_CODE, "P:calendar_notes.home.run"),
                                                (story.CALENDAR_NEXT_CODE, "P:calendar_notes.home.next")]
    told = un.calendar_told(inp(home="Home FC", away="Away FC", facts=tuple(facts)))
    assert [x["text"] for x in told["es"]] == ["Home FC llega con 2 días de descanso y Away FC, con 4.",
                                               "Es el tercer partido seguido de Home FC como local.",
                                               "Home FC vuelve a jugar 3 días después, como local ante Other FC (Champions League, octavos de final)."]
    assert [x["text"] for x in told["en"]] == ["Home FC come into the match on 2 days' rest and Away FC on 4.",
                                               "It is the third match in a row as the home side for Home FC.",
                                               "Home FC play again 3 days later, at home to Other FC (Champions League, round of 16)."]


def test_a_calendar_that_was_never_read_tells_nothing(db: psycopg.Connection[Any], seed: Seed) -> None:
    w = world(db, home_last=8.0, away_last=2.0)
    content = built(db, w)
    notes = content["calendar_notes"]
    assert notes["home"]["whole"] is False and notes["away"]["whole"] is False
    assert notes["home"]["run"] == {"home": True, "before": 1, "bounded": False}
    assert content["schedule"]["flags"] == ["away_short_rest"]
    assert story.calendar_facts(content) == [], "the rest of the other side is only a bound, and so is every count"


def test_the_next_match_of_the_same_competition_is_not_another(db: psycopg.Connection[Any], seed: Seed) -> None:
    w = world(db, home_last=8.0, away_last=7.0)
    again = listed(next_provider_fixture(), home=w.other, away=w.away, kickoff=KICKOFF + timedelta(days=3), league=w.league,
                   league_name="Calendar League", home_name="Other FC", away_name="Away FC")
    read(db, seed, w.home, [own_followed(w, "home", 8.0)], FRESH)
    read(db, seed, w.away, [own_followed(w, "away", 7.0), again], FRESH)
    content = built(db, w)
    ahead = content["calendar_notes"]["away"]["next"]
    assert ahead is not None and ahead["other"] is False and ahead["days"] == 3.0 and ahead["home"] is False
    assert story.calendar_facts(content) == []


# ── a packet built for another date of the match ──────────────────────────────────────────────────────────

def store(db: psycopg.Connection[Any], fixture_id: int, content: dict[str, Any]) -> None:
    db.execute("INSERT INTO ai.match_packets (fixture_id, packet_version, as_of, built_at, packet_hash, content, missing) "
               "VALUES (%s, 'packet-v8', %s, %s, %s, %s, %s)", (fixture_id, AT, AT + timedelta(minutes=1), "c" * 64, Jsonb(content), []))


def test_the_packet_of_another_date_of_the_match_is_not_read(db: psycopg.Connection[Any], seed: Seed,
                                                              monkeypatch: pytest.MonkeyPatch) -> None:
    """On 23-dic-2026 three matches moved from October to 29-dic told October's table and rest in their reading: the newest packet of a
    match is the packet of the date it had. It is not read until the match has one built for its date."""
    monkeypatch.setenv(reading.USERS_SWITCH, "1")
    w = world(db, home_last=8.0, away_last=2.0)
    read(db, seed, w.home, [own_followed(w, "home", 8.0)], FRESH)
    read(db, seed, w.away, [own_followed(w, "away", 2.0)], FRESH)
    store(db, w.fixture_id, built(db, w))
    basis = reading.reading_basis(db, w.fixture_id, at=AT)
    assert basis.packet_id is not None and basis.content["schedule"]["away"]["rest_days"] == 2.0
    assert w.fixture_id in reading.glances(db, [w.fixture_id], at=AT)
    db.execute("UPDATE core.fixtures SET kickoff_at = kickoff_at + interval '2 hours' WHERE id = %s", (w.fixture_id,))
    assert reading.reading_basis(db, w.fixture_id, at=AT).packet_id == basis.packet_id, "a television slot: the same day's match"
    db.execute("UPDATE core.fixtures SET kickoff_at = kickoff_at + interval '9 days' WHERE id = %s", (w.fixture_id,))
    moved = reading.reading_basis(db, w.fixture_id, at=AT)
    assert moved.packet_id is None and moved.data_at is None and "schedule" not in moved.content and "stakes" not in moved.content
    assert moved.content["fixture"]["home"] == {"name": "Home FC"}, "the names a reader knows, as for a match with no packet"
    assert story.calendar_facts(moved.content) == []
    assert reading.glances(db, [w.fixture_id], at=AT) == {}
    assert un.build_input(db, w.fixture_id, at=AT) == "no_packet", "and no chronicle is written from it"
