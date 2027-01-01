"""The cards of the tracked competitions read from the database, and their daily watch (IA-488, IA-494; Plan Maestro, first axis, 4.2).

``fbi.competitions.card`` puts a competition's sheet, rules and data together and says what must be read again; it does not import the AI
layer, where the review of a season's zones lives (``fbi.ai.context``: ``REVIEWED_ZONES`` and the words each review read). This module
joins the two: it reads the cards with a read-only connection and checks each reviewed league season's newest table against its review's
words. ``watch_items`` is the watch for the owner's morning report (``apps.worker.scheduler``, IA-485's report): never raises.

IA-494 adds the four readings of ``fbi.competitions.season_watch``: the seasons the provider opens, every rulebook of a season being played
against the provider's own table, the matches that never got their result, and the readings with a date
(``config/competitions/review_calendar.yaml``). Each is read apart: one that fails is left out and said (``log``), the others go.

IA-497 adds the zones: what readers are told of each place of a league table being played (``fbi.ai.context.row_zones``) against the places of
its own rulebook. On 22-dic-2026 that comparison, made by hand, found one league told wrong (Hungary's 11th, «descenso directo»).
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime, timedelta
from typing import Any

import psycopg
from psycopg.rows import dict_row

from fbi.ai import context as ai_context
from fbi.competitions import card as cd
from fbi.competitions import review_calendar as rc
from fbi.competitions import rules as rl
from fbi.competitions import season_tables as st
from fbi.competitions import season_watch as sw
from fbi.competitions import sheet as sh
from fbi.competitions import table_check as tc
from fbi.competitions import table_read as tr
from fbi.competitions import zone_words as zw
from fbi.competitions.reserves import OWN_NAMES
from fbi.core.logging import get_logger

log = get_logger(__name__)


def cards(conn: psycopg.Connection[Any], today: date, league: int | None = None) -> list[cd.Card]:
    """The cards of the tracked competitions (or one), each league season whose zones were reviewed checked against its review's words."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(cd.CARD_SQL, {"league": league, "ahead": cd.NEXT_DAYS, "window": cd.WINDOW_DAYS, "own_names": sorted(OWN_NAMES)})
        rows = [dict(r) for r in cur.fetchall()]
    out = []
    for r in rows:
        changed = words_changed(conn, r)
        out.append(cd.card_of(r, today=today, zones_reviewed=ai_context.zone_review_of, words_changed=changed))
    return out


def _worded(conn: psycopg.Connection[Any], league: int, season: int) -> dict[str, list[ai_context.TableRow]]:
    """The newest tables of a league season with the provider's words on each rank (no points: only the words are read)."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(cd.TABLE_WORDS_SQL, {"league": league, "season": season})
        found = cur.fetchall()
    groups: dict[str, list[ai_context.TableRow]] = {}
    for x in found:
        if x["rank"] is not None:
            groups.setdefault(str(x["group_key"]), []).append(ai_context.TableRow(0, int(x["rank"]), 0, 0, x["description"]))
    return groups


def words_changed(conn: psycopg.Connection[Any], row: dict[str, Any]) -> bool | None:
    """Whether the provider words the newest table of a reviewed league season otherwise than at its review (IA-379); None when it does not
    apply (not a league, no season, a season nobody reviewed, no table). IA-497: a table whose places its rulebook says is told by the
    rulebook, whatever the provider writes on it."""
    if row.get("competition_type") != sh.LEAGUE or row.get("season") is None:
        return None
    key = (int(row["provider_league_id"]), int(row["season"]))
    if not ai_context.zone_review_of(key):
        return None
    groups = _worded(conn, *key)
    if not groups:
        return None
    return any(zw.told_table(*key, group, len(rows)) is None and not ai_context.words_as_reviewed_of(key, group, rows)
               for group, rows in groups.items())


def told(league_season: tuple[int, int], group: str, rows: list[ai_context.TableRow], *, library: rl.Library | None = None
         ) -> dict[int, tuple[str, str | None]] | None:
    """What readers are told of each rank of a table worded as ``rows`` (zone and exact place), or None when its zones are not told at all.
    Every side is given a point more than the next one: only the words of each place are read."""
    table = zw.told_table(*league_season, group, len(rows), library=library)
    words = {r.rank: r.description for r in rows} if table is None else zw.words(table, (r.rank for r in rows))
    ordered = [ai_context.TableRow(i, r.rank, len(rows) - i, 1, words.get(r.rank)) for i, r in enumerate(sorted(rows, key=lambda r: r.rank))]
    zones = ai_context.row_zones(ordered, league_season=league_season, group=group, with_places=True)
    return None if zones is None else {r.rank: zones[r.team_id] for r in ordered if r.team_id in zones}


def season_items(conn: psycopg.Connection[Any], *, at: datetime, library: rl.Library | None = None) -> list[cd.WatchItem]:
    """The newest seasons of the provider that need a reading (``season_watch.seasons``)."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sw.SEASONS_SQL, {"now": at, "ahead": sw.AHEAD_DAYS})
        rows = [dict(r) for r in cur.fetchall()]
    return sw.seasons(rows, today=at.date(), zones_reviewed=ai_context.zone_review_of, library=library)


