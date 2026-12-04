"""The news store's coverage and the health of its ingestion, for the Admin Console (IA-269, second audit C-16): ``news-coverage-v1``.
Reading only.

WHY. The audit found few news and few sources: the directory has 106 feeds and only two domains reached the store. Measured on 4 Dec 2026:
103 of the 106 sources are «verificada_pendiente_derechos» - the source policy (IA-063) reads a feed only when the owner has signed its
rights (D4) - so the pass writes what it WOULD have read and reads nothing. This page says that with the counts, every day, instead of a
silent bank: which sources are read, which wait and why, what reached the store by route (feed, search) and by domain, and the stories by
country (one name per country, ``fbi.competitions.country_names``), category and level, and by the competition of the matches they name.

Nothing here reads a key, calls a model or writes. A table the database does not have yet makes its block ``null``.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta
from typing import Any, Final

from fbi.api.repositories import Conn, fetch_all, fetch_one
from fbi.competitions.country_names import canonical

VERSION: Final = "news-coverage-v1"
DAYS: Final = 7
TOP: Final = 20

EXISTS_SQL: Final = ("SELECT to_regclass('news.items') IS NOT NULL AS items, to_regclass('news.feed_reads') IS NOT NULL AS reads, "
                     "to_regclass('news.stories') IS NOT NULL AS stories, to_regclass('news.feeds') IS NOT NULL AS feeds")
FEEDS_SQL: Final = """
SELECT count(*) FILTER (WHERE active)::int AS active, count(*)::int AS feeds, count(DISTINCT source_id) FILTER (WHERE active)::int AS sources
  FROM (SELECT DISTINCT ON (url_sha256) active, source_id FROM news.feeds ORDER BY url_sha256, version DESC) f
"""
READS_SQL: Final = """
SELECT outcome, coalesce(reason, '') AS reason, count(*)::int AS reads, count(DISTINCT source_id)::int AS sources
  FROM news.feed_reads WHERE at > %(since)s GROUP BY 1, 2 ORDER BY 4 DESC, 3 DESC
"""
ROUTES_SQL: Final = """
SELECT found_via, count(*)::int AS items, count(DISTINCT source_domain)::int AS domains
  FROM news.items WHERE seen_at > %(since)s GROUP BY 1 ORDER BY 2 DESC
"""
DOMAINS_SQL: Final = """
SELECT source_domain AS domain, found_via, count(*)::int AS items FROM news.items WHERE seen_at > %(since)s
 GROUP BY 1, 2 ORDER BY 3 DESC LIMIT %(top)s
"""
STORIES_SQL: Final = """
SELECT country, category, level, count(*)::int AS stories
  FROM (SELECT DISTINCT ON (story_key) country, category, level, at FROM news.stories ORDER BY story_key, version DESC) s
 WHERE at > %(since)s GROUP BY 1, 2, 3
"""
COMPETITIONS_SQL: Final = """
SELECT c.name AS competition, c.country, count(DISTINCT e.item_id)::int AS items
  FROM news.item_entities e
  JOIN news.items i ON i.id = e.item_id
  JOIN core.fixtures f ON f.id = e.entity_id
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
 WHERE e.entity_type = 'fixture' AND i.seen_at > %(since)s
 GROUP BY 1, 2 ORDER BY 3 DESC LIMIT %(top)s
"""


def _count(rows: list[dict[str, Any]], key: str) -> list[dict[str, Any]]:
    out: Counter[str] = Counter()
    for r in rows:
        out[str(r[key] or "")] += int(r["stories"])
    return [{key: k, "stories": v} for k, v in out.most_common()]


def blockers(reads: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """What keeps the directory's sources from being read, from the reads of the window (``READS_SQL``): the sources waiting for the owner's
    signature of rights (D4) and the ones a robots.txt keeps out. Pure."""
    out: list[dict[str, Any]] = []
    pending = sum(int(r["sources"]) for r in reads if r["outcome"] == "would_read" and str(r["reason"]).startswith("not_authorised"))
    if pending:
        out.append({"code": "firma_del_dueno_d4", "sources": pending,
                    "es": f"{pending} fuentes del directorio esperan la firma de derechos del dueño (D4): no se leen.",
                    "en": f"{pending} sources of the directory await the owner's signature of rights (D4): they are not read."})
    robots = [r for r in reads if r["outcome"] == "robots"]
    if robots:
        out.append({"code": "robots", "sources": sum(int(r["sources"]) for r in robots), "reasons": sorted({str(r["reason"]) for r in robots})})
    return out


def coverage(conn: Conn, *, at: datetime, days: int = DAYS) -> dict[str, Any]:
    """The coverage of the last ``days`` days and the ingestion's health (see the module)."""
    since = at - timedelta(days=days)
    there = fetch_one(conn, EXISTS_SQL) or {}
    out: dict[str, Any] = {"version": VERSION, "at": at, "days": days, "ingestion": None, "routes": None, "domains": None, "stories": None,
                           "competitions": None, "blockers": []}
    if there.get("feeds") and there.get("reads"):
        feeds = fetch_one(conn, FEEDS_SQL) or {}
        reads = fetch_all(conn, READS_SQL, {"since": since})
        read_sources = sum(int(r["sources"]) for r in reads if r["outcome"] == "read")
        out["ingestion"] = {"feeds": feeds.get("feeds"), "active_feeds": feeds.get("active"), "sources": feeds.get("sources"),
                            "sources_read": read_sources, "by_outcome": reads}
        out["blockers"] = blockers(reads)
    if there.get("items"):
        out["routes"] = fetch_all(conn, ROUTES_SQL, {"since": since})
        out["domains"] = fetch_all(conn, DOMAINS_SQL, {"since": since, "top": TOP})
        out["competitions"] = fetch_all(conn, COMPETITIONS_SQL, {"since": since, "top": TOP})
    if there.get("stories"):
        rows = fetch_all(conn, STORIES_SQL, {"since": since})
        stored = {str(r["country"] or "") for r in rows}
        for r in rows:
            r["country"] = canonical(r["country"]) or r["country"]
        merged = len(stored) - len({str(r["country"] or "") for r in rows})
        out["stories"] = {"total": sum(int(r["stories"]) for r in rows), "by_country": _count(rows, "country"),
                          "by_category": _count(rows, "category"), "by_level": _count(rows, "level"),
                          "country_labels_merged": merged}
    return out


__all__ = ["DAYS", "VERSION", "blockers", "coverage"]
