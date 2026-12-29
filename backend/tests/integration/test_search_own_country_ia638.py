"""The search of the page with the reader's country (C-10 1.2, IA-638), on a real database: in Colombia «nacional» is Atlético Nacional, «américa» the América de Cali, and
«boca» still the one of Buenos Aires; without a country, the order of always."""

from __future__ import annotations

from typing import Any

import psycopg
import pytest

from fbi.api.contracts.intelligence.search import SearchV2Private
from fbi.api.repositories import search_v2 as repo
from fbi.api.services import search_v2 as service
from tests.integration.helpers import scalar

pytestmark = pytest.mark.integration

LEAGUES = {"co": ("Colombia", 2), "co2": ("Colombia", 7), "co_w": ("Colombia", 2), "uy": ("Uruguay", 2), "pt": ("Portugal", 2), "py": ("Paraguay", 2), "mx": ("Mexico", 2),
           "br": ("Brazil", 1), "ar": ("Argentina", 1)}
TEAMS = {"verde": ("Atlético Nacional", "co", 40), "verde_w": ("Atlético Nacional W", "co_w", 30), "madeira": ("Nacional", "pt", 40), "bolso": ("Club Nacional", "uy", 40),
         "albo": ("Nacional", "py", 40), "escarlata": ("América de Cali", "co", 40), "aguilas": ("América", "mx", 40), "mineiro": ("América Mineiro", "br", 40),
         "boca": ("Boca Juniors", "ar", 60), "boca_cali": ("Boca Juniors de Cali", "co2", 40), "inter": ("Internacional de Bogotá", "co", 40)}


@pytest.fixture()
def teams(db: psycopg.Connection[Any]) -> dict[str, int]:
    """Each team with its league, and matches enough to be known."""
    seasons = {}
    for i, (key, (country, tier)) in enumerate(LEAGUES.items()):
        league = scalar(db.execute("INSERT INTO core.competitions (provider_league_id, name, country, type, entity_scope, competition_type, tier, is_tracked) "
                                   "VALUES (%s, %s, %s, 'league', 'club', 'domestic_league', %s, true) RETURNING id", (638_000 + i, f"Liga {key}", country, tier)))
        seasons[key] = scalar(db.execute("INSERT INTO core.competition_seasons (competition_id, season) VALUES (%s, 2026) RETURNING id", (league,)))
    rival = scalar(db.execute("INSERT INTO core.teams (provider_team_id, name, country) VALUES (638900, 'Rival', 'Ejemplandia') RETURNING id"))
    ids, n = {}, 0
    for i, (key, (name, league, matches)) in enumerate(TEAMS.items()):
        ids[key] = int(scalar(db.execute("INSERT INTO core.teams (provider_team_id, name, country) VALUES (%s, %s, %s) RETURNING id", (638_100 + i, name, LEAGUES[league][0]))))
        for m in range(matches):
            n += 1
            db.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at) "
                       "VALUES (%s, %s, %s, %s, now() - make_interval(days => %s))", (638_000_000 + n, seasons[league], ids[key], rival, m + 1))
    db.execute("REFRESH MATERIALIZED VIEW core.search_entries")
    return ids


def found(db: psycopg.Connection[Any], ids: dict[str, int], q: str, country: str | None = None) -> list[str]:
    by_id = {i: key for key, i in ids.items()}
    return [by_id[h.id] for h in service.build(db, q, country=country).groups.teams.items if h.id in by_id]


def test_the_team_of_the_reader_s_country_comes_first(db: psycopg.Connection[Any], teams: dict[str, int]) -> None:
    before = found(db, teams, "nacional")
    assert {"verde", "verde_w", "madeira", "bolso", "albo"} <= set(before) and before[0] in ("madeira", "albo"), "the ones called just so"
    for said in ("CO", "Colombia", "America/Bogota"):
        after = found(db, teams, "nacional", said)
        assert after == ["verde", *(k for k in before if k != "verde")], "it, and the others as they were: the women's side too"
    assert found(db, teams, "nacional", "UY")[0] == "bolso" and found(db, teams, "nacional", "PY")[0] == "albo"
    assert found(db, teams, "américa", "CO")[0] == "escarlata" and found(db, teams, "america", "MX")[0] == "aguilas" and found(db, teams, "america", "BR")[0] == "mineiro"


def test_not_one_of_another_division_nor_one_that_was_not_asked_for(db: psycopg.Connection[Any], teams: dict[str, int]) -> None:
    assert found(db, teams, "boca", "CO") == found(db, teams, "boca") == ["boca", "boca_cali"], "«boca» is the one of Buenos Aires in Colombia too"
    assert found(db, teams, "boca juniors de cali", "AR")[0] == "boca_cali"
    assert found(db, teams, "inter", "CO") == found(db, teams, "inter")


def test_without_a_country_or_with_one_nobody_knows_it_is_the_search_of_always(db: psycopg.Connection[Any], teams: dict[str, int]) -> None:
    def told(country: str | None) -> dict[str, Any]:
        said = service.build(db, "nacional", country=country).model_dump(mode="json")
        return {k: v for k, v in said.items() if k not in ("freshness", "index")}
    assert told("XX") == told(None) == told("") and "country" not in told(None)
    assert told("costa-rica") == told(None) | {"country": "CR"}, "a country with no team of that name"
    assert service.build(db, "nacional", country="colombia").country == "CO"


def test_its_matches_are_read_only_with_a_country_and_only_for_a_whole_word(db: psycopg.Connection[Any], teams: dict[str, int]) -> None:
    def plan(key: str, own: tuple[str, ...]) -> str:
        return "\n".join(r[0] for r in db.execute("EXPLAIN (ANALYZE, COSTS OFF, TIMING OFF, SUMMARY OFF) " + repo.ENTITIES_SQL, repo.asked(key, 8, own=own, first=2)).fetchall())

    def read(text: str) -> list[str]:
        return [line for line in text.splitlines() if " on fixtures f" in line and "never executed" not in line]
    assert read(plan("nacional", ())) == [] and read(plan("intern", ("colombia",))) == []
    assert len(read(plan("nacional", ("colombia",)))) == 1


def test_the_public_answer_says_whose_teams_went_first(db: psycopg.Connection[Any], teams: dict[str, int]) -> None:
    public = service.public_answer(db, "nacional", country="Colombia").model_dump(mode="json")
    assert public["country"] == "CO" and public["groups"]["teams"]["items"][0]["label"] == "Atlético Nacional" and "rank" not in public["groups"]["teams"]["items"][0]
    private = service.private_answer(db, "nacional", country="Colombia")
    assert isinstance(private, SearchV2Private)
    ranks = [h.rank for h in private.groups.teams.items]
    assert ranks == sorted(ranks, reverse=True), "the rank is what orders"