def result_items(conn: psycopg.Connection[Any], *, at: datetime) -> list[cd.WatchItem]:
    """The matches past their day that the provider never closed (``season_watch.results``)."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sw.RESULTS_SQL, {"now": at, "ahead": sw.AHEAD_DAYS, "from": sw.MISSING_FROM})
        rows = [dict(r) for r in cur.fetchall()]
    return sw.results(rows, today=at.date())


def _playing(conn: psycopg.Connection[Any], at: datetime, lib: rl.Library) -> list[dict[str, Any]]:
    """The seasons with a rulebook that have a match in the days around ``at``."""
    ids = sorted({f.rules.league_id for f in lib.files if f.rules.state != "retired"})
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sw.PLAYING_SQL, {"ids": ids, "now": at, "ahead": sw.AHEAD_DAYS, "over": sw.OVER_DAYS})
        return [dict(r) for r in cur.fetchall()]


def zone_items(conn: psycopg.Connection[Any], *, at: datetime, library: rl.Library | None = None) -> list[cd.WatchItem]:
    """IA-497: the league tables being played of which readers are told a place that is not the one of the season's own rulebook."""
    lib = library or rl.library()
    out: list[cd.WatchItem] = []
    for p in _playing(conn, at, lib):
        key = (int(p["id"]), int(p["season"]))
        answer = lib.rules_for(*key)
        if not isinstance(answer, rl.Coded):
            continue
        for group, rows in _worded(conn, *key).items():
            zones = told(key, group, rows, library=lib)
            differ = [] if zones is None else zw.compared(zones, answer.rules, len(rows))
            if differ:
                more = f" (y {len(differ) - 3} más)" if len(differ) > 3 else ""
                out.append(cd.WatchItem(key[0], str(p["name"]), None if p["country"] is None else str(p["country"]), "zones_differ",
                                        f"«{group}», {'; '.join(differ[:3])}{more}", int(p["ahead"])))
    return out


def table_items(conn: psycopg.Connection[Any], *, at: datetime, library: rl.Library | None = None) -> list[cd.WatchItem]:
    """Every rulebook, active or in shadow, of a season being played against the provider's newest tables and calendar."""
    lib = library or rl.library()
    out: list[cd.WatchItem] = []
    for p in _playing(conn, at, lib):
        league, season = int(p["id"]), int(p["season"])
        answer = lib.rules_for(league, season, include_shadow=True)
        if not isinstance(answer, rl.Coded):
            continue
        matches = tr.matches(conn, league, tr.seasons_needed(answer.rules, season))
        provider = tr.provider_tables(conn, league, season)
        decisions = st.load_decisions(league)
        checks = tc.check(answer.rules, season, matches, provider, decisions=decisions)
        problems = [x for x in st.apply_decisions(matches, decisions).problems if x.startswith("decision ")]
        out.extend(sw.tables(league, str(p["name"]), None if p["country"] is None else str(p["country"]), int(p["ahead"]), answer.rules, checks,
                             tc.calendar(answer.rules, season, matches, since=at.date() - timedelta(days=sw.OVER_DAYS)),
                             tr.names(conn, league, season), problems=problems))
    return out


def watch_items(conn: psycopg.Connection[Any], *, at: datetime) -> list[cd.WatchItem] | None:
    """What must be read again today, for the owner's morning report; None when the cards cannot be read (the report goes without it)."""
    today = at.date()
    try:
        own = cd.watch(cards(conn, today), today=today)
    except (psycopg.Error, sh.SheetError, ValueError):
        return None

    def part(name: str, read: Callable[[], list[cd.WatchItem]]) -> list[cd.WatchItem]:
        try:
            return read()
        except (psycopg.Error, ValueError) as exc:  # a rulebook or a calendar that does not hold is a ValueError too
            log.warning("ai.competition_watch.part_unread", part=name, error=f"{type(exc).__name__}: {exc}"[:300])
            return []

    seasons = part("seasons", lambda: season_items(conn, at=at))
    planned = part("calendar", lambda: sw.calendar(rc.loaded(), today=today))
    dated = {i for r in rc.loaded().due(today) for i in r.leagues} if planned else set()
    return sw.merge(own, seasons, planned, part("tables", lambda: table_items(conn, at=at)), part("zones", lambda: zone_items(conn, at=at)),
                    part("results", lambda: result_items(conn, at=at)), dated=dated)


__all__ = ["cards", "result_items", "season_items", "table_items", "told", "watch_items", "words_changed", "zone_items"]
