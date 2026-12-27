"""IA-601 on a real database: a man whom two outlets write in two ways is one man in the status of his news, on the reader's page and in the chronicle's
own sentences - and a pick still reads the status it read before. No network, no model."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import timedelta
from typing import Any

import psycopg
import pytest

from fbi.ai.evidence import EvidenceIn, store
from fbi.ai.news_certainty import before, marked
from fbi.api.services import news
from fbi.narrative import job

from .conftest import Seed
from .test_ai_research_entities import AT, STRIKER, World, build
from .test_narrative_news_ia569 import piece
from .test_news_certainty_ia554 import OUTLET, SECOND, H, decided, fact

pytestmark = pytest.mark.integration


@pytest.fixture()
def world(db: psycopg.Connection[Any], seed: Seed) -> Iterator[World]:
    yield build(db, kickoff_a=AT + 20 * H)


def test_two_outlets_on_one_man_confirm_it_for_a_reader_and_a_pick_reads_what_it_read(world: World) -> None:
    whole, short = fact(world, OUTLET, "Delantero Uno", STRIKER), fact(world, SECOND, "Delantero Uno Pérez dos Santos", STRIKER)
    got = decided(world, failing=frozenset())
    assert got[whole] == got[short] == ("CONFIRMED", marked("2 independent media outlets", "PROBABLE"))
    assert {before(*got[i]) for i in (whole, short)} == {"PROBABLE"}, "the seventh axis decides what a pick reads"
    (row_a, row_b) = news.stored_items(world.db, world.a, at=AT)
    assert row_a.man == row_b.man == STRIKER and {row_a.player, row_b.player} == {"Delantero Uno", "Delantero Uno Pérez dos Santos"}
    body = news.match_news(world.db, world.a, at=AT).data
    assert body is not None
    (card,) = body.items
    assert (card.player, card.status, card.confirmed_by, len(card.claims[0].sources)) == ("Delantero Uno", "CONFIRMED", "media", 2)


def test_two_men_are_two_men_however_alike_their_names(world: World) -> None:
    ids = [fact(world, OUTLET, "Delantero Uno", STRIKER), fact(world, SECOND, "Delantero Uno Hijo", STRIKER + 5)]
    got = decided(world, failing=frozenset())
    assert [got[i][0] for i in ids] == ["PROBABLE", "PROBABLE"]
    body = news.match_news(world.db, world.a, at=AT).data
    assert body is not None and {i.player for i in body.items} == {"Delantero Uno", "Delantero Uno Hijo"}


def test_a_sentence_stored_before_does_not_talk_of_its_page_nor_does_the_chronicle(world: World) -> None:
    claim = "Según el entrenador (26 dic 2026), Delantero Uno no jugará por lesión."
    store(world.db, EvidenceIn(fixture_id=world.a, team_id=world.alfa, kind="injury", claim=claim, origin="web", source_name=OUTLET, retrieved_at=AT - H,
                               source_url="https://www.elespectador.com/futbol/alfa", story_key=f"web:{world.a}:home:delantero uno:injury:out", assertion="out",
                               attributes={"player_name": "Delantero Uno"}), at=AT - H)
    piece(world.db, world.a, world.alfa, "El técnico Ana Ruiz dijo (26 dic 2026) que su equipo saldrá a presionar.", kind="statement", level="media",
          speaker="Ana Ruiz", at=AT - H)
    body = news.match_news(world.db, world.a, at=AT).data
    assert body is not None
    assert {c.text for i in body.items for c in i.claims} == {"Según el técnico, Delantero Uno no jugará por lesión.",
                                                              "El técnico Ana Ruiz dijo que su equipo saldrá a presionar."}
    (told,) = job.context_news(world.db, world.a, home_id=world.alfa, away_id=world.beta, at=AT + timedelta(minutes=1))
    assert told.claim == "El técnico Ana Ruiz dijo que su equipo saldrá a presionar."
    kept = world.db.execute("SELECT claim FROM ai.evidence WHERE fixture_id = %s ORDER BY id", (world.a,)).fetchall()
    assert claim in {r[0] for r in kept}, "what is stored never changes"
