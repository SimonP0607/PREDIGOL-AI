"""UX-405: the console's list of Players without a search is the 200 with most goals of the last 30 days, kept half an hour and renewed in the
background. Added up on each visit it took from 4 to 10 s in production, and one visit ran out of the ten seconds a query has. A page past
what is kept is still read."""

from __future__ import annotations

from typing import Any

import psycopg
import pytest

from fbi.api import cache
from fbi.api.repositories import center as repo
from fbi.api.services import center
from tests.integration import profiles_world
from tests.integration.conftest import Seed
from tests.integration.profiles_world import AT, World

pytestmark = pytest.mark.integration


@pytest.fixture()
def world(db: psycopg.Connection[Any], seed: Seed) -> World:
    return profiles_world.build(db, seed.payload_hash)


def _list(db: psycopg.Connection[Any], *, limit: int = 100, offset: int = 0) -> list[tuple[int, int | None, int | None]]:
    answer = center.players(db, q=None, team_id=None, limit=limit, offset=offset, at=AT)
    return [(p.provider_player_id, p.apps, p.goals) for p in answer.data]


def test_the_ones_with_most_goals_first_and_each_page_its_own(db: psycopg.Connection[Any], world: World) -> None:
    whole = _list(db)
    assert whole == [(world.striker_pid, 5, 2), (world.rookie_pid, 2, 0)], "the matches of the last 30 days, with his country too"
    assert _list(db, limit=1) == whole[:1] and _list(db, limit=1, offset=1) == whole[1:] and _list(db, offset=2) == []


def test_a_page_past_what_is_kept_is_read(db: psycopg.Connection[Any], world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    whole = _list(db)
    monkeypatch.setattr(center, "ACTIVE_KEPT", 1)
    assert _list(db, limit=1) == whole[:1] and _list(db, limit=2) == whole and _list(db, limit=1, offset=1) == whole[1:]


def test_it_is_added_up_once(db: psycopg.Connection[Any], world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_API_CACHE", "1")
    cache.clear()
    try:
        first = _list(db)
        monkeypatch.setattr(repo, "PLAYERS_ACTIVE", "SELECT 1 / 0")
        assert _list(db) == first and _list(db, limit=1, offset=1) == first[1:], "kept: the query is not asked again"
    finally:
        cache.clear()
