"""``web_research``: what the AI layer may read from the web, with the dates provenance needs.

Backed by a search API that returns each result's publication date (Exa; see
``docs/research/AI_PROVIDER_SELECTION_2026.md`` section 2). It is OFF until the owner sets
``EXA_API_KEY`` - creating that account is the owner's decision (credentials), so without it
the tool says it is not configured and the rest of the layer works without web research.

Every result carries: url, title, publisher (the host), published_at (as the source states
it, or None), retrieved_at (now), and a snippet. A claim may cite only a URL returned here in
the same run (``fbi.analyst.provenance``).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any, Final, Literal
from urllib.parse import urlparse

import httpx

from fbi.core.env import environment

EXA_URL = "https://api.exa.ai/search"
MAX_RESULTS = 8
TEXT_CHARS = 2000
"""Characters of each page's text asked of Exa (IA-016; 600 until then): a team-news page names its absences after the
introduction, and Exa bills the text by page, not by length - the longer text costs only the extraction's tokens."""


class SearchNotConfiguredError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class SearchResult:
    url: str
    title: str
    publisher: str
    published_at: str | None
    retrieved_at: str
    snippet: str

    def as_json(self) -> dict[str, Any]:
        return {"url": self.url, "title": self.title, "publisher": self.publisher,
                "published_at": self.published_at, "retrieved_at": self.retrieved_at, "snippet": self.snippet}


def configured() -> bool:
    return bool(environment().get("EXA_API_KEY"))


SearchType = Literal["lite", "auto", "deep-lite", "deep"]
Content = Literal["text", "highlights"]
LIVE_TYPES: Final[frozenset[str]] = frozenset({"auto", "deep-lite", "deep"})
"""The types that may fetch a page at query time (``maxAgeHours``): ``lite`` answers from Exa's index alone and refuses the option."""
DEEP_TYPES: Final[frozenset[str]] = frozenset({"deep-lite", "deep"})
"""The types that accept ``additionalQueries`` (Exa's reference, read 18 Dec 2026)."""
MAX_EXTRA: Final = 10


@dataclass(frozen=True, slots=True)
class SearchPlan:
    """How one search is asked of Exa (IA-481). The default is the call the layer always made - ``auto``, eight results, the first 2,000
    characters of each page - so a caller that gives no plan sends, byte for byte, the body it always sent.

    ``content="highlights"``: instead of the page's first characters, the passages Exa picks from the WHOLE page for ``guide`` (a custom
    query: the absences and the line-up), up to ``TEXT_CHARS`` per page - a team-news page that names its absences in the eighth paragraph
    is read where it says so. ``extra``: more wordings of the same question, searched together (deep types only). ``max_age_hours``: a page
    whose stored copy is older is fetched again (never with ``lite``). ``until``: nothing published later is returned (a replay of a match
    already played must not read what was written after it)."""

    name: str = "auto-text"
    type: SearchType = "auto"
    content: Content = "text"
    guide: str | None = None
    extra: tuple[str, ...] = ()
    max_age_hours: int | None = None
    until: datetime | None = None
    results: int = MAX_RESULTS

    def __post_init__(self) -> None:
        if self.extra and self.type not in DEEP_TYPES:
            raise ValueError("additional queries are asked with a deep type only")
        if len(self.extra) > MAX_EXTRA:
            raise ValueError(f"at most {MAX_EXTRA} additional queries")
        if self.max_age_hours is not None and (self.type not in LIVE_TYPES or not -1 <= self.max_age_hours <= 720):
            raise ValueError("max_age_hours: -1 to 720, and never with lite")
        if self.guide is not None and self.content != "highlights":
            raise ValueError("a guide is the query of the highlights")
        if not 1 <= self.results <= MAX_RESULTS:
            raise ValueError(f"results: 1 to {MAX_RESULTS}")


DEFAULT_PLAN: Final = SearchPlan()


@dataclass(frozen=True, slots=True)
class SearchAnswer:
    results: list[SearchResult]
    cost_usd: Decimal | None
    """What Exa says the request cost (``costDollars.total``), or None when it does not say."""
    resolved_type: str | None


class Priced(list[SearchResult]):
    """The results of one search with what the engine says it charged for it (IA-586): a list like any other for whoever reads the results, and its
    price beside it for whoever writes the ledger."""

    def __init__(self, results: Iterable[SearchResult] = (), cost_usd: Decimal | None = None) -> None:
        super().__init__(results)
        self.cost_usd = cost_usd


def body_of(query: str, *, at: datetime, days: int, plan: SearchPlan = DEFAULT_PLAN) -> dict[str, Any]:
    """The request sent to Exa for a plan. Pure, so that a test holds the default body equal to the one of before IA-481."""
    since = at.timestamp() - days * 86400
    contents: dict[str, Any]
    if plan.content == "highlights":
        highlights: dict[str, Any] = {"maxCharacters": TEXT_CHARS}
        if plan.guide:
            highlights["query"] = plan.guide[:300]
        contents = {"highlights": highlights}
    else:
        contents = {"text": {"maxCharacters": TEXT_CHARS}}
    if plan.max_age_hours is not None:
        contents["maxAgeHours"] = plan.max_age_hours
    body: dict[str, Any] = {"query": query[:300], "numResults": plan.results, "type": plan.type,
                            "startPublishedDate": datetime.fromtimestamp(since, tz=at.tzinfo).isoformat(),
                            "contents": contents}
    if plan.until is not None:
        body["endPublishedDate"] = plan.until.isoformat()
    if plan.extra:
        body["additionalQueries"] = [q[:300] for q in plan.extra]
    return body


def _snippet(item: dict[str, Any], plan: SearchPlan) -> str:
    if plan.content == "highlights":
        parts = [str(h).strip() for h in (item.get("highlights") or []) if str(h).strip()]
        return " [...] ".join(parts)[:TEXT_CHARS]
    return str(item.get("text") or "")[:TEXT_CHARS]


def search_answer(query: str, *, at: datetime, days: int = 7, transport: httpx.BaseTransport | None = None,
                  plan: SearchPlan = DEFAULT_PLAN) -> SearchAnswer:
    key = environment().get("EXA_API_KEY")
    if not key:
        raise SearchNotConfiguredError("web research is not configured (EXA_API_KEY unset: an owner decision)")
    body = body_of(query, at=at, days=days, plan=plan)
    with httpx.Client(timeout=60.0 if plan.type in DEEP_TYPES else 20.0, transport=transport) as client:
        r = client.post(EXA_URL, headers={"x-api-key": key, "content-type": "application/json"}, json=body)
    if r.status_code != 200:
        raise RuntimeError(f"web research failed with HTTP {r.status_code}")
    data = r.json()
    out = []
    for item in (data.get("results") or [])[:plan.results]:
        url = str(item.get("url") or "")
        if not url.startswith(("http://", "https://")):
            continue
        out.append(SearchResult(url, str(item.get("title") or "")[:200], urlparse(url).netloc,
                                item.get("publishedDate"), at.isoformat(), _snippet(item, plan)))
    total = (data.get("costDollars") or {}).get("total")
    cost = Decimal(str(total)) if isinstance(total, (int, float)) and not isinstance(total, bool) else None
    resolved = data.get("resolvedSearchType")
    return SearchAnswer(out, cost, str(resolved) if resolved else None)


def search(query: str, *, at: datetime, days: int = 7, transport: httpx.BaseTransport | None = None,
           plan: SearchPlan = DEFAULT_PLAN) -> list[SearchResult]:
    return search_answer(query, at=at, days=days, transport=transport, plan=plan).results
