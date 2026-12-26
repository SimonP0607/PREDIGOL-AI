"""IA-553 on a real database: the collector of the web keeps who the player of a fact is (by the two squads of the match) and stores
the fact under HIS team when the extractor wrote it under the other one; a fact about no player, and a match without squads, are stored
exactly as they always were. No network and no key: the search is a function and the extractor a ``FakeProvider``. The world has the
squads: Delantero Uno and Portero Uno play for Alfa FC (home), Extremo Dos for Beta FC (away)."""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import timedelta
from typing import Any

import psycopg
import pytest

from fbi.ai import web_players
from fbi.ai.evidence import EvidenceIn
from fbi.ai.prompts import EXTRACT_VERSION
from fbi.ai.providers.base import JsonRequest
from fbi.ai.providers.fake import FakeProvider

from .conftest import Seed
from .test_ai_research_entities import AT, STRIKER, WINGER, World, build
from .test_web_fact_schema_writer import DATED, UNDATED, collect, rights, rows

pytestmark = pytest.mark.integration
H = timedelta(hours=1)


@pytest.fixture()
def world(db: psycopg.Connection[Any], seed: Seed) -> Iterator[World]:
    yield build(db, kickoff_a=AT + timedelta(hours=20))


def extractor(*said: tuple[str, dict[str, Any]]) -> FakeProvider:
    """v1's extractor, scripted: of each page (by its title) the item said of it."""
    def items(r: JsonRequest) -> dict[str, Any]:
        ids = {x["title"]: x["id"] for x in json.loads(r.user)["results"]}
        return {"items": [item | {"result_id": ids[title], "published_at": None} for title, item in said if title in ids]}
    return FakeProvider(items, name="anthropic")


OWN = {"side": "home", "player": "Delantero Uno", "kind": "injury", "assertion": "out", "claim": "Delantero Uno no jugará por lesión."}
WRONG_SIDE = {"side": "home", "player": "Extremo Dos", "kind": "doubtful", "assertion": "doubtful",
              "claim": "Extremo Dos es duda para el partido por un golpe."}
NAMED = {"side": "home", "player": "Extremo Dos", "kind": "injury", "assertion": "out", "claim": "Extremo Dos, del Alfa FC, es baja por lesión."}
COACH = {"side": "home", "player": "Extremo Dos", "kind": "coach", "assertion": "info", "claim": "Extremo Dos dirigirá al equipo."}


def test_the_player_is_kept_beside_the_fact_and_a_fact_of_the_other_squad_goes_to_his_team(world: World) -> None:
    out = collect(world, [DATED, UNDATED], extractor((DATED.title, OWN), (UNDATED.title, WRONG_SIDE)))
    assert (out.created, out.identified, out.moved) == (2, 2, 1)
    got = {r["source_url"]: r for r in rows(world.db, world.a)}
    own, moved = got[DATED.url], got[UNDATED.url]
    assert (own["team_id"], own["story_key"]) == (world.alfa, f"web:{world.a}:home:delantero uno:injury:out")
    assert own["attributes"]["squad_player_id"] == STRIKER and "side_as_written" not in own["attributes"]
    assert (moved["team_id"], moved["story_key"]) == (world.beta, f"web:{world.a}:away:extremo dos:doubtful:doubtful"), "under HIS team"
    assert (moved["attributes"]["squad_player_id"], moved["attributes"]["side_as_written"]) == (WINGER, "home")
    assert moved["claim"] == WRONG_SIDE["claim"] and moved["provider_player_id"] is None, "what it says is the same, and no rule reads the id yet"


def test_a_sentence_that_names_the_written_team_and_a_fact_about_a_coach_stay_as_they_were_written(world: World) -> None:
    out = collect(world, [DATED, UNDATED], extractor((DATED.title, NAMED), (UNDATED.title, COACH)))
    assert (out.created, out.identified, out.moved) == (2, 0, 0)
    for row in rows(world.db, world.a):
        assert row["team_id"] == world.alfa and "squad_player_id" not in row["attributes"] and "side_as_written" not in row["attributes"]


def test_without_squads_the_fact_is_stored_exactly_as_it_always_was(world: World) -> None:
    world.db.execute("DELETE FROM core.squad_members WHERE team_id = ANY(%s)", ([world.alfa, world.beta],))
    out = collect(world, [DATED], extractor((DATED.title, OWN)))
    assert (out.created, out.identified, out.moved) == (1, 0, 0)
    (row,) = rows(world.db, world.a)
    plain = EvidenceIn(
        fixture_id=world.a, team_id=world.alfa, kind="injury", claim=OWN["claim"], origin="web", source_name="www.elespectador.com", retrieved_at=AT,
        source_url=DATED.url, published_at=AT - 5 * H, story_key=f"web:{world.a}:home:delantero uno:injury:out", assertion="out",
        attributes={"player_name": "Delantero Uno", "result_title": DATED.title, "extract_version": EXTRACT_VERSION, "query_bucket": "early"}
        | rights(world.db, DATED.url, "injury"))  # IA-561: what may be done with its source is kept beside every fact of the web
    assert (row["story_key"], row["content_hash"]) == (plain.story_key, plain.content_hash()), "the hash of before: nothing of IA-553 in it"


def test_the_squads_are_read_as_they_are_stored(world: World) -> None:
    known = web_players.load(world.db, home=(world.alfa, "Alfa FC"), away=(world.beta, "Beta FC"), competition=None)
    assert known.members == {world.alfa: frozenset({STRIKER, 91002}), world.beta: frozenset({WINGER})}
    assert web_players.place("Extremo Dos", "Extremo Dos es duda.", side="away", known=known).player_id == WINGER
    assert web_players.place("Extremo Dos", "Extremo Dos es duda.", side="home", known=known).moved
