"""IA-679 on a real database: a man the provider reports as out under one number and lists in the official squad under another is one man - he plays -, and two men who are called alike
and were once in the same list are two."""

from __future__ import annotations

from typing import Any

import psycopg
import pytest

from fbi.ai.collectors import collect_provider
from fbi.ai.packet import PacketBuilder
from fbi.people import two_numbers as two
from tests.integration.conftest import Seed
from tests.integration.helpers import scalar
from tests.integration.test_availability_history import KICKOFF, T1, H, World, _answer, _ref, _world

pytestmark = pytest.mark.integration

SQUAD = [(555, "Player 9001"), *((n, f"Player {n}") for n in range(101, 118))]
"""Eighteen, a whole squad: the man reported under 9001 is its 555."""


def listed(db: psycopg.Connection[Any], seed: Seed, match: int, men: list[tuple[int, str]], side: str = "home") -> None:
    db.execute("INSERT INTO core.fixture_lineups (fixture_id, team_side, source, payload_hash, fetched_at) VALUES (%s, %s, 'api-football', %s, %s)", (match, side, seed.payload_hash, KICKOFF - H))
    for i, (number, name) in enumerate(men):
        db.execute("INSERT INTO core.fixture_lineup_players (fixture_id, team_side, source, provider_player_id, player_name, is_starter) VALUES (%s, %s, 'api-football', %s, %s, %s)",
                   (match, side, number, name, i < 11))


def absent(db: psycopg.Connection[Any], w: World) -> list[int]:
    packet = PacketBuilder(db).build(w.fixture, at=KICKOFF - H)
    assert packet is not None and packet.content["lineups"]["confirmed"] is True
    return [p["player_id"] for p in packet.content["absences"]["home"]["players"]]


def test_who_is_in_the_squad_under_another_number_is_nobodys_absence(db: psycopg.Connection[Any], seed: Seed) -> None:
    w = _world(db)
    _answer(db, seed, w, T1, [_ref(w, 9001), _ref(w, 9002)])
    listed(db, seed, w.fixture, SQUAD)
    assert absent(db, w) == [9002]
    collect_provider(db, w.fixture, at=KICKOFF - H)
    found = dict(db.execute("SELECT provider_player_id, status FROM ai.evidence WHERE fixture_id = %s AND kind = 'injury'", (w.fixture,)).fetchall())
    assert found == {9001: "OUTDATED", 9002: "CONFIRMED"}


def test_two_men_who_were_once_in_one_list_are_two(db: psycopg.Connection[Any], seed: Seed) -> None:
    w = _world(db)
    _answer(db, seed, w, T1, [_ref(w, 9001)])
    listed(db, seed, w.fixture, SQUAD)
    listed(db, seed, seed.fixture_id, [(555, "Player 9001"), (9001, "Player 9001")])
    assert absent(db, w) == [9001]


def test_a_man_the_packet_speaks_of_is_written_with_the_number_it_knows_him_by(db: psycopg.Connection[Any], seed: Seed) -> None:
    w = _world(db)
    listed(db, seed, w.fixture, SQUAD)
    sources: list[dict[str, Any]] = []
    block = PacketBuilder(db)._lineups(w.fixture, KICKOFF - H, sources, [], {"home": {9001: "Player 9001", 103: "Player 103"}})
    assert 9001 in block["home"]["starters"] and 555 not in block["home"]["starters"] and len(block["home"]["starters"]) == 11
    assert sources[0]["renumbered"] == {"home": {"555": 9001}}, "and it says so"


@pytest.mark.parametrize(("name", "known", "same"), [("David Kamara", "David Kamara", True), ("D. Kamara", "David Kamara", False)])
def test_with_other_birth_dates_only_a_name_and_surname_alike_make_him_one(db: psycopg.Connection[Any], seed: Seed, name: str, known: str, same: bool) -> None:
    assert two.in_match(db, {555: name}, {9001: known}) == {555: 9001}, "of whom nobody has the date, the name is enough"
    for number, born in ((555, "2005-09-09"), (9001, "2006-01-04")):
        db.execute("INSERT INTO core.players (provider_player_id, name, birth_date) VALUES (%s, 'Kamara', %s)", (number, born))
    assert two.in_match(db, {555: name}, {9001: known}) == ({555: 9001} if same else {})
    assert scalar(db.execute("SELECT count(*) FROM core.players WHERE provider_player_id IN (555, 9001)")) == 2
