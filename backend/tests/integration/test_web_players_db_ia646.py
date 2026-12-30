"""IA-646 on a real database: an absence stored under the team its own sentence is against leaves the page of the news and the packet, and the one of the other team
stays. No network, no model."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import psycopg
import pytest

from fbi.ai.evidence import EvidenceIn, store
from fbi.ai.news_certainty import OF_THE_RIVAL
from fbi.api.services import news

from .conftest import Seed
from .test_ai_research_entities import AT, World, build
from .test_news_certainty_ia554 import OUTLET, SECOND, H, decided

pytestmark = pytest.mark.integration


@pytest.fixture()
def world(db: psycopg.Connection[Any], seed: Seed) -> Iterator[World]:
    yield build(db, kickoff_a=AT + 20 * H)


def written(world: World, team: int, claim: str, *, domain: str = OUTLET, player: str = "Capitán Ajeno", **told: Any) -> int:
    side = "home" if team == world.alfa else "away"
    evidence_id, created = store(world.db, EvidenceIn(
        fixture_id=world.a, team_id=team, kind="injury", claim=claim, origin="web", source_name=domain, retrieved_at=AT - H, source_url=f"https://www.{domain}/{side}/{len(claim)}",
        story_key=f"web:{world.a}:{side}:{player.lower()}:injury:out", assertion="out", attributes={"player_name": player, **told}), at=AT - H)
    assert created
    return evidence_id


def test_an_absence_of_the_rival_is_told_of_the_rival_alone(world: World) -> None:
    alfa, beta = (str(world.db.execute("SELECT name FROM core.teams WHERE id = %s", (t,)).fetchone()[0]) for t in (world.alfa, world.beta))  # type: ignore[index]
    wrong = [written(world, world.alfa, f"{OUTLET} dice que Capitán Ajeno no jugará contra el {alfa}."),
             written(world, world.alfa, f"El técnico confirma que Capitán Ajeno no estará disponible para el partido contra el {alfa}.", domain=SECOND)]
    right = written(world, world.beta, f"Capitán Ajeno (rodilla) no jugará contra el {alfa}.")
    his = written(world, world.alfa, f"Otro Jugador no jugará contra el {beta}.", player="Otro Jugador")
    known = written(world, world.alfa, f"Un Tercero, que marcó contra el {alfa} con otro club, es baja.", player="Un Tercero", squad_player_id=77)
    before = news.match_news(world.db, world.a, at=AT).data
    assert before is not None and {(i.player, i.team.side) for i in before.items if i.team} >= {("Capitán Ajeno", "home"), ("Capitán Ajeno", "away")}

    got = decided(world, failing=frozenset())
    assert {got[i] for i in wrong} == {("OUTDATED", OF_THE_RIVAL)}
    assert all(got[i][0] != "OUTDATED" for i in (right, his, known)), "whom the squads told, and who faces the other team, stay"
    after = news.match_news(world.db, world.a, at=AT).data
    assert after is not None
    assert {(i.player, i.team.side) for i in after.items if i.team} == {("Capitán Ajeno", "away"), ("Otro Jugador", "home"), ("Un Tercero", "home")}
    kept = world.db.execute("SELECT team_id, status_history FROM ai.evidence WHERE id = %s", (wrong[0],)).fetchone()
    assert kept is not None and kept[0] == world.alfa and kept[1], "what is stored never changes: it is set aside, with its history"
