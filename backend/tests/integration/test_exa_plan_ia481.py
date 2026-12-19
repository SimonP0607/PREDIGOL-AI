"""IA-481: the plan of a match's level reaches the search the collector builds, and never a search the caller brought."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import timedelta
from typing import Any

import httpx
import psycopg
import pytest

from fbi.ai import collectors
from fbi.ai.config import AiSettings
from fbi.ai.usage import UsageLedger, shared
from fbi.analyst.search import SearchPlan

from .conftest import Seed
from .test_ai_research_entities import AT, MODEL, Web, World, build
from .test_web_fact_schema_writer import DATED, OUT, extractor

pytestmark = pytest.mark.integration


@pytest.fixture()
def world(db: psycopg.Connection[Any], seed: Seed) -> Iterator[World]:
    yield build(db, kickoff_a=AT + timedelta(hours=20))


def test_the_plan_of_the_level_is_the_one_the_search_is_built_with(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    built: list[SearchPlan | None] = []

    def fake(settings: AiSettings, transport: httpx.BaseTransport | None = None, plan: SearchPlan | None = None) -> Web:
        built.append(plan)
        return Web([DATED])

    monkeypatch.setattr(collectors, "default_search", fake)
    got = collectors.collect_web(world.db, AiSettings(mode="shadow"), world.a, at=AT, ledger=UsageLedger(shared(world.db)),
                                 provider=(extractor((DATED, OUT)), MODEL), levels=1, plan="auto-hl")
    assert got.plan == "auto-hl" and got.extracted == 1
    assert built[0] is None and built[1] is not None
    assert built[1].content == "highlights" and built[1].type == "auto" and "Alfa FC" in (built[1].guide or "")


def test_a_search_the_caller_brought_is_asked_as_it_is(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    def never(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("the collector built a search over the caller's")

    monkeypatch.setattr(collectors, "default_search", never)
    web = Web([DATED])
    got = collectors.collect_web(world.db, AiSettings(mode="shadow"), world.a, at=AT, ledger=UsageLedger(shared(world.db)), search=web,
                                 provider=(extractor((DATED, OUT)), MODEL), levels=1, plan="lite-hl")
    assert got.plan is None and got.extracted == 1 and len(web.queries) == 1
