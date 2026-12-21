"""The cards of the tracked competitions read from the database, and their daily watch (IA-488; Plan Maestro, first axis, 4.2).

``fbi.competitions.card`` puts a competition's sheet, rules and data together and says what must be read again; it does not import the AI
layer, where the review of a season's zones lives (``fbi.ai.context``: ``REVIEWED_ZONES`` and the words each review read). This module
joins the two: it reads the cards with a read-only connection and checks each reviewed league season's newest table against its review's
words. ``watch_items`` is the watch for the owner's morning report (``apps.worker.scheduler``, IA-485's report): never raises.
"""

from __future__ import annotations

from datetime import date
from typing import Any

import psycopg
from psycopg.rows import dict_row

from fbi.ai import context as ai_context
from fbi.competitions import card as cd
from fbi.competitions import sheet as sh


def cards(conn: psycopg.Connection[Any], today: date, league: int | None = None) -> list[cd.Card]:
    """The cards of the tracked competitions (or one), each league season whose zones were reviewed checked against its review's words."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(cd.CARD_SQL, {"league": league, "ahead": cd.NEXT_DAYS, "window": cd.WINDOW_DAYS})
        rows = [dict(r) for r in cur.fetchall()]
    out = []
    for r in rows:
        changed = words_changed(conn, r)
        out.append(cd.card_of(r, today=today, zones_reviewed=ai_context.zone_review_of, words_changed=changed))
    return out


def words_changed(conn: psycopg.Connection[Any], row: dict[str, Any]) -> bool | None:
    """Whether the provider words the newest table of a reviewed league season otherwise than at its review (IA-379); None when it does not
    apply (not a league, no season, a season nobody reviewed, no table)."""
    if row.get("competition_type") != sh.LEAGUE or row.get("season") is None:
        return None
    key = (int(row["provider_league_id"]), int(row["season"]))
    if not ai_context.zone_review_of(key):
        return None
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(cd.TABLE_WORDS_SQL, {"league": key[0], "season": key[1]})
        found = cur.fetchall()
    if not found:
        return None
    groups: dict[str, list[ai_context.TableRow]] = {}
    for x in found:
        groups.setdefault(str(x["group_key"]), []).append(ai_context.TableRow(0, int(x["rank"]), 0, 0, x["description"]))
    return any(not ai_context.words_as_reviewed_of(key, group, rows) for group, rows in groups.items())


def watch_items(conn: psycopg.Connection[Any], *, today: date) -> list[cd.WatchItem] | None:
    """What must be read again today, for the owner's morning report; None when it cannot be read (the report goes without it)."""
    try:
        return cd.watch(cards(conn, today), today=today)
    except (psycopg.Error, sh.SheetError, ValueError):
        return None


__all__ = ["cards", "watch_items", "words_changed"]
