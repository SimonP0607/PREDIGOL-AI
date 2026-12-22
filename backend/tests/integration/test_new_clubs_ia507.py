"""IA-507: the clubs that appeared in a match and nobody has described are asked for every day, once each, after the catalogue."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.core.errors import ProviderError
from fbi.ingestion import new_clubs
from fbi.ingestion.catalogue_refresh import refresh_catalogue
from fbi.ingestion.ledger import RunCounters, RunLedger
from fbi.providers.api_football.details import iter_coverage
from fbi.providers.base import RawResponse
from tests.integration.conftest import Seed
from tests.integration.helpers import scalar

NOW = datetime(2026, 12, 22, 0, 29, tzinfo=UTC)
BOCA, OLD, GHOST, SILENT = 81460, 81461, 81462, 81463


def said(club: int, name: str, **team: Any) -> dict[str, Any]:
    return {"get": "teams", "parameters": {"id": str(club)}, "response": [{
        "team": {"id": club, "name": name, "code": "BOC", "country": "Colombia", "founded": 1961, "national": False,
                 "logo": f"https://media.api-sports.io/football/teams/{club}.png", **team},
        "venue": {"id": 81900, "name": "Pascual Guerrero", "city": "Cali", "capacity": 33130, "surface": "grass", "address": None, "image": None}}]}


class Provider:
    """/teams by id: what each club says, nothing for one it does not know, and a refusal on demand."""

    def __init__(self, clubs: dict[int, dict[str, Any]], refuse: int | None = None) -> None:
        self.clubs, self.refuse, self.asked = clubs, refuse, list[int]()

    async def fetch_raw(self, endpoint: str, params: dict[str, Any]) -> RawResponse:
        club = int(params["id"])
        self.asked.append(club)
        assert endpoint == "/teams"
        if club == self.refuse:
            raise ProviderError("out of requests")
        body = self.clubs.get(club, {"get": "teams", "parameters": {"id": str(club)}, "response": []})
        return RawResponse(endpoint=endpoint, params={"id": str(club)}, fetched_at=NOW, http_status=200, results_count=len(body["response"]),
                           payload_hash=f"teams-{club}", file_path=f"teams/{club}", bytes_written=1, body=body)

    async def fetch_coverage(self, *, league_id: int | None = None) -> Any:
        body: dict[str, Any] = {"response": []}
        return list(iter_coverage(body)), RawResponse(endpoint="/leagues", params={}, fetched_at=NOW, http_status=200, results_count=0,
                                                      payload_hash="leagues-ia507", file_path="leagues", bytes_written=1, body=body)


@pytest.fixture()
def conn(migrated_database: str, seed: Seed) -> Iterator[psycopg.Connection[Any]]:
    with psycopg.connect(migrated_database) as c:
        yield c
        c.rollback()


@pytest.fixture()
def clubs(conn: psycopg.Connection[Any], seed: Seed) -> Iterator[dict[int, int]]:
    """Four clubs a match has named and nobody has described: one plays tomorrow, one played a year ago and two have no match."""
    conn.execute("UPDATE core.teams SET is_national = false WHERE is_national IS NULL")
    ids = {c: int(scalar(conn.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (%s, %s) RETURNING id", (c, f"club {c}"))))
           for c in (GHOST, OLD, SILENT, BOCA)}
    for number, (club, at) in enumerate(((OLD, NOW - timedelta(days=365)), (BOCA, NOW + timedelta(days=1)))):
        conn.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at) "
                     "VALUES (%s, %s, %s, %s, %s)", (814600 + number, seed.season_id, ids[club], seed.away_team_id, at))
    conn.commit()
    yield ids
    conn.rollback()
    conn.execute("DELETE FROM core.fixtures WHERE provider_fixture_id BETWEEN 814600 AND 814609")
    conn.execute("DELETE FROM core.teams WHERE id = ANY(%s)", (list(ids.values()),))
    conn.execute("DELETE FROM core.venues WHERE provider_venue_id = 81900")
    conn.execute("DELETE FROM raw.ingestion_payloads WHERE hash LIKE 'teams-814%' OR hash = 'leagues-ia507'")
    conn.execute("DELETE FROM raw.ingestion_runs WHERE job_type = 'catalogue_refresh'")
    conn.commit()


async def round_of(conn: psycopg.Connection[Any], provider: Provider, **kw: Any) -> tuple[RunCounters, str]:
    ledger, counters = RunLedger(conn), RunCounters()
    run_id = ledger.open("catalogue_refresh", params={}, scheduled_for=NOW)
    note = await new_clubs.describe(conn, provider, ledger, run_id, counters, at=NOW, **kw)
    ledger.close(run_id, counters)
    return counters, note


async def test_a_club_nobody_has_described_is_asked_for_once(conn: psycopg.Connection[Any], clubs: dict[int, int]) -> None:
    provider = Provider({BOCA: said(BOCA, "Boca Juniors de Cali"), OLD: said(OLD, "Old", founded=None), GHOST: said(GHOST, "Ghost")})
    counters, note = await round_of(conn, provider)
    assert provider.asked == [BOCA, OLD, GHOST, SILENT], "the one with the nearest match first, the ones with none last"
    row = conn.execute("SELECT t.name, t.country, t.logo_url, t.founded, t.is_national, v.name FROM core.teams t JOIN core.venues v ON v.id = t.venue_id "
                       "WHERE t.id = %s", (clubs[BOCA],)).fetchone()
    assert row == ("Boca Juniors de Cali", "Colombia", f"https://media.api-sports.io/football/teams/{BOCA}.png", 1961, False, "Pascual Guerrero")
    assert (counters.api_calls, counters.payloads_stored, counters.rows_updated, counters.errors) == (4, 4, 3, [])
    assert note == f"3 of 4 clubs described; nothing said of {SILENT} club {SILENT}"
    again = Provider({})
    assert (await round_of(conn, again))[1].startswith("0 of 1") and again.asked == [SILENT], "only what is still not known"


async def test_the_round_has_a_limit_and_a_refusal_ends_it(conn: psycopg.Connection[Any], clubs: dict[int, int]) -> None:
    one = Provider({})
    await round_of(conn, one, limit=1)
    assert one.asked == [BOCA]
    refused = Provider({BOCA: said(BOCA, "Boca Juniors de Cali")}, refuse=OLD)
    counters, note = await round_of(conn, refused)
    assert refused.asked == [BOCA, OLD] and counters.errors == [f"/teams id {OLD}: out of requests"] and note == "1 of 4 clubs described"
    assert conn.execute("SELECT country FROM core.teams WHERE id = %s", (clubs[BOCA],)).fetchone() == ("Colombia",), "what was told before stays"


async def test_the_daily_catalogue_asks_for_them_and_never_fails_for_them(conn: psycopg.Connection[Any], clubs: dict[int, int],
                                                                          monkeypatch: pytest.MonkeyPatch) -> None:
    provider = Provider({c: said(c, f"Club {c}") for c in clubs})
    counters = await refresh_catalogue(conn, provider, at=NOW)
    assert counters.api_calls == 5 and not counters.errors
    notes = "SELECT notes FROM raw.ingestion_runs WHERE job_type = 'catalogue_refresh' ORDER BY id DESC LIMIT 1"
    assert str(scalar(conn.execute(notes))).endswith("; 4 of 4 clubs described")
    conn.execute("UPDATE core.teams SET is_national = NULL WHERE id = %s", (clubs[BOCA],))
    conn.commit()

    def broken(*_: Any, **__: Any) -> None:
        raise RuntimeError("no such column")

    monkeypatch.setattr(new_clubs, "apply_teams", broken)
    await refresh_catalogue(conn, provider, at=NOW)
    assert str(scalar(conn.execute(notes))).endswith("; clubs failed: RuntimeError")
    assert scalar(conn.execute(notes.replace("notes", "status", 1))) == "completed", "the catalogue is stored all the same"
