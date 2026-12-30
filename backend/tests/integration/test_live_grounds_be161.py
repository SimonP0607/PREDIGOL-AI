"""BE-161: the live does not decide again, every minute, whether a match of a cup is on a neutral ground.

On 30 Dec 2026 one of the 2.6 seconds of each pass went on it: the rule reads the ground of every league match ever played."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.catalog import neutral_store
from fbi.catalog.neutral import RULE_VERSION
from fbi.ingestion.live_match import capture_live_matches
from tests.integration.conftest import Seed
from tests.integration.test_live_match import FakeProvider, _body, fixture_in_play  # noqa: F401 (fixture)

KO = (datetime.now(UTC) - timedelta(minutes=30)).replace(microsecond=0)


@pytest.fixture
def readings(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """One entry for each time the grounds of every league match are read."""
    seen: list[int] = []
    real = neutral_store.load_reference

    def counted(conn: psycopg.Connection[Any]) -> neutral_store.Reference:
        seen.append(1)
        return real(conn)

    monkeypatch.setattr(neutral_store, "load_reference", counted)
    return seen


@pytest.fixture
def a_cup(migrated_database: str, seed: Seed) -> Iterator[None]:
    with psycopg.connect(migrated_database, autocommit=True) as conn:
        row = conn.execute("SELECT competition_type FROM core.competitions WHERE id = %s", (seed.competition_id,)).fetchone()
        assert row is not None
        conn.execute("UPDATE core.competitions SET competition_type = 'domestic_cup' WHERE id = %s", (seed.competition_id,))
        yield
        conn.execute("UPDATE core.competitions SET competition_type = %s WHERE id = %s", (row[0], seed.competition_id))


def verdict(conn: psycopg.Connection[Any], fixture_id: int) -> tuple[Any, ...] | None:
    return conn.execute("SELECT neutral, basis, classified_at FROM core.fixture_venue_class WHERE fixture_id = %s AND rule_version = %s",
                        (fixture_id, RULE_VERSION)).fetchone()


def minutes(pid: int, meta: dict[str, int], *elapsed: int) -> list[dict[str, Any]]:
    return [_body(pid, meta["league"], meta["season"], 77001, 77002, short="1H", elapsed=m, gh=1, ga=0, kickoff=KO) for m in elapsed]


async def test_a_match_of_a_cup_is_decided_once_and_not_every_minute(
        migrated_database: str, a_cup: None, readings: list[int], fixture_in_play: tuple[int, int, dict[str, int]]) -> None:  # noqa: F811
    fid, pid, meta = fixture_in_play
    with psycopg.connect(migrated_database) as conn:
        provider = FakeProvider(conn, minutes(pid, meta, 27, 28, 29))
        assert verdict(conn, fid) is None
        await capture_live_matches(conn, provider)
        first = verdict(conn, fid)
        assert first is not None and readings == [1], "nobody had decided it: the live does"
        await capture_live_matches(conn, provider)
        await capture_live_matches(conn, provider)
        assert readings == [1] and verdict(conn, fid) == first
        minute = conn.execute("SELECT max(elapsed) FROM core.fixture_live_states WHERE fixture_id = %s", (fid,)).fetchone()
        assert minute == (29,), "and the match is followed as always"


async def test_a_new_rule_decides_the_match_in_play_again(
        migrated_database: str, a_cup: None, readings: list[int], fixture_in_play: tuple[int, int, dict[str, int]]) -> None:  # noqa: F811
    fid, pid, meta = fixture_in_play
    with psycopg.connect(migrated_database) as conn:
        conn.execute("INSERT INTO core.fixture_venue_class (fixture_id, rule_version, neutral, basis) VALUES (%s, 'neutral-v0', false, 'no_evidence')", (fid,))
        conn.commit()
        assert neutral_store.undecided(conn, [pid]) == [pid] and neutral_store.undecided(conn, [pid], rule_version="neutral-v0") == []
        await capture_live_matches(conn, FakeProvider(conn, minutes(pid, meta, 27)))
        assert verdict(conn, fid) is not None and readings == [1]
        assert neutral_store.undecided(conn, [pid]) == [] and neutral_store.undecided(conn, []) == []


async def test_a_match_of_a_league_has_nothing_to_decide(
        migrated_database: str, readings: list[int], fixture_in_play: tuple[int, int, dict[str, int]]) -> None:  # noqa: F811
    fid, pid, meta = fixture_in_play
    with psycopg.connect(migrated_database) as conn:
        assert neutral_store.undecided(conn, [pid]) == []
        await capture_live_matches(conn, FakeProvider(conn, minutes(pid, meta, 27)))
        assert verdict(conn, fid) is None and readings == []
