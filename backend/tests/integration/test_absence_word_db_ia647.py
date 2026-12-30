"""IA-647 against PostgreSQL: the list of a match's absences read with what the press, the official squads and the list's own record say by the moment asked, in
its packet - with the nightly proof that it still says what the provider answered - and on its page."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest
from psycopg.types.json import Jsonb

from fbi.ai import absence_word as aw
from fbi.ai.packet import PacketBuilder, store_packet
from fbi.api.services import absence_list, center
from fbi.api.services.story import absence_facts
from tests.integration.conftest import Seed
from tests.integration.test_absences_leak_audit import audited
from tests.integration.test_availability_history import (
    DOUBT,
    KICKOFF,
    KNEE,
    T1,
    T2,
    T3,
    H,
    World,
    _answer,
    _ref,
    _world,
)

pytestmark = pytest.mark.integration
BAN = ("Missing Fixture", "Red Card")


def told(db: psycopg.Connection[Any], w: World, player: int | None, a: str, *, status: str = "CONFIRMED", away: bool = False, name: str = "x", at: datetime = T1,
         fixture: int | None = None) -> None:
    match = w.fixture if fixture is None else fixture
    n = db.execute("SELECT count(*) FROM ai.evidence WHERE fixture_id = %s", (match,)).fetchone()
    assert n is not None
    who = {"assertion": a, "player_name": name} | ({} if player is None else {"squad_player_id": player})
    db.execute("INSERT INTO ai.evidence (fixture_id, team_id, kind, claim, origin, source_name, source_url, source_domain, source_tier, retrieved_at, story_key, "
               "content_hash, confidence, relevance, attributes, status, status_reason, status_changed_at) VALUES (%s, %s, %s, %s, 'web', 'uno.invalid', %s, "
               "'uno.invalid', 'media', %s, %s, %s, 0.5, 0.6, %s, %s, 'test', %s)",
               (match, w.away_team if away else w.home_team, {"out": "injury", "doubtful": "doubtful"}.get(a, "lineup"), f"{name}: {a}", f"https://uno.invalid/{n[0]}", at,
                f"web:{match}:{n[0]}", f"h647-{match}-{n[0]}", Jsonb(who), status, at))


def squad(db: psycopg.Connection[Any], seed: Seed, match: int, side: str, players: list[int], *, at: datetime) -> None:
    db.execute("INSERT INTO core.fixture_lineups (fixture_id, team_side, source, payload_hash, fetched_at) VALUES (%s, %s, 'api-football', %s, %s)",
               (match, side, seed.payload_hash, at))
    for i, p in enumerate(players):
        db.execute("INSERT INTO core.fixture_lineup_players (fixture_id, team_side, source, provider_player_id, player_name, is_starter) VALUES "
                   "(%s, %s, 'api-football', %s, %s, %s)", (match, side, p, f"Player {p}", i < 11))


def home_of(db: psycopg.Connection[Any], w: World, at: datetime) -> dict[int, tuple[str, str | None, str | None]]:
    packet = PacketBuilder(db).build(w.fixture, at=at)
    assert packet is not None
    return {p["player_id"]: (p["type"], p.get("listed_as"), p.get("word")) for p in packet.content["absences"]["home"]["players"]}


def test_the_packet_and_the_page_tell_each_man_as_what_is_known_of_him(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    w = _world(db)
    _answer(db, seed, w, T1, [_ref(w, 9001), _ref(w, 9002), _ref(w, 9003, BAN), _ref(w, 9004), _ref(w, 9005, DOUBT), _ref(w, 9101, away=True)])
    told(db, w, 9001, "doubtful", status="PROBABLE")
    told(db, w, 9003, "available")
    told(db, w, 9004, "out", status="PROBABLE")
    told(db, w, 9005, "out")
    told(db, w, 9002, "doubtful", at=T3)  # nobody had said it yet
    out, doubt = aw.OUT_TYPE, aw.DOUBT_TYPE
    assert home_of(db, w, T2) == {9001: (doubt, out, "press"), 9002: (doubt, out, "unnamed"), 9004: (out, None, None), 9005: (out, doubt, "press")}, (
        "9003 is back from his ban; 9002 is not among the three the press gives")
    assert home_of(db, w, T3)[9002] == (doubt, out, "press")

    packet = PacketBuilder(db).build(w.fixture, at=T2)
    assert packet is not None
    weights = {p["player_id"]: p["weight"] for p in packet.content["absences"]["home"]["players"]}
    assert weights == {9001: 0.05, 9002: 0.05, 9004: 0.1, 9005: 0.1}, "who is in doubt weighs half"
    assert [(f.params["player"], f.params["status"]) for f in absence_facts(packet.content) if f.params["side"] == "home"] == [
        ("Player 9004", "out"), ("Player 9005", "out"), ("Player 9001", "doubtful"), ("Player 9002", "doubtful")], "the certain ones first"
    store_packet(db, packet, built_at=T2)
    assert audited(db, T2) == {"checked": 5, "violations": 0, "examples": []}, "the nightly proof reads what the provider answered (``listed_as``)"

    monkeypatch.setattr(absence_list, "now", lambda: T2)
    page = center.match_center(db, w.fixture).data
    assert page is not None and page.absences.data is not None
    shown = {a.player: a.type for a in page.absences.data}
    assert shown == {"Player 9001": doubt, "Player 9002": doubt, "Player 9004": out, "Player 9005": out, "Player 9101": out}


def test_the_official_squad_ends_it(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    w = _world(db)
    _answer(db, seed, w, T1, [_ref(w, 9001), _ref(w, 9002), _ref(w, 9005, DOUBT)])
    told(db, w, 9001, "doubtful")
    squad(db, seed, w.fixture, "home", [9002, *range(1, 18)], at=KICKOFF - H)
    assert home_of(db, w, KICKOFF - 2 * H) == {9001: ("Questionable", "Missing Fixture", "press"), 9002: ("Missing Fixture", None, None),
                                                9005: ("Questionable", None, None)}, "the squad was not out yet"
    assert home_of(db, w, KICKOFF - H) == {9001: ("Missing Fixture", None, None), 9005: ("Missing Fixture", "Questionable", "official")}, "9002 is on the sheet"
    db.execute("UPDATE core.fixtures SET status_group = 'finished', status_short = 'FT' WHERE id = %s", (w.fixture,))
    monkeypatch.setattr(absence_list, "now", lambda: KICKOFF + 3 * H)
    page = center.match_center(db, w.fixture).data
    assert page is not None and page.absences.data is not None and {a.player: a.type for a in page.absences.data} == {
        "Player 9001": "Missing Fixture", "Player 9005": "Missing Fixture"}, "who played is not among the absences of the match he played"


def test_the_list_is_judged_by_its_own_record(db: psycopg.Connection[Any], seed: Seed) -> None:
    w = _world(db)
    listed, day = [], KICKOFF - timedelta(days=40)
    for n in range(10):  # ten matches of the season: two bans and two injuries of the home side in each; one of the bans played in six of them
        row = db.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, status_short, status_group) "
                         "VALUES (%s, %s, %s, %s, %s, 'FT', 'finished') RETURNING id", (9893200 + n, w.season, w.home_team, w.away_team, day + timedelta(days=n))).fetchone()
        assert row is not None
        match = int(row[0])
        for player, (kind, reason) in ((1, BAN), (2, BAN), (3, KNEE), (4, KNEE)):
            db.execute("INSERT INTO core.player_availability_obs (fixture_id, source, provider_player_id, observed_at, status, provider_fixture_id, provider_team_id, "
                       "player_name, absence_type, reason, payload_hash, origin, normalizer_version) VALUES (%s, 'api-football', %s, %s, 'LISTED', %s, %s, 'x', %s, %s, "
                       "%s, 'answer', 'test')", (match, player, day + timedelta(days=n) - H, 9893200 + n, w.home_provider, kind, reason, seed.payload_hash))
        squad(db, seed, match, "home", [*([1] if n < 6 else []), *range(100, 118)], at=day + timedelta(days=n) - H)
        listed.append(match)
    assert aw.record(db, w.season, at=T2) == {"ban"}, "14 of 20 held: under four in five"
    assert aw.record(db, w.season, at=KICKOFF - timedelta(days=34)) == frozenset(), "twelve judged by then: too few"
    _answer(db, seed, w, T1, [_ref(w, 9001, BAN), _ref(w, 9002)])
    assert home_of(db, w, T2) == {9001: ("Questionable", "Missing Fixture", "record"), 9002: ("Missing Fixture", None, None)}
    told(db, w, 9001, "out", status="PROBABLE")
    assert home_of(db, w, T2)[9001] == ("Missing Fixture", None, None), "somebody else gives him out"
