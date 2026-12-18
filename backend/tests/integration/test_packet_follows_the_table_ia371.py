"""IA-371: a match's packet is built again when the table of its season moved after it was built - another match of the league
ended - and not only on its cadence (three hours for a match more than a day away, one hour within the day). Measured in production
on 13-dic-2026: a packet took 49 minutes on average to take a table with new matches (90 % within 109 minutes, the longest 184), and
for that long the reading and the chronicle gave the place from before those results.

Pinned here: what ``tables_read`` reads (the table the newest packet was built with, the newest table of the season by the cycle's
moment), that ``_free`` builds a packet whose table moved inside its cadence and only once for the same table, that a packet with
no table, or with nothing newer, keeps its cadence, and that a stored packet whose sources are not a list does not stop the cycle."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any, cast

import psycopg
import pytest

import fbi.ai.cycle as cy
import fbi.ai.packet as pk
from tests.integration.conftest import Seed

AT = datetime(2026, 9, 14, 12, 0, tzinfo=UTC)
"""The cycle's moment: the seeded match kicks off on 15-sep at 19:00, 31 hours away (the three-hour cadence)."""
KICKOFF = datetime(2026, 9, 15, 19, 0, tzinfo=UTC)
T1 = AT - timedelta(hours=2)
"""The table the packet is built with."""
T2 = AT - timedelta(minutes=20)
"""A newer table: another match of the league ended."""


class _Builder:
    """Counts the builds the cycle asks for; builds nothing (``_free`` stops there)."""

    def __init__(self) -> None:
        self.calls: list[int] = []

    def build(self, fixture_id: int, *, at: datetime, extra_keys: Any = None) -> None:
        self.calls.append(fixture_id)


def _table(db: psycopg.Connection, seed: Seed, at: datetime, home_played: int) -> None:
    for team, rank, played in ((seed.home_team_id, 1, home_played), (seed.away_team_id, 2, 3)):
        db.execute(
            "INSERT INTO core.standings (competition_season_id, team_id, snapshot_at, rank, points, played, wins, draws, losses, "
            "goals_for, goals_against) VALUES (%s, %s, %s, %s, %s, %s, %s, 0, 0, %s, 0)",
            (seed.season_id, team, at, rank, 3 * played, played, played, played))


def _packet(db: psycopg.Connection, seed: Seed, *, as_of: datetime, sources: Any) -> None:
    pk.store_packet(db, pk.Packet(seed.fixture_id, as_of, {"standings": {"home": {"rank": 1}}}, sources=sources), built_at=as_of)


@pytest.fixture(autouse=True)
def _fresh(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cy, "_table_seen", {})
    monkeypatch.setattr(pk, "_reused_at", {})
    monkeypatch.setenv(pk.STABLE_STORE_SWITCH, "off")


def _free(db: psycopg.Connection, seed: Seed, builder: _Builder, *, at: datetime, newest: datetime) -> cy.CycleReport:
    report = cy.CycleReport()
    table = cy.tables_read(db, [seed.fixture_id], at=at).get(seed.fixture_id)
    cy._free(db, cast(Any, None), report, seed.fixture_id, KICKOFF, [], cast(Any, builder), {seed.fixture_id: newest}, at=at,
             table=table)
    return report


def test_the_table_a_packet_was_built_with_and_the_newest_of_its_season(db: psycopg.Connection, seed: Seed) -> None:
    _table(db, seed, T1, 3)
    _table(db, seed, T2, 4)
    _packet(db, seed, as_of=AT - timedelta(hours=1), sources=[{"block": "schedule", "as_of": T1.isoformat()},
                                                              {"block": "standings", "table": "core.standings", "as_of": T1.isoformat()}])
    read = cy.tables_read(db, [seed.fixture_id], at=AT)
    assert read == {seed.fixture_id: cy.TableRead(used=T1, newest=T2)}
    assert cy.tables_read(db, [seed.fixture_id], at=T2 - timedelta(minutes=1)) == {seed.fixture_id: cy.TableRead(used=T1, newest=T1)}, (
        "a table stored after the cycle's moment is not the newest it knows")
    assert cy.tables_read(db, [], at=AT) == {}


