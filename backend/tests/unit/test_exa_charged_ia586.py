"""IA-586 (the owner's yes of 26 Dec 2026): the ledger writes what Exa says each search cost, and the list price only when it does not say."""

from __future__ import annotations

import dataclasses
import inspect
import json
from datetime import UTC, datetime
from decimal import Decimal

import httpx
import pytest

from fbi.ai import collectors, entity_research
from fbi.ai.config import AiSettings
from fbi.ai.pricing import search_cost
from fbi.analyst.search import Priced, SearchResult

AT = datetime(2026, 12, 27, 5, 0, tzinfo=UTC)
HIT = {"url": "https://diario.ejemplo.invalid/n", "title": "Parte médico", "publishedDate": "2026-12-26T10:00:00.000Z", "text": "Texto."}


def exa(cost: object) -> httpx.MockTransport:
    def answer(request: httpx.Request) -> httpx.Response:
        body: dict[str, object] = {"results": [HIT]}
        if cost is not None:
            body["costDollars"] = {"total": cost}
        return httpx.Response(200, content=json.dumps(body))
    return httpx.MockTransport(answer)


@pytest.mark.parametrize(("said", "charged"), [(0.007, "0.007000"), (0.0123456, "0.012346"), (None, None), (0, None), ("0.007", None), (True, None)])
def test_a_search_is_written_at_what_its_answer_says(monkeypatch: pytest.MonkeyPatch, said: object, charged: str | None) -> None:
    monkeypatch.setenv("EXA_API_KEY", "k")
    settings = dataclasses.replace(AiSettings.from_env(), search="exa")
    search = collectors.default_search(settings, exa(said))
    assert search is not None
    found = search("Norte bajas", AT)
    assert isinstance(found, Priced) and [r.title for r in found] == ["Parte médico"], "the results are read as ever"
    assert collectors.charged(found, "exa") == (search_cost("exa", 1) if charged is None else Decimal(charged))


def test_a_search_somebody_else_brings_is_written_at_the_list_price() -> None:
    plain = [SearchResult("https://a.invalid", "t", "a.invalid", None, AT.isoformat(), "")]
    assert collectors.charged(plain, "exa") == search_cost("exa", 1) == Decimal("0.007000")
    assert collectors.charged(plain, "brave") == Decimal("0.005000")
    assert "cost = charged(results, engine)" in inspect.getsource(entity_research), "research v2 writes it the same way"
