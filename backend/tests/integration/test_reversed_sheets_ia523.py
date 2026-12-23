"""IA-523 in a real database: a match whose two line-up sheets (and statistics) the provider filed under the other team is read from the
sheet that is the team's, for the history of rotation the chronicle tells (``fbi.ai.minutes_facts.load`` and ``PacketBuilder._rotation``),
and only when the team's own matches around it say so. A night with the reserves, and a match after the moment asked, change nothing.

The transaction is rolled back."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import psycopg
import pytest

from fbi.ai import minutes_facts
from fbi.ai.packet import PacketBuilder
from tests.integration.conftest import Seed
from tests.integration.test_minutes_facts_db import AT, KICKOFF, XI, played, start

pytestmark = pytest.mark.integration

RIVAL = list(range(101, 112))
RESERVES = list(range(201, 212))
"""The usual eleven of the team the five matches are played against."""
MINE = [*XI[:9], 301, 302]
THEIRS = [*RESERVES[:8], 501, 502, 503]
"""What each team really sent out on the night of the wrong sheets: nine of the home team's usual eleven, eight of its rival's."""


def other_sheet(db: psycopg.Connection[Any], seed: Seed, fid: int, starters: list[int], *, days_before: float, minutes: int = 88) -> None:
    """The sheet the provider filed under the AWAY team of a match ``played`` made: its eleven, a substitute and their statistics."""
    at = KICKOFF - timedelta(days=days_before)
    db.execute("INSERT INTO core.fixture_lineups (fixture_id, team_side, source, payload_hash, fetched_at) VALUES (%s, 'away', 'api-football', %s, %s)",
               (fid, seed.payload_hash, at))
    for p in [*starters, 950]:
        db.execute("INSERT INTO core.fixture_lineup_players (fixture_id, team_side, source, provider_player_id, is_starter) "
                   "VALUES (%s, 'away', 'api-football', %s, %s)", (fid, p, p in starters))
        db.execute("INSERT INTO core.fixture_player_stats (fixture_id, source, provider_player_id, team_side, minutes, is_substitute, payload_hash, fetched_at) "
                   "VALUES (%s, 'api-football', %s, 'away', %s, %s, %s, %s)", (fid, p, minutes if p in starters else 0, p not in starters, seed.payload_hash, at))


def season(db: psycopg.Connection[Any], seed: Seed, third: tuple[list[int], list[int]]) -> list[int]:
    """Five matches of the home team, 20, 13, 10, 6 and 3 days before: its usual eleven in four of them, with the rival's sheet beside it,
    and ``third`` (what was filed under the team, what under its rival) in the one of ten days before."""
    start(db, seed)
    ids = []
    for pfid, days, (own, theirs) in [(9301, 20.0, (XI, RESERVES)), (9302, 13.0, (XI, RESERVES)), (9303, 10.0, third), (9304, 6.0, (XI, RESERVES)),
                                      (9305, 3.0, (XI, RESERVES))]:
        fid = played(db, seed, pfid=pfid, days_before=days, starters=list(own))
        other_sheet(db, seed, fid, list(theirs), days_before=days)
        ids.append(fid)
    return ids


def test_a_match_filed_under_the_rival_is_read_from_the_other_sheet(db: psycopg.Connection[Any], seed: Seed) -> None:
    ids = season(db, seed, (THEIRS, MINE))
    games = minutes_facts.load(db, team_id=seed.home_team_id, at=AT, kickoff=KICKOFF)
    assert [g.fixture_id for g in games] == ids and [g.swapped for g in games] == [False, False, True, False, False]
    wrong = games[2]
    assert wrong.starters == frozenset(MINE) and wrong.theirs == frozenset(THEIRS) and wrong.full
    assert wrong.minutes == {**dict.fromkeys(MINE, 88), 950: 0}, "its minutes are those of the sheet that is the team's"
    assert games[0].starters == frozenset(XI) and games[0].theirs == frozenset(RESERVES) and games[0].minutes[1] == 90
    assert minutes_facts.rotation_pairs(games, KICKOFF) == ([9, 9, 11], [11])
    assert PacketBuilder(db)._rotation(seed.home_team_id, KICKOFF, AT) == {
        "version": "minutes-facts-v2", "short": 3, "longer": 1, "kept_short": 29, "kept_longer": 11}, "as filed it would be 11 and 11: two pairs of nought"


def test_the_rival_of_that_match_reads_it_from_the_other_sheet_too(db: psycopg.Connection[Any], seed: Seed) -> None:
    """The same match, for the team it was played against: the sheet filed under it is the home team's, and its own matches say so."""
    ids = season(db, seed, (THEIRS, MINE))
    third = db.execute("SELECT away_team_id FROM core.fixtures WHERE id = %s", (ids[2],)).fetchone()
    assert third is not None
    games = minutes_facts.load(db, team_id=int(third[0]), at=AT, kickoff=KICKOFF)
    assert [g.fixture_id for g in games] == ids, "the third team played the five matches, as the away side"
    assert [g.swapped for g in games] == [False, False, True, False, False] and games[2].starters == frozenset(THEIRS)
    assert all(g.starters == frozenset(RESERVES) for i, g in enumerate(games) if i != 2)
    assert minutes_facts.rotation_pairs(games, KICKOFF) == ([8, 8, 11], [11])


def test_a_night_with_the_reserves_is_not_a_sheet_of_the_rival(db: psycopg.Connection[Any], seed: Seed) -> None:
    season(db, seed, (list(range(401, 412)), RIVAL))
    games = minutes_facts.load(db, team_id=seed.home_team_id, at=AT, kickoff=KICKOFF)
    assert not any(g.swapped for g in games) and games[2].starters == frozenset(range(401, 412))
    assert minutes_facts.rotation_pairs(games, KICKOFF) == ([0, 0, 11], [11]), "it did change its whole eleven, and that is counted"


def test_only_what_was_played_before_the_moment_asked_is_a_witness(db: psycopg.Connection[Any], seed: Seed) -> None:
    """The match of twenty days before filed under the rival, read when only one other match had been played: nothing says whose it is."""
    start(db, seed)
    first = played(db, seed, pfid=9311, days_before=20.0, starters=RIVAL)
    other_sheet(db, seed, first, XI, days_before=20.0)
    for pfid, days in [(9312, 13.0), (9313, 10.0)]:
        other_sheet(db, seed, played(db, seed, pfid=pfid, days_before=days, starters=XI), RESERVES, days_before=days)
    early = KICKOFF - timedelta(days=12)
    assert [g.swapped for g in minutes_facts.load(db, team_id=seed.home_team_id, at=early, kickoff=early)] == [False, False]
    assert [g.swapped for g in minutes_facts.load(db, team_id=seed.home_team_id, at=AT, kickoff=KICKOFF)] == [True, False, False]
