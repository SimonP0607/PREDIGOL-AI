"""IA-552 on a real database: the collector of the web stores the sentence of a fact without the number of the search result it came
from and without what the page «does not say»; what the extractor wrote stays beside it; a clean sentence is stored exactly as it always
was; and the reader's card shows the same fact for a row stored before. No network and no key: the search is a function and the
extractor a ``FakeProvider``."""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import timedelta
from typing import Any

import psycopg
import pytest

from fbi.ai import claim_text, evidence
from fbi.ai.evidence import EvidenceIn
from fbi.ai.prompts import EXTRACT_VERSION
from fbi.ai.providers.base import JsonRequest
from fbi.ai.providers.fake import FakeProvider
from fbi.api.services import news

from .conftest import Seed
from .test_ai_research_entities import AT, STRIKER, World, build
from .test_web_fact_schema_writer import DATED, UNDATED, collect, rights, rows

pytestmark = pytest.mark.integration


@pytest.fixture()
def world(db: psycopg.Connection[Any], seed: Seed) -> Iterator[World]:
    yield build(db, kickoff_a=AT + timedelta(hours=20))


def numbering(*said: tuple[str, dict[str, Any]]) -> FakeProvider:
    """v1's extractor, scripted: of each page (by its title) an item whose sentence names the page by the number the call gave it
    (``{own}``) and the other page by its own (``{other}``) - what the extractor of production does."""
    def items(r: JsonRequest) -> dict[str, Any]:
        ids = {x["title"]: x["id"] for x in json.loads(r.user)["results"]}
        out = []
        for title, item in said:
            other = next(i for t, i in ids.items() if t != title)
            out.append(item | {"result_id": ids[title], "published_at": None, "claim": item["claim"].format(own=ids[title], other=other)})
        return {"items": out}
    return FakeProvider(items, name="anthropic")


OUT = {"side": "home", "player": "Delantero Uno", "kind": "injury", "assertion": "out",
       "claim": "Según {own}, Delantero Uno no jugará por lesión; el texto no indica la fecha de regreso."}
DOUBT = {"side": "away", "player": "Extremo Dos", "kind": "doubtful", "assertion": "doubtful",
         "claim": "Extremo Dos aparece como duda en la lista de {own}, lo que contradice {other}."}
CLEAN = {"side": "home", "player": "Delantero Uno", "kind": "injury", "assertion": "out", "claim": "Delantero Uno no jugará por lesión."}
H = timedelta(hours=1)


def test_the_sentence_is_stored_without_the_number_and_what_the_extractor_wrote_stays_beside_it(world: World) -> None:
    out = collect(world, [DATED, UNDATED], numbering((DATED.title, OUT), (UNDATED.title, DOUBT)))
    assert (out.created, out.extracted, out.tidied) == (2, 2, 2)
    got = {r["source_url"]: r for r in rows(world.db, world.a)}
    injury, doubt = got[DATED.url], got[UNDATED.url]
    assert injury["claim"] == "Delantero Uno no jugará por lesión."
    assert doubt["claim"] == "Extremo Dos aparece como duda en la lista de la fuente."
    for row in (injury, doubt):
        assert not claim_text.names_result(row["claim"])
        assert claim_text.names_result(row["attributes"]["claim_as_written"]), "what the extractor wrote, to the letter"
    assert injury["attributes"]["claim_as_written"].endswith("; el texto no indica la fecha de regreso.")
    assert (injury["story_key"], injury["status"]) == (f"web:{world.a}:home:delantero uno:injury:out", "PROBABLE"), "the fact and its status: as always"
    assert news.own_summary(injury["claim"], injury["attributes"]["result_title"]) == "Delantero Uno no jugará por lesión."


def test_a_clean_sentence_is_stored_exactly_as_it_always_was(world: World) -> None:
    out = collect(world, [DATED], FakeProvider(lambda r: {"items": [CLEAN | {
        "result_id": json.loads(r.user)["results"][0]["id"], "published_at": None}]}, name="anthropic"))
    assert (out.created, out.tidied) == (1, 0)
    (row,) = rows(world.db, world.a)
    plain = EvidenceIn(
        fixture_id=world.a, team_id=world.alfa, kind="injury", claim=CLEAN["claim"], origin="web", source_name="www.elespectador.com", retrieved_at=AT,
        source_url=DATED.url, published_at=AT - 5 * H, story_key=f"web:{world.a}:home:delantero uno:injury:out", assertion="out",
        attributes={"player_name": "Delantero Uno", "result_title": DATED.title, "extract_version": EXTRACT_VERSION, "query_bucket": "early",
                    "squad_player_id": STRIKER}  # IA-553: the squad of Alfa FC tells who he is
        | rights(world.db, DATED.url, "injury"))  # IA-561: and what may be done with its source
    assert row["claim"] == CLEAN["claim"] and "claim_as_written" not in row["attributes"]
    assert (row["story_key"], row["content_hash"]) == (plain.story_key, plain.content_hash()), "the hash of before: nothing of IA-552 in it"


def test_a_row_stored_before_is_shown_without_the_number_and_is_not_written_again(world: World) -> None:
    old = "Según R1, Delantero Uno no jugará por lesión; no se indica la fecha de regreso."
    evidence.store(world.db, EvidenceIn(  # as the collector stored it before IA-552: the sentence as the extractor wrote it
        fixture_id=world.a, team_id=world.alfa, kind="injury", claim=old, origin="web", source_name="www.elespectador.com", retrieved_at=AT,
        source_url=DATED.url, published_at=AT - 5 * H, story_key=f"web:{world.a}:home:delantero uno:injury:out", assertion="out",
        attributes={"player_name": "Delantero Uno", "result_title": DATED.title, "extract_version": EXTRACT_VERSION, "query_bucket": "early"}), at=AT)
    (row,) = rows(world.db, world.a)
    assert news.own_summary(row["claim"], row["attributes"]["result_title"]) == "Delantero Uno no jugará por lesión."
    assert row["claim"] == old, "read, never rewritten: the content of a stored fact does not change"
