"""BE-165: in a match that is being played, what says the same as the minute before is not written again.

On 1 Jan 2027, with 32 matches in play, each of them cost 62 ms a minute, and two thirds were the sheets and the names of its forty players written over
themselves: between two readings of a minute seven sheets in ten say the same, and every name does. The hundred and twenty of a Saturday did not fit in
the twenty seconds of a pass."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest

from fbi.api.repositories.audit import detail_counts
from fbi.ingestion.details import DetailReport, apply_fixture_details
from fbi.providers.api_football.details import (
    FixtureDetail,
    LineupPlayerRef,
    LineupRef,
    PlayerStatsRef,
)
from tests.integration.conftest import Seed

T0 = datetime(2027, 1, 1, 15, 21, tzinfo=UTC)
HOME, AWAY = 33, 40


def sheet(n: int, team: int = HOME, name: str | None = None, **values: Any) -> PlayerStatsRef:
    said: dict[str, Any] = {"minutes": 30, "rating": Decimal("7.1"), "passes_total": n, "goals": 0, "is_captain": False} | values
    return PlayerStatsRef(provider_fixture_id=1001, provider_team_id=team, provider_player_id=n, name=name or f"P {n}", values=said, extras={})


def match(*sheets: PlayerStatsRef, positions: dict[int, str | None] | None = None) -> FixtureDetail:
    squad = tuple(LineupPlayerRef(provider_player_id=n, name=f"P {n}", number=n, position=p, grid=None, is_starter=True)
                  for n, p in (positions or {}).items())
    lineups = (LineupRef(provider_fixture_id=1001, provider_team_id=HOME, formation="4-4-2", provider_coach_id=None, coach_name=None, players=squad),)
    return FixtureDetail(provider_fixture_id=1001, stats=(), events=(), lineups=lineups if squad else (), players=sheets,
                         blocks_present=frozenset({"players", "lineups"} if squad else {"players"}))


def read(db: psycopg.Connection, seed: Seed, h: str, minute: float, detail: FixtureDetail, *, playing: bool = True) -> DetailReport:
    at = T0 + timedelta(minutes=minute)
    db.execute("INSERT INTO raw.ingestion_payloads (hash, run_id, endpoint, params, fetched_at, http_status, file_path, bytes) "
               "VALUES (%s, %s, '/fixtures', '{}', %s, 200, %s, 1) ON CONFLICT DO NOTHING", (h, seed.run_id, at, h))
    return apply_fixture_details(db, [detail], payload_hash=h, fetched_at=at, playing={1001} if playing else set())


def sheets(db: psycopg.Connection, seed: Seed) -> dict[int, tuple[Any, ...]]:
    """Each player's sheet and the answer it comes from."""
    rows = db.execute("SELECT provider_player_id, player_name, team_side, minutes, passes_total, payload_hash, fetched_at "
                      "FROM core.fixture_player_stats WHERE fixture_id = %s", (seed.fixture_id,)).fetchall()
    assert all(r[6] == T0 + timedelta(minutes=minute_of(r[5])) for r in rows), "the instant is the one of the answer it names"
    return {int(r[0]): tuple(r[1:6]) for r in rows}


def minute_of(h: str) -> float:
    return float(h.removeprefix("m"))


def people(db: psycopg.Connection) -> dict[int, tuple[Any, ...]]:
    return {int(r[0]): tuple(r[1:]) for r in
            db.execute("SELECT provider_player_id, name, position, source_payload_hash FROM core.players WHERE provider_player_id < 100").fetchall()}


def test_only_the_sheets_that_changed_are_written(db: psycopg.Connection, seed: Seed) -> None:
    read(db, seed, "m0", 0, match(sheet(1), sheet(2), sheet(3), sheet(7, AWAY)))
    report = read(db, seed, "m1", 1, match(sheet(1), sheet(2, passes_total=9), sheet(3, AWAY), sheet(7, AWAY, name="Seven"), sheet(8)))
    assert sheets(db, seed) == {1: ("P 1", "home", 30, 1, "m0"), 2: ("P 2", "home", 30, 9, "m1"), 3: ("P 3", "away", 30, 3, "m1"),
                                7: ("Seven", "away", 30, 7, "m1"), 8: ("P 8", "home", 30, 8, "m1")}
    assert report.player_rows == 4
    # what the answer carried is told whole: it is the answer that is counted, not what had to be written
    row = db.execute("SELECT rows_written, payload_hash FROM core.fixture_detail_coverage WHERE fixture_id = %s AND dataset = 'player_statistics'",
                     (seed.fixture_id,)).fetchone()
    assert row == (5, "m1")


