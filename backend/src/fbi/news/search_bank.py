"""The results of a match's web search go to the news store (IA-269, plan of the second audit, C-14). Born OFF.

WHY THIS EXISTS. Until now a search result lived only as long as the extraction of absences read it: what was not an injury, a doubt, a
suspension or a line-up was dropped, and nothing reached ``news.items`` (0 items ``found_via = 'search'`` in production on 4 Dec 2026). The
eve search of Bayern-Paderborn (3 Dec) found sixteen relevant pages - the club's preview, the coach's press conference, Paderborn's own
preview, the probable line-ups - and the match kept none of them.

HOW IT READS THE SEARCH. Without touching the search: every paid search is already in the ledger (``ai.usage``, ``purpose = web_search``,
``status = ok``, with its match and the key of its answer) and its answer, already screened for storage by the source policy, in the research
cache (``ai.research_cache``, scope ``search``). The news pass (``fbi.news.pipeline``, every 30 minutes) reads the searches of the last
``WINDOW`` from there and banks them (``run``). So ``fbi.ai`` does not import the news package (the import cycle of
``tests/unit/test_architecture.py`` does not grow) and a search that failed or was a reuse of the cache costs nothing here.

WHAT IT DOES. ``FBI_NEWS_SEARCH_BANK``: ``off`` (default, and any other word) - nothing; ``shadow`` - every result of the search is offered to
the news store (``fbi.news.store.write_item``, ``found_via = 'search'``) and, when stored, linked to the match and its two teams
(``news.item_entities``, role ``mencionado``, method ``plantilla``: the search was made FOR this match). The store's own rules decide, as for a
feed: the source policy of IA-063 first (a source that may keep nothing is ``refused``), the canonical URL (the same page found twice is one
row), append-only. The title is metadata (private), the page's text is never stored: only its fingerprint. The news pipeline
(``fbi.news.pipeline``, ``FBI_NEWS_STORIES``) then groups and classifies these items like any other.

WHAT IT NEVER DOES. Publish anything (``FBI_NEWS_V2`` stays off), call a model or the web, change a probability, a pick or what a reader sees.
A failure here never stops the search: it is counted and the pass goes on.
"""

from __future__ import annotations

import os
from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
from typing import Any, Final, Literal

import psycopg
import structlog
from psycopg.rows import dict_row

from fbi.ai import source_policy
from fbi.analyst.search import SearchResult
from fbi.news import store

VERSION: Final = "search-bank-v1"
SWITCH: Final = "FBI_NEWS_SEARCH_BANK"
WINDOW: Final = timedelta(hours=6)
"""How far back each pass reads the searches: a pass every 30 minutes, so a search is offered about twelve times - the store answers
``unchanged`` after the first, and a pass that did not run is caught up by the next ones."""
MAX_SEARCHES: Final = 400
LINK_CONFIDENCE: Final = 0.6
"""A result of a search for a match names it as far as the search engine says: a link of medium confidence, never «protagonista»."""

Mode = Literal["off", "shadow"]
log = structlog.get_logger(__name__)


def mode(env: Mapping[str, str] | None = None) -> Mode:
    return "shadow" if (os.environ if env is None else env).get(SWITCH, "off").strip().lower() == "shadow" else "off"


def parse_published(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        out = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return out if out.tzinfo is not None else None


def article_of(r: SearchResult, *, at: datetime, kickoff: datetime) -> store.Article:
    """The article a search result is: its title and date are what the fingerprint reads (the page's text is not stored)."""
    published = parse_published(r.published_at)
    if published is not None and published > at:
        published = None  # a date in the future is the engine's guess, not the page's
    return store.Article(url=r.url, source_name=(r.publisher or "").strip() or "desconocido",
                         fingerprint_text=f"{r.title}\n{r.published_at or ''}", seen_at=at, found_via="search", written_by=VERSION,
                         source_title=r.title or None, published_at=published, event_at=kickoff)


def bank(conn: psycopg.Connection[Any], results: Sequence[SearchResult], *, fixture: Mapping[str, Any], at: datetime,
         policy: source_policy.SourcePolicy | None, mode_word: Mode | None = None) -> dict[str, int]:
    """Offer every result to the news store and link what was stored to the match and its teams. Returns the outcomes counted
    (``created``, ``new_version``, ``unchanged``, ``refused``, ``failed``); empty when the switch is off."""
    if (mode() if mode_word is None else mode_word) != "shadow":
        return {}
    counts: dict[str, int] = {}
    seen: set[str] = set()
    for r in results:
        if not r.url or r.url in seen:
            continue
        seen.add(r.url)
        try:
            with conn.transaction():
                written = store.write_item(conn, article_of(r, at=at, kickoff=fixture["kickoff_at"]), policy)
                if written.id is not None and written.outcome != "refused":
                    for kind, entity in (("fixture", fixture["id"]), ("team", fixture["home_team_id"]), ("team", fixture["away_team_id"])):
                        store.link_entity(conn, written.id, store.EntityLink(
                            entity_type=kind, entity_id=int(entity), role="mencionado",  # type: ignore[arg-type]
                            method="plantilla", confidence=LINK_CONFIDENCE, linker_version=VERSION, at=at))
            outcome: str = written.outcome
        except Exception as exc:  # the search goes on whatever the store says
            log.warning("news.search_bank_failed", fixture_id=fixture["id"], error=type(exc).__name__)
            outcome = "failed"
        counts[outcome] = counts.get(outcome, 0) + 1
    return counts


FOUND_SQL = """
SELECT DISTINCT ON (u.input_hash, u.fixture_id) u.fixture_id, u.at, c.payload, f.kickoff_at, f.home_team_id, f.away_team_id
  FROM ai.usage u
  JOIN ai.research_cache c ON c.scope = 'search' AND c.key = u.input_hash
  JOIN core.fixtures f ON f.id = u.fixture_id
 WHERE u.purpose = 'web_search' AND u.status = 'ok' AND u.fixture_id IS NOT NULL AND u.at > %(since)s AND u.at <= %(at)s
 ORDER BY u.input_hash, u.fixture_id, u.at DESC
 LIMIT %(limit)s"""


def run(conn: psycopg.Connection[Any], *, at: datetime, policy: source_policy.SourcePolicy | None, mode_word: Mode | None = None,
        window: timedelta = WINDOW) -> dict[str, int]:
    """The searches of the last ``window`` (ledger + cache), each one banked for its match. Counts by outcome, plus ``searches``; empty when
    the switch is off."""
    if (mode() if mode_word is None else mode_word) != "shadow":
        return {}
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(FOUND_SQL, {"since": at - window, "at": at, "limit": MAX_SEARCHES})
        rows = cur.fetchall()
    total: dict[str, int] = {"searches": len(rows)}
    for row in rows:
        hits = [h for h in (row["payload"] or {}).get("results") or [] if isinstance(h, dict)]
        results = []
        for h in hits:
            try:
                results.append(SearchResult(**h))
            except TypeError:
                total["malformed"] = total.get("malformed", 0) + 1
        fixture = {"id": row["fixture_id"], "kickoff_at": row["kickoff_at"], "home_team_id": row["home_team_id"],
                   "away_team_id": row["away_team_id"]}
        for outcome, n in bank(conn, results, fixture=fixture, at=row["at"], policy=policy, mode_word="shadow").items():
            total[outcome] = total.get(outcome, 0) + n
    return total


__all__ = ["LINK_CONFIDENCE", "SWITCH", "VERSION", "WINDOW", "article_of", "bank", "mode", "parse_published", "run"]
