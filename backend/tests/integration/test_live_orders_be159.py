"""BE-159: the rows of a match travel together, not one order to the database per player.

On 29 Dec 2026, with 50 matches in play, a whole pass of the live sent 5,693 orders, one after another, and waited for the answer of each. Alone it
takes a second. With another job of the worker busy in the same process, every wait costs its turn: ten seconds as a rule, up to 157."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.ingestion.details import DetailReport, apply_fixture_details
from fbi.providers.api_football.details import (
    EventRef,
    FixtureDetail,
    LineupPlayerRef,
    LineupRef,
    PlayerStatsRef,
)
from tests.integration.conftest import Seed

T0 = datetime(2026, 12, 29, 20, 21, tzinfo=UTC)
HOME, AWAY = 33, 40


def payload(db: psycopg.Connection, seed: Seed, h: str, at: datetime) -> str:
    db.execute("INSERT INTO raw.ingestion_payloads (hash, run_id, endpoint, params, fetched_at, http_status, file_path, "
               "bytes) VALUES (%s, %s, '/fixtures', '{}', %s, 200, %s, 1) ON CONFLICT DO NOTHING", (h, seed.run_id, at, h))
    return h


def player(n: int, team: int, **values: Any) -> PlayerStatsRef:
    return PlayerStatsRef(provider_fixture_id=1001, provider_team_id=team, provider_player_id=n, name=f"P {n}",
                          values={"minutes": 30, "passes_total": n, "goals": 0} | values, extras={"position_played": "M", "offsides": 1})


def match(a_side: int, goals: int = 2) -> FixtureDetail:
    """A match in play with ``a_side`` players listed by each team and as many sheets."""
    squads = {HOME: range(1, a_side + 1), AWAY: range(101, a_side + 101)}
    return FixtureDetail(
        provider_fixture_id=1001, stats=(),
        events=tuple(EventRef(provider_fixture_id=1001, seq=i, minute=10 + i, extra_minute=None, provider_team_id=HOME, provider_player_id=1,
                              player_name="P 1", provider_assist_id=None, assist_name=None, event_type="Goal", detail="Normal Goal",
                              comments=None) for i in range(goals)),
        lineups=tuple(LineupRef(provider_fixture_id=1001, provider_team_id=t, formation="4-4-2", provider_coach_id=900 + t, coach_name=f"C {t}",
                                players=tuple(LineupPlayerRef(provider_player_id=n, name=f"P {n}", number=n, position="M", grid=None,
                                                              is_starter=i < 11) for i, n in enumerate(ids))) for t, ids in squads.items()),
        players=tuple(player(n, t) for t, ids in squads.items() for n in ids),
        blocks_present=frozenset({"events", "lineups", "players"}))


def apply(db: psycopg.Connection, seed: Seed, h: str, at: datetime, detail: FixtureDetail) -> DetailReport:
    return apply_fixture_details(db, [detail], payload_hash=payload(db, seed, h, at), fetched_at=at)


def count(db: psycopg.Connection, seed: Seed, table: str) -> int:
    row = db.execute(f"SELECT count(*) FROM core.{table} WHERE fixture_id = %s", (seed.fixture_id,)).fetchone()
    assert row is not None
    return int(row[0])


def orders(db: psycopg.Connection, seed: Seed, monkeypatch: pytest.MonkeyPatch, h: str, at: datetime, detail: FixtureDetail) -> int:
    """How many times the writer sends something and waits for its answer."""
    sent: list[str] = []
    hash_ = payload(db, seed, h, at)

    def counted(real: Any) -> Any:
        def call(self: Any, query: Any, *args: Any, **kw: Any) -> Any:
            sent.append(str(query))
            return real(self, query, *args, **kw)
        return call

    with monkeypatch.context() as m:
        for name in ("execute", "executemany"):
            m.setattr(psycopg.Cursor, name, counted(getattr(psycopg.Cursor, name)))
        apply_fixture_details(db, [detail], payload_hash=hash_, fetched_at=at)
    return len(sent)


def test_a_match_costs_the_same_orders_with_eleven_players_a_side_or_twenty_three(
        db: psycopg.Connection, seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    few = orders(db, seed, monkeypatch, "be159-11", T0, match(11))
    many = orders(db, seed, monkeypatch, "be159-23", T0 + timedelta(minutes=1), match(23, goals=9))
    # one more order each: the events and the squads of the second answer replace those of the first
    assert many <= few + 3 and many < 40, (few, many)
    assert (count(db, seed, "fixture_player_stats"), count(db, seed, "fixture_player_extras")) == (46, 46)
    assert (count(db, seed, "fixture_lineup_players"), count(db, seed, "fixture_events")) == (46, 9)


def test_what_the_report_counts_is_what_was_written(db: psycopg.Connection, seed: Seed) -> None:
    first = apply(db, seed, "be159-first", T0, match(18))
    assert (first.events, first.lineup_players, first.player_rows, first.player_extras) == (2, 36, 36, 36)
    assert (first.identity.players_written, first.identity.coaches_written, first.coverage_rows) == (36, 2, 4)
    again = apply(db, seed, "be159-first", T0, match(18))
    assert (again.events, again.lineup_players, again.player_extras) == (0, 0, 0), "nothing changed: no list is written again"
    older = apply(db, seed, "be159-older", T0 - timedelta(minutes=1), match(18))
    assert (older.stale, older.player_rows) == (1, 0)


def test_a_player_twice_in_one_answer_keeps_the_last(db: psycopg.Connection, seed: Seed) -> None:
    detail = FixtureDetail(provider_fixture_id=1001, stats=(), events=(), lineups=(), blocks_present=frozenset({"players"}),
                           players=(player(1, HOME, goals=1), player(2, HOME), player(1, HOME, goals=2)))
    apply(db, seed, "be159-twice", T0, detail)
    rows = db.execute("SELECT provider_player_id, goals FROM core.fixture_player_stats WHERE fixture_id = %s ORDER BY 1", (seed.fixture_id,)).fetchall()
    assert [tuple(r) for r in rows] == [(1, 2), (2, 0)]


def test_a_sheet_the_table_refuses_leaves_nothing_of_its_answer(db: psycopg.Connection, seed: Seed) -> None:
    """The live wraps each answer in a savepoint and goes on with the next one (``live_match._follow``): the fault is the same one, and the
    connection is as usable as before."""
    good = match(11)
    bad = FixtureDetail(provider_fixture_id=1001, stats=(), events=good.events, lineups=good.lineups, blocks_present=good.blocks_present,
                        players=(*good.players[:5], player(50, HOME, passes_total=99_999), *good.players[5:]))
    with pytest.raises(psycopg.errors.NumericValueOutOfRange), db.transaction():
        apply(db, seed, "be159-bad", T0, bad)
    assert [count(db, seed, t) for t in ("fixture_player_stats", "fixture_player_extras", "fixture_events", "fixture_lineups")] == [0, 0, 0, 0]
    assert apply(db, seed, "be159-good", T0 + timedelta(minutes=1), good).player_rows == 22