def test_a_packet_whose_table_moved_is_built_again_inside_its_cadence_once_for_that_table(db: psycopg.Connection, seed: Seed) -> None:
    _table(db, seed, T1, 3)
    built = AT - timedelta(hours=1)
    _packet(db, seed, as_of=built, sources=[{"block": "standings", "as_of": T1.isoformat()}])
    builder = _Builder()

    report = _free(db, seed, builder, at=AT, newest=built)
    assert builder.calls == [] and report.counts["packets_not_due"] == 1, "nothing newer: the three-hour cadence, as before"

    _table(db, seed, T2, 4)
    report = _free(db, seed, builder, at=AT, newest=built)
    assert builder.calls == [seed.fixture_id] and report.counts["packets_table_moved"] == 1, (
        "a newer table of its season: built an hour into its three-hour cadence")

    report = _free(db, seed, builder, at=AT + timedelta(minutes=15), newest=built)
    assert builder.calls == [seed.fixture_id] and report.counts["packets_not_due"] == 1, (
        "the same table does not ask again (a build whose rows did not change is the stored packet, which still names T1)")

    t3 = AT + timedelta(minutes=20)
    _table(db, seed, t3, 5)
    report = _free(db, seed, builder, at=AT + timedelta(minutes=30), newest=built)
    assert builder.calls == [seed.fixture_id] * 2 and report.counts["packets_table_moved"] == 1, "a table newer still: once more"

    report = _free(db, seed, builder, at=built + timedelta(hours=3), newest=built)
    assert builder.calls == [seed.fixture_id] * 3 and report.counts["packets_table_moved"] == 0, (
        "past its cadence it is built as before, and not counted as a move")


def test_a_packet_without_a_table_keeps_its_cadence(db: psycopg.Connection, seed: Seed) -> None:
    _table(db, seed, T1, 3)
    _table(db, seed, T2, 4)
    built = AT - timedelta(hours=1)
    _packet(db, seed, as_of=built, sources=[{"block": "schedule", "as_of": T1.isoformat()}])
    builder = _Builder()
    assert cy.tables_read(db, [seed.fixture_id], at=AT) == {seed.fixture_id: cy.TableRead(used=None, newest=T2)}
    report = _free(db, seed, builder, at=AT, newest=built)
    assert builder.calls == [] and report.counts["packets_not_due"] == 1, (
        "no table fitted the match when it was built: a new table of its season is not its table")


def test_stored_sources_that_are_not_a_list_do_not_stop_the_cycle(db: psycopg.Connection, seed: Seed) -> None:
    _table(db, seed, T2, 4)
    _packet(db, seed, as_of=AT - timedelta(hours=1), sources=cast(Any, {"block": "standings", "as_of": T1.isoformat()}))
    assert cy.tables_read(db, [seed.fixture_id], at=AT) == {seed.fixture_id: cy.TableRead(used=None, newest=T2)}


def test_a_failed_read_leaves_every_match_on_its_cadence_and_undoes_nothing(db: psycopg.Connection, seed: Seed,
                                                                           monkeypatch: pytest.MonkeyPatch) -> None:
    db.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (990371, 'Kept')")
    monkeypatch.setattr(cy, "TABLES_SQL", "SELECT no_such_column FROM ai.match_packets")
    assert cy.tables_read(db, [seed.fixture_id], at=AT) == {}
    assert db.execute("SELECT count(*) FROM core.teams WHERE provider_team_id = 990371").fetchone() == (1,), (
        "the cycle's own work before the read is still there: the read failed inside a savepoint")


@pytest.mark.parametrize(("used", "newest", "seen", "moved"), [
    (None, T2, None, False),
    (T1, None, None, False),
    (T1, T1, None, False),
    (T2, T1, None, False),
    (T1, T2, None, True),
    (T1, T2, T2, False),
    (T1, T2 + timedelta(minutes=5), T2, True),
])
def test_table_moved(used: datetime | None, newest: datetime | None, seen: datetime | None, moved: bool) -> None:
    if seen is not None:
        cy._table_seen[7] = seen
    assert cy.table_moved(7, cy.TableRead(used=used, newest=newest)) is moved
    assert cy.table_moved(7, None) is False
