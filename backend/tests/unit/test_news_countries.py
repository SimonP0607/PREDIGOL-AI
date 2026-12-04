"""IA-269 (second audit, C-16): one name per country in the news store - the directory's Spanish and the provider's English are the same
country. Pure."""

from __future__ import annotations

from datetime import UTC, datetime

from fbi.competitions import country_names as countries
from fbi.news import classify
from fbi.news.grouping import ItemSignal

AT = datetime(2026, 12, 4, tzinfo=UTC)


def test_spanish_and_english_names_are_one_country() -> None:
    for name in ("España", "espana", "ESPAÑA", " Spain ", "Spain"):
        assert countries.canonical(name) == "Spain", name
    assert countries.canonical("Estados Unidos") == countries.canonical("United States") == "USA"
    assert countries.canonical("Arabia Saudita") == countries.canonical("Saudi-Arabia") == "Saudi-Arabia"
    assert countries.canonical("Corea del Sur") == "South-Korea" and countries.canonical("Inglaterra") == "England"
    assert countries.canonical("Colombia") == "Colombia" and countries.canonical("Atlantis") == "Atlantis", "unknown: kept, never guessed"
    assert countries.canonical(None) == "" and countries.canonical("  ") == ""


def test_a_story_of_the_directory_and_one_of_a_team_get_the_same_country() -> None:
    no_team = ItemSignal(1, "a" * 64, "b" * 64, "a.example", AT, title="Titular")
    assert classify.country([no_team], {}, ["España"]) == "Spain"
    team = ItemSignal(2, "c" * 64, "d" * 64, "b.example", AT, title="Titular", teams=frozenset({7}))
    assert classify.country([team], {7: classify.TeamFacts("Spain", False)}) == "Spain"
    assert classify.country([no_team], {}, ["España", "Spain"]) == "Spain", "two spellings of one country agree"
    assert classify.country([no_team], {}, ["España", "Colombia"]) == classify.INTERNATIONAL


def test_the_blockers_of_the_ingestion_are_said_with_their_count() -> None:
    from fbi.api.services.news_coverage import blockers

    reads = [{"outcome": "would_read", "reason": "not_authorised:verificada_pendiente_derechos", "reads": 5454, "sources": 103},
             {"outcome": "read", "reason": "", "reads": 83, "sources": 2},
             {"outcome": "robots", "reason": "robots_unreadable:301", "reads": 1, "sources": 1}]
    got = blockers(reads)
    assert [b["code"] for b in got] == ["firma_del_dueno_d4", "robots"] and got[0]["sources"] == 103 and "D4" in got[0]["es"]
    assert got[1]["reasons"] == ["robots_unreadable:301"] and blockers(reads[1:2]) == []
