"""IA-593 on a real database: with ``FBI_AI_EXTRACT_SPANISH=on`` the collector of the web asks ``extract-v6`` in the place of ``extract-v1`` - once, not
beside it -, and stores the same fact with the version that wrote it. No network and no key: the search is a function and the extractor a ``FakeProvider``."""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import timedelta
from typing import Any

import psycopg
import pytest

from fbi.ai import collectors, prompts
from fbi.ai.config import AiSettings
from fbi.ai.providers.base import JsonRequest
from fbi.ai.providers.fake import FakeProvider
from fbi.ai.usage import UsageLedger, shared

from .conftest import Seed
from .test_ai_research_entities import AT, MODEL, Web, World, build
from .test_web_fact_schema_writer import DATED, rows

pytestmark = pytest.mark.integration


@pytest.fixture()
def world(db: psycopg.Connection[Any], seed: Seed) -> Iterator[World]:
    yield build(db, kickoff_a=AT + timedelta(hours=20))


@pytest.mark.parametrize(("spanish", "version", "system"), [(False, "extract-v1", prompts.EXTRACT_SYSTEM), (True, "extract-v6", prompts.EXTRACT_V6_SYSTEM)])
def test_one_of_the_two_is_asked_and_the_fact_says_which(world: World, spanish: bool, version: str, system: str) -> None:
    asked: list[JsonRequest] = []

    def answer(r: JsonRequest) -> dict[str, Any]:
        asked.append(r)
        message = json.loads(r.user.removesuffix(prompts.EXTRACT_V6_LAST))
        return {"items": [{"result_id": message["results"][0]["id"], "side": "home", "player": "Delantero Uno", "kind": "injury", "assertion": "out",
                           "claim": "Delantero Uno no jugará por lesión.", "published_at": None}]}

    out = collectors.collect_web(world.db, AiSettings(mode="shadow", extract_spanish=spanish), world.a, at=AT, ledger=UsageLedger(shared(world.db)),
                                 search=Web([DATED]), provider=(FakeProvider(answer, name="anthropic"), MODEL), levels=1)
    assert out.created == 1 and [r.system for r in asked] == [system] and asked[0].user.endswith(prompts.EXTRACT_V6_LAST) is spanish
    (row,) = rows(world.db, world.a)
    assert (row["attributes"]["extract_version"], row["story_key"], row["claim"]) == (
        version, f"web:{world.a}:home:delantero uno:injury:out", "Delantero Uno no jugará por lesión."), "the same fact, the same story"
    used = world.db.execute("SELECT prompt_version FROM ai.usage WHERE purpose = 'evidence_extraction' ORDER BY id DESC LIMIT 1").fetchone()
    assert used is not None and used[0] == version
