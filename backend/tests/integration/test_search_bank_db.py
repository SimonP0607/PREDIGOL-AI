"""IA-269 over a real database: what a match's search found reaches the news store, linked to the match and its teams, under the source
policy; the switch off writes nothing."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.analyst.search import SearchResult
from fbi.news import search_bank
from tests.integration.test_news_pipeline_db import pol

from .conftest import Seed

pytestmark = pytest.mark.integration
AT = datetime(2031, 3, 3, 17, 22, tzinfo=UTC)


def result(domain: str, path: str, title: str) -> SearchResult:
    return SearchResult(url=f"https://{domain}/{path}", title=title, publisher=domain.split(".")[0], published_at="2031-03-03T08:00:00Z",
                        retrieved_at=AT.isoformat(), snippet="")


def test_found_pages_are_kept_linked_and_the_policy_decides(db: psycopg.Connection[Any], seed: Seed) -> None:
    fid = db.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at) "
                     "VALUES (8770001, %s, %s, %s, %s) RETURNING id, kickoff_at, home_team_id, away_team_id",
                     (seed.season_id, seed.home_team_id, seed.away_team_id, AT + timedelta(hours=26))).fetchone()
    assert fid is not None
    fixture = {"id": fid[0], "kickoff_at": fid[1], "home_team_id": fid[2], "away_team_id": fid[3]}
    found = [result("oficial.ejemplo.invalid", "previa", "Previa: Norte contra Sur"),
             result("oficial.ejemplo.invalid", "previa", "Previa: Norte contra Sur"),  # the same page twice is one row
             result("radio.ejemplo.invalid", "rueda", "Rueda de prensa del técnico del Sur"),
             result("bloqueado.ejemplo.invalid", "x", "Algo"),
             result("apuestas.ejemplo.invalid", "pronostico", "Pronóstico Norte Sur")]
    assert search_bank.bank(db, found, fixture=fixture, at=AT, policy=pol(), mode_word="off") == {}
    counts = search_bank.bank(db, found, fixture=fixture, at=AT, policy=pol(), mode_word="shadow")
    assert counts.get("created", 0) >= 1 and counts.get("refused", 0) >= 1 and sum(counts.values()) == 4
    rows = db.execute("SELECT i.id, i.found_via FROM news.items i WHERE i.written_by = %s AND i.seen_at = %s", (search_bank.VERSION, AT)).fetchall()
    assert rows and all(r[1] == "search" for r in rows) and len(rows) == counts.get("created", 0)
    links = db.execute("SELECT entity_type, entity_id FROM news.item_entities WHERE item_id = %s ORDER BY entity_type, entity_id", (rows[0][0],)).fetchall()
    assert ("fixture", fixture["id"]) in links and ("team", seed.home_team_id) in links and ("team", seed.away_team_id) in links
    again = search_bank.bank(db, found, fixture=fixture, at=AT + timedelta(hours=1), policy=pol(), mode_word="shadow")
    assert again.get("created", 0) == 0 and again.get("unchanged", 0) == counts.get("created", 0), "found again: nothing new"
