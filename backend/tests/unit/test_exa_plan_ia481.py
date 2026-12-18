"""IA-481: how a search is asked of Exa - the call of always by default, the passages picked for a guide by the match's level."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from decimal import Decimal

import httpx
import pytest

from fbi.ai import collectors
from fbi.analyst import search as web

AT = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)


def test_the_default_body_is_the_one_of_always() -> None:
    since = datetime.fromtimestamp(AT.timestamp() - 7 * 86400, tz=AT.tzinfo).isoformat()
    assert web.body_of("q", at=AT, days=7) == {"query": "q", "numResults": 8, "type": "auto", "startPublishedDate": since,
                                               "contents": {"text": {"maxCharacters": 2000}}}


def test_a_plan_writes_its_options() -> None:
    plan = web.SearchPlan(type="deep", content="highlights", guide="who is out", extra=("a", "b"), max_age_hours=6, until=AT)
    body = web.body_of("q", at=AT, days=7, plan=plan)
    assert body["type"] == "deep" and body["additionalQueries"] == ["a", "b"] and body["endPublishedDate"] == AT.isoformat()
    assert body["contents"] == {"highlights": {"maxCharacters": 2000, "query": "who is out"}, "maxAgeHours": 6}


@pytest.mark.parametrize("kwargs", [{"extra": ("a",)}, {"type": "lite", "max_age_hours": 1}, {"guide": "x"}, {"results": 9},
                                    {"type": "deep", "extra": tuple("abcdefghijk")}, {"max_age_hours": 721}])
def test_what_exa_would_refuse_is_refused_before_it_is_sent(kwargs: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        web.SearchPlan(**kwargs)  # type: ignore[arg-type]


def test_the_highlights_are_what_the_reader_gets(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EXA_API_KEY", "exa-test")
    sent: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        sent.update(json.loads(request.content))
        return httpx.Response(200, json={"results": [{"url": "https://club.example/news", "title": "Team news", "publishedDate": "2026-12-17",
                                                      "highlights": ["Pérez is out.", " ", "Gómez is a doubt."], "text": "IGNORED"},
                                                     {"url": "ftp://no", "highlights": ["x"]}],
                                         "costDollars": {"total": 0.007}, "resolvedSearchType": "neural"})

    plan = collectors.plan_of("auto-hl", "Home FC", "Away FC")
    answer = web.search_answer("q", at=AT, transport=httpx.MockTransport(handler), plan=plan)
    assert [r.snippet for r in answer.results] == ["Pérez is out. [...] Gómez is a doubt."]
    assert answer.cost_usd == Decimal("0.007") and answer.resolved_type == "neural"
    assert sent["type"] == "auto" and "Home FC Away FC" in sent["contents"]["highlights"]["query"]  # type: ignore[index]


def test_the_switch_is_born_off_and_chooses_by_level(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(collectors.EXA_PLAN_SWITCH, raising=False)
    assert collectors.plan_kind("A", "pre") is None and collectors.plan_kind("C", "first") is None
    monkeypatch.setenv(collectors.EXA_PLAN_SWITCH, "on")  # only the word ``level`` turns it on
    assert collectors.plan_kind("A", "pre") is None
    monkeypatch.setenv(collectors.EXA_PLAN_SWITCH, "level")
    assert {(lv, k): collectors.plan_kind(lv, k) for lv in "ABCD" for k in ("first", "pre")} == {
        ("A", "first"): "auto-hl", ("A", "pre"): "auto-hl", ("B", "first"): "auto-hl", ("B", "pre"): "auto-hl",
        ("C", "first"): "lite-hl", ("C", "pre"): "auto-hl", ("D", "first"): "lite-hl", ("D", "pre"): "auto-hl"}
    assert collectors.plan_of("lite-hl", "H", "A").type == "lite"
    with pytest.raises(ValueError):
        collectors.plan_of("deep", "H", "A")
