"""IA-512, in the database: a competition is found by any of the names of its sheet. The provider calls the Belgian cup «Cup» and the Scottish one
«FA Cup», and on 22-dec-2026 «copa de belgica» found the Jupiler Pro League."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import psycopg
import pytest

from fbi.api.services import search_v2 as service
from fbi.competitions import sheet
from tests.integration.helpers import scalar

pytestmark = pytest.mark.integration

LEAGUES = {147: ("Cup", "Belgium", "cup", "domestic_cup"), 144: ("Jupiler Pro League", "Belgium", "league", "domestic_league"),
           181: ("FA Cup", "Scotland", "cup", "domestic_cup"), 45: ("FA Cup", "England", "cup", "domestic_cup"),
           48: ("League Cup", "England", "cup", "domestic_cup"), 556: ("Super Cup", "Spain", "cup", "domestic_cup"),
           547: ("Super Cup", "Italy", "cup", "domestic_cup")}


@pytest.fixture
def ids(migrated_database: str) -> Iterator[tuple[psycopg.Connection[Any], dict[int, int]]]:
    with psycopg.connect(migrated_database) as conn:
        found = {league: int(scalar(conn.execute(
            "INSERT INTO core.competitions (provider_league_id, name, country, type, entity_scope, competition_type, is_tracked) "
            "VALUES (%s, %s, %s, %s, 'club', %s, true) ON CONFLICT (provider_league_id) DO UPDATE SET name = EXCLUDED.name, "
            "country = EXCLUDED.country RETURNING id", (league, *row)))) for league, row in LEAGUES.items()}
        conn.execute("REFRESH MATERIALIZED VIEW core.search_entries")
        yield conn, found
        conn.rollback()


@pytest.mark.parametrize(("typed", "league", "matched"), [
    ("copa de belgica", 147, "Copa de Bélgica"), ("croky", 147, "Croky Cup"), ("beker van belgie", 147, "Coupe de Belgique / Beker van België"),
    ("scottish cup", 181, "Scottish Cup"), ("carabao cup", 48, "Carabao Cup"), ("efl cup", 48, "EFL Cup"),
    ("supercopa de españa", 556, "Supercopa de España"), ("supercoppa", 547, "Supercoppa Italiana")])
def test_a_competition_is_found_by_any_name_of_its_sheet(ids: tuple[psycopg.Connection[Any], dict[int, int]], typed: str, league: int,
                                                         matched: str) -> None:
    db, of = ids
    hits = service.build(db, typed).groups.competitions.items
    assert hits and (hits[0].id, hits[0].matched) == (of[league], matched), [(h.label, h.sublabel, h.matched) for h in hits]
    assert (hits[0].label, hits[0].sublabel) == LEAGUES[league][:2], "the page's own name and its country: the web words them"


def test_the_provider_s_own_name_still_finds_it_and_each_is_told_once(ids: tuple[psycopg.Connection[Any], dict[int, int]]) -> None:
    db, of = ids
    hits = service.build(db, "fa cup").groups.competitions.items
    assert {of[45], of[181]} <= {h.id for h in hits} and len({h.id for h in hits}) == len(hits)
    assert not service.build(db, "xqzvw").groups.competitions.items


def test_every_name_of_the_sheets_goes_with_the_query() -> None:
    names = service.sheet_names()
    entries = sheet.loaded().by_id
    assert len(names) == sum(1 + len(e.aka) for e in entries.values()) and sum(official for _l, _n, official in names) == len(entries) == 200