def test_the_match_s_trail_names_the_answer_that_wrote_last(db: psycopg.Connection, seed: Seed) -> None:
    """The console shows one answer and its instant for all the sheets of a match: they are of the same one."""
    for n in range(6):
        read(db, seed, f"m{n}", n, match(*(sheet(p, minutes=30 + n if p == n else 30) for p in range(1, 7))))
    trail = {d["kind"]: d for d in detail_counts(db, seed.fixture_id)}["player_stats"]
    assert (trail["n"], trail["payload_hash"], trail["at"]) == (6, "m5", T0 + timedelta(minutes=5))


def test_a_figure_that_goes_away_or_comes_back_is_a_change(db: psycopg.Connection, seed: Seed) -> None:
    read(db, seed, "m0", 0, match(sheet(1, saves=2), sheet(2)))
    read(db, seed, "m1", 1, match(sheet(1), sheet(2, saves=0)))
    rows = db.execute("SELECT provider_player_id, saves, payload_hash FROM core.fixture_player_stats WHERE fixture_id = %s ORDER BY 1", (seed.fixture_id,))
    assert [tuple(r) for r in rows] == [(1, None, "m1"), (2, 0, "m1")]


def test_the_reading_that_ends_the_match_writes_every_sheet(db: psycopg.Connection, seed: Seed) -> None:
    """Who asks which matches' statistics arrived lately (``stats.recalc``, ``people.side_corrections``) asks these rows when it was."""
    same = match(sheet(1), sheet(2), positions={1: "G", 2: "D"})
    read(db, seed, "m0", 0, same)
    read(db, seed, "m1", 1, same)
    assert {s[-1] for s in sheets(db, seed).values()} == {"m0"} == {p[-1] for p in people(db).values()}
    assert read(db, seed, "m2", 2, same, playing=False).player_rows == 2
    assert {s[-1] for s in sheets(db, seed).values()} == {"m2"} == {p[-1] for p in people(db).values()}


def test_an_answer_from_before_stays_out_though_the_last_one_wrote_no_sheet(db: psycopg.Connection, seed: Seed) -> None:
    read(db, seed, "m0", 0, match(sheet(1)))
    read(db, seed, "m2", 2, match(sheet(1)))
    late = read(db, seed, "m1", 1, match(sheet(1, passes_total=50)))
    assert (late.stale, late.player_rows) == (1, 0)
    assert sheets(db, seed) == {1: ("P 1", "home", 30, 1, "m0")}


def test_a_player_twice_in_one_answer_keeps_the_last_sheet(db: psycopg.Connection, seed: Seed) -> None:
    """The provider gives the number 0 to every player it does not know: several in one match."""
    twice = match(sheet(0, name="A"), sheet(2), sheet(0, name="B"))
    for minute in (0, 1):
        read(db, seed, f"m{minute}", minute, twice)
        assert sheets(db, seed) == {0: ("B", "home", 30, 0, "m0"), 2: ("P 2", "home", 30, 2, "m0")}


def test_a_name_is_written_when_it_changes_and_once_an_hour(db: psycopg.Connection, seed: Seed) -> None:
    read(db, seed, "m0", 0, match(positions={1: "G", 2: "D", 3: None}))
    read(db, seed, "m1", 1, match(positions={1: "G", 2: "M", 3: None}))
    assert people(db) == {1: ("P 1", "G", "m0"), 2: ("P 2", "M", "m1"), 3: ("P 3", None, "m0")}
    read(db, seed, "m2", 2, match(sheet(1, name="One"), sheet(2), positions={3: "F"}))
    assert people(db) == {1: ("One", "G", "m2"), 2: ("P 2", "M", "m1"), 3: ("P 3", "F", "m2")}, "an answer without the position keeps the one known"
    read(db, seed, "m61.5", 61.5, match(sheet(1, name="One"), sheet(2), positions={3: "F"}))
    assert people(db) == {1: ("One", "G", "m2"), 2: ("P 2", "M", "m61.5"), 3: ("P 3", "F", "m2")}


@pytest.mark.parametrize("playing", [True, False])
def test_a_minute_without_changes_costs_no_order_per_player(db: psycopg.Connection, seed: Seed, monkeypatch: pytest.MonkeyPatch, playing: bool) -> None:
    same = match(*(sheet(n) for n in range(1, 21)), positions=dict.fromkeys(range(1, 21), "M"))
    read(db, seed, "m0", 0, same)
    rows: list[int] = []
    real = psycopg.Cursor.executemany

    def counted(self: Any, query: Any, params: Any, **kw: Any) -> Any:
        params = list(params)
        if "core.fixture_player_stats" in str(query) or "core.players" in str(query):
            rows.append(len(params))
        return real(self, query, params, **kw)

    monkeypatch.setattr(psycopg.Cursor, "executemany", counted)
    read(db, seed, "m1", 1, replace(same), playing=playing)
    assert rows == ([] if playing else [20, 20])
