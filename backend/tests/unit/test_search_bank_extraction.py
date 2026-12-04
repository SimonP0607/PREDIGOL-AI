"""IA-269 (second audit, C-14): an extraction with more items than the schema asks, or one bad item, keeps the good ones (Bayern-Paderborn,
3 Dec 2026: 3,416 tokens, more than 20 items, the whole answer refused and 16 relevant results lost). Pure."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from fbi.ai import collectors
from fbi.analyst.search import SearchResult
from fbi.news import search_bank


def item(i: int, **kw: Any) -> dict[str, Any]:
    return {"result_id": f"R{1 + i % 6}", "side": "home", "player": f"Jugador {i}", "kind": "injury", "assertion": "out",
            "claim": f"Jugador {i} no jugará por lesión", "published_at": None, **kw}


def test_more_items_than_the_schema_asks_are_kept_up_to_the_cap() -> None:
    parsed = collectors.parse_items({"items": [item(i) for i in range(26)]})
    assert parsed is not None
    kept, dropped = parsed
    assert len(kept) == 26 and dropped == 0, "the Bayern case: 26 items, all of them kept (it used to be none)"
    kept, dropped = collectors.parse_items({"items": [item(i) for i in range(collectors.MAX_ITEMS + 5)]}) or ([], 0)
    assert len(kept) == collectors.MAX_ITEMS and dropped == 5


def test_one_bad_item_is_dropped_alone() -> None:
    kept, dropped = collectors.parse_items({"items": [item(1), item(2, claim="x"), item(3, colour="red"), item(4)]}) or ([], 0)
    assert [k.player for k in kept] == ["Jugador 1", "Jugador 4"] and dropped == 2


def test_an_answer_that_is_not_a_list_of_items_is_still_invalid_output() -> None:
    assert collectors.parse_items(None) is None and collectors.parse_items({"items": "no"}) is None and collectors.parse_items([1]) is None
    assert collectors.parse_items({"items": []}) == ([], 0)


def test_the_bank_is_born_off_and_a_result_becomes_an_article_found_by_search() -> None:
    assert search_bank.mode({}) == "off" and search_bank.mode({"FBI_NEWS_SEARCH_BANK": "on"}) == "off"
    assert search_bank.mode({"FBI_NEWS_SEARCH_BANK": "shadow"}) == "shadow"
    at = datetime(2026, 12, 3, 17, 22, tzinfo=UTC)
    r = SearchResult(url="https://example.org/preview", title="Preview: Bayern vs. Paderborn", publisher="FC Bayern",
                     published_at="2026-12-03T08:00:00Z", retrieved_at=at.isoformat(), snippet="texto")
    a = search_bank.article_of(r, at=at, kickoff=at + timedelta(days=1))
    assert a.found_via == "search" and a.source_title == "Preview: Bayern vs. Paderborn" and a.published_at == datetime(2026, 12, 3, 8, tzinfo=UTC)
    assert "texto" not in a.fingerprint_text, "the page's text is never what the store fingerprints"
    future = search_bank.article_of(SearchResult(**{**r.as_json(), "published_at": "2026-12-09T00:00:00Z"}), at=at, kickoff=at)
    assert future.published_at is None and search_bank.parse_published("ayer") is None
