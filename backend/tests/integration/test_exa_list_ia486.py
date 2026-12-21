"""IA-486 on a built world: the list is asked once per match and bucket, kept in the cache where nothing reads it, and paid from Exa's envelope."""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import timedelta
from typing import Any

import httpx
import psycopg
import pytest

from fbi.ai import cache
from fbi.ai import exa_list as xl
from fbi.ai.usage import UsageLedger, shared

from .conftest import Seed
from .test_ai_research_entities import AT, World, build
from .test_budget_v3 import settings

pytestmark = pytest.mark.integration
ANSWER = {"results": [{}], "costDollars": {"total": 0.012},
          "output": {"content": {"absences": [{"player": "Delantero Uno", "side": "home", "status": "out"}]},
                     "grounding": [{"field": "absences[0].player", "citations": [{"url": "https://www.elespectador.com/a"}]}]}}


@pytest.fixture()
def world(db: psycopg.Connection[Any], seed: Seed) -> Iterator[World]:
    yield build(db, kickoff_a=AT + timedelta(hours=5))


def ask(w: World, handler: Any) -> str:
    return xl.shadow(w.db, settings(search="exa"), w.a, at=AT, ledger=UsageLedger(shared(w.db)), transport=httpx.MockTransport(handler))


def test_off_nothing_is_asked(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(xl.SWITCH, raising=False)

    def never(request: httpx.Request) -> httpx.Response:
        raise AssertionError("Exa was asked with the switch off")

    assert ask(world, never) == "off"


def test_in_shadow_the_list_is_kept_once_and_nothing_else_is_written(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(xl.SWITCH, "shadow")
    monkeypatch.setenv("EXA_API_KEY", "exa-test")
    sent: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        return httpx.Response(200, json=ANSWER)

    before = world.db.execute("SELECT count(*) FROM ai.evidence").fetchone()
    assert ask(world, handler) == "kept" and len(sent) == 1 and sent[0]["type"] == "deep" and "outputSchema" in sent[0]
    kept = cache.peek(world.db, xl.SCOPE, xl.key_of(world.a, "late"), at=AT)
    assert kept is not None and kept["version"] == xl.VERSION and kept["items"] == [
        {"player": "Delantero Uno", "side": "home", "status": "out", "reason": None, "sources": ["https://www.elespectador.com/a"]}]
    assert ask(world, handler) == "cached" and len(sent) == 1
    assert world.db.execute("SELECT count(*) FROM ai.evidence").fetchone() == before, "no evidence is stored: nothing reads the list"
    paid = world.db.execute("SELECT cost_usd, status, model FROM ai.usage WHERE purpose = 'web_search' AND fixture_id = %s", (world.a,)).fetchall()
    assert [(str(c), s, m) for c, s, m in paid] == [("0.012000", "ok", "exa-deep-list")]


def test_a_failure_of_exa_costs_nothing_and_keeps_nothing(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(xl.SWITCH, "shadow")
    monkeypatch.setenv("EXA_API_KEY", "exa-test")
    assert ask(world, lambda request: httpx.Response(500)) == "failed"
    assert cache.peek(world.db, xl.SCOPE, xl.key_of(world.a, "late"), at=AT) is None
    assert ask(world, lambda request: httpx.Response(200, json={"results": []})) == "invalid"
