"""IA-509, on a database: a club out of season is in no calendar that is read; the daily catalogue writes its name of today all the same."""

from __future__ import annotations

from typing import Any

import psycopg
import pytest

from fbi.ingestion import catalogue_refresh, club_names
from fbi.ingestion.ledger import RunCounters


def named(db: psycopg.Connection[Any], provider_team_id: int) -> str:
    row = db.execute("SELECT name FROM core.teams WHERE provider_team_id = %s", (provider_team_id,)).fetchone()
    assert row is not None
    return str(row[0])


def test_the_right_name_is_written_once_and_only_over_the_wrong_one(db: psycopg.Connection) -> None:
    db.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (836, 'SHANGHAI SIPG'), (844, 'Shandong Taishan FC'), (1, 'Another')")
    assert club_names.apply(db) == 1
    assert (named(db, 836), named(db, 844), named(db, 1)) == ("Shanghai Port", "Shandong Taishan FC", "Another")
    assert club_names.apply(db) == 0


def test_a_name_never_costs_the_day_s_catalogue(monkeypatch: pytest.MonkeyPatch, db: psycopg.Connection) -> None:
    def broken(_conn: psycopg.Connection) -> int:
        raise club_names.ClubNamesError("the file does not read")

    counters = RunCounters()
    monkeypatch.setattr(club_names, "apply", broken)
    assert catalogue_refresh.name_clubs(db, counters) == "names failed: ClubNamesError" and counters.rows_updated == 0
    monkeypatch.setattr(club_names, "apply", lambda _conn: 31)
    assert catalogue_refresh.name_clubs(db, counters) == "31 clubs with their name of today" and counters.rows_updated == 31
    monkeypatch.setattr(club_names, "apply", lambda _conn: 0)
    assert catalogue_refresh.name_clubs(db, counters) == ""
