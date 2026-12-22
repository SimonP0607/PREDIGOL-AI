"""Who played in a match, how long and what he did, with the provider's sheet of players or without it (UX-379): what the pages of a player
and of a club add up.

The provider writes a sheet of the players - minutes, rating, shots, passes - of some matches only: on 22-dic-2026, 79 of the 200
competitions measured by C-16 had none and 25 more had them of less than 80 % of their matches. Those pages read the sheets alone, so a man
of those leagues had no season: Fredy Montero, 30 goals in Colombia's second division of 2026, showed as «Temporada» his 7 goals of 2024 in
another club. What such a match does have is its line-ups and its events.

* **An appearance** is a match in which he has a sheet with minutes or, when his side has none, a finished match in which he was in the
  eleven or came on. The event of a substitution names who goes off and who comes on (``fbi.knowledge.events``); in one of forty the
  provider writes them the other way round, so the first one that names a man on the bench brings him on. Without a single substitution
  in the match nobody knows who came on nor who stayed until the end: it is no appearance, as before.
* **Its minutes** are the sheet's or, without one, the clock's: from his coming on (0 for the eleven) to his going off, substituted or sent
  off, or to the end (90, or 120 after extra time). Measured on 48 Premier League matches that have both, 1,470 appearances: 1,423 are the
  sheet's minutes and 1,462 within one of them (99.5 %).
* **What he did** - goals, assists, cards - is what the match tells, by the rule of the competition's page (``fbi.knowledge.season_leaders``,
  IA-503): its events when they add up to his side's score, else its sheet. So a man has the same goals in the list of scorers, in his page
  and in his club's (D. Calvert-Lewin had 10, 9 and 9). It is told from ``RECENT`` on; the matches before with a sheet keep the sheet's.
* **A figure nobody records** is None, never a 0. A man is given no goal only where every goal of his side has its scorer. The rest is
  recorded where he has a sheet (his assists, when it has detail: BE-125) and, without one, where the competition season records it
  (``season_leaders.Season.given``), read once for everybody (``season_count``).

Reads only; writes nothing; 0 provider requests.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Any, Final

from fbi.api.cache import shared
from fbi.api.repositories import Conn, fetch_all
from fbi.knowledge import events as ev
from fbi.knowledge import season_leaders as sl

COUNT_SECONDS: Final = 300
"""How long the count of a competition season is kept, as its page keeps its lists."""
RECENT: Final = timedelta(days=500)
"""The matches told anew: this season and the one before. An older one with a sheet keeps the sheet's figures."""
FULL_TIME: Final = 90
EXTRA_TIME: Final = 120
FIGURES: Final[tuple[str, ...]] = ("goals", "penalties_scored", "assists", "yellow_cards", "red_cards")
"""What a match tells of a man; the names are the sheet's columns."""
KIND: Final[dict[str, sl.Kind]] = {"goals": "topscorers", "penalties_scored": "topscorers", "assists": "topassists",
                                   "yellow_cards": "topyellowcards", "red_cards": "topredcards"}
"""The list of the season that says whether it records the figure."""

_SHEET: Final = """ps.fixture_id, ps.team_side, ps.provider_player_id, NOT COALESCE(ps.is_substitute, false) AS started, ps.minutes,
         NULLIF(ps.rating, 0)::float AS rating, true AS sheet, ps.goals, ps.penalties_scored, ps.assists, ps.yellow_cards, ps.red_cards,
         ps.passes_total IS NOT NULL AS detail, NULL::text AS position"""
_LINEUP: Final = """l.fixture_id, l.team_side, l.provider_player_id, l.is_starter, NULL, NULL, false, NULL, NULL, NULL, NULL, NULL, false, l.position"""
_MATCH: Final = """
SELECT m.*, f.kickoff_at, f.status_short, f.home_team_id, f.away_team_id, r.goals_home, r.goals_away, f.competition_season_id AS cs_id"""
_FROM: Final = """
  FROM mine m
  JOIN core.fixtures f ON f.id = m.fixture_id
  LEFT JOIN core.fixture_results r ON r.fixture_id = f.id"""

PLAYER_SQL: Final = f"""
WITH sheets AS MATERIALIZED (
  SELECT {_SHEET}
    FROM core.fixture_player_stats ps WHERE ps.provider_player_id = %(pid)s AND ps.source = 'api-football'
),
lineups AS MATERIALIZED (
  SELECT * FROM core.fixture_lineup_players l
   WHERE l.provider_player_id = %(pid)s AND l.source = 'api-football' AND NOT EXISTS (SELECT 1 FROM sheets s WHERE s.fixture_id = l.fixture_id)
),
mine AS (
  SELECT * FROM sheets WHERE minutes > 0
  UNION ALL
  SELECT {_LINEUP}
    FROM lineups l
   WHERE NOT EXISTS (SELECT 1 FROM core.fixture_player_stats s WHERE s.fixture_id = l.fixture_id AND s.source = 'api-football'
                        AND s.team_side = l.team_side AND s.minutes > 0)
){_MATCH}, cs.season, c.id AS competition_id, c.name AS competition, c.country, t.id AS team_id, t.name AS team, o.name AS opponent,
       COALESCE(k.is_national, t.is_national, false) AS national{_FROM}
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
  JOIN core.teams t ON t.id = CASE m.team_side WHEN 'home' THEN f.home_team_id ELSE f.away_team_id END
  JOIN core.teams o ON o.id = CASE m.team_side WHEN 'home' THEN f.away_team_id ELSE f.home_team_id END
  LEFT JOIN core.team_kind k ON k.team_id = t.id
 WHERE f.kickoff_at <= %(now)s AND (m.sheet OR f.status_group = 'finished')
 ORDER BY f.kickoff_at DESC, m.fixture_id DESC
"""
"""Every match of a man with a sheet, or a line-up where his side has no sheet; the latest first. His own sheets are looked at first: the
other question - has anyone of his side one? - reads the match's page of the table, and is asked of the matches without his alone."""
SIDES_SQL: Final = f"""
WITH x AS (SELECT * FROM unnest(%(ids)s::bigint[], %(sides)s::text[]) AS u(fixture_id, side)),
sheets AS MATERIALIZED (
  SELECT {_SHEET}
    FROM x JOIN core.fixture_player_stats ps ON ps.fixture_id = x.fixture_id AND ps.team_side = x.side
   WHERE ps.source = 'api-football' AND ps.minutes > 0
),
mine AS (
  SELECT * FROM sheets
  UNION ALL
  SELECT {_LINEUP}
    FROM x JOIN core.fixture_lineup_players l ON l.fixture_id = x.fixture_id AND l.team_side = x.side
   WHERE l.source = 'api-football' AND NOT EXISTS (SELECT 1 FROM sheets s WHERE s.fixture_id = l.fixture_id)
){_MATCH}{_FROM}
 WHERE m.sheet OR f.status_group = 'finished'
 ORDER BY f.kickoff_at DESC, m.fixture_id DESC
"""
"""The same for every man of one side of each match."""
EVENTS_SQL: Final = """
SELECT e.fixture_id, e.seq, e.minute, e.extra_minute, e.team_side, e.event_type, e.detail, e.comments, e.provider_player_id, e.player_name,
       e.provider_assist_id, e.assist_name
  FROM core.fixture_events e
 WHERE e.fixture_id = ANY(%(ids)s) AND e.source = 'api-football' AND e.event_type IN ('Goal', 'Card', 'subst')
"""


@dataclass(frozen=True, slots=True)
class Appearance:
    """A man in a match (the module's text says when he has one)."""

    fixture_id: int
    player: int
    """The provider's number."""
    side: str
    kickoff_at: datetime
    started: bool
    minutes: int
    sheet: bool
    rating: float | None
    figures: Mapping[str, int | None]
    """``FIGURES``; None: not recorded."""
    cs_id: int
    row: Mapping[str, Any]
    """The line of ``PLAYER_SQL`` or ``SIDES_SQL`` it comes from."""


# ── the clock ───────────────────────────────────────────────────────────────────────────────────────────────────────


def minutes_of(player: int, started: bool, read: Sequence[ev.Event], length: int) -> int | None:
    """His minutes by the clock of the match (``read``: its events; ``length``: 90 or 120); None when he stayed on the bench or the match
    records no substitution. Pure."""
    subs = [e for e in read if e.kind == ev.SUBSTITUTION]
    if not subs:
        return None
    his = [e.minute for e in subs if player in (e.player_id, e.assist_id)]
    if not started and not his:
        return None
    on, rest = (0, his) if started else (his[0], his[1:])
    out = [*rest, *(e.minute for e in read if e.kind in ev.DISMISSALS and e.player_id == player and e.minute >= on)]
    return max(1, min([length, *out]) - min(on, length))


def _length(status: str | None) -> int:
    return EXTRA_TIME if status in ("AET", "PEN") else FULL_TIME


# ── what a match tells ──────────────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class Sources:
    """The events of some matches and the lines of their sheets with a goal or an assist, by match."""

    events: Mapping[int, Sequence[ev.RawEvent]]
    sheets: Mapping[int, Sequence[sl.SheetLine]]


def sources(conn: Conn, ids: Collection[int]) -> Sources:
    events: dict[int, list[ev.RawEvent]] = defaultdict(list)
    sheets: dict[int, list[sl.SheetLine]] = defaultdict(list)
    if ids:
        for r in fetch_all(conn, EVENTS_SQL, {"ids": sorted(ids)}):
            events[int(r["fixture_id"])].append(ev.RawEvent(
                seq=int(r["seq"]), minute=int(r["minute"]), extra_minute=r["extra_minute"], side=r["team_side"], event_type=r["event_type"],
                detail=r["detail"], comments=r["comments"], player_id=r["provider_player_id"], player_name=r["player_name"],
                assist_id=r["provider_assist_id"], assist_name=r["assist_name"]))
        for r in fetch_all(conn, sl.SHEETS_SQL, {"ids": sorted(ids)}):
            sheets[int(r["fixture_id"])].append(sl.SheetLine(
                side=r["team_side"], player=int(r["provider_player_id"]), name=r["player_name"], goals=int(r["goals"]),
                penalties=int(r["penalties"]), assists=int(r["assists"])))
    return Sources(events, sheets)


def count_side(rows: Iterable[Mapping[str, Any]], told: Sources) -> sl.Season:
    """The count of one side of each match (``rows``: a line of its men in each one): the men of a club, not its rivals'. Pure."""
    matches: dict[int, sl.Match] = {}
    events: dict[int, list[ev.RawEvent]] = {}
    sheets: dict[int, list[sl.SheetLine]] = {}
    for r in rows:
        fid, side = int(r["fixture_id"]), str(r["team_side"])
        if fid in matches or r["goals_home"] is None or r["goals_away"] is None:
            continue
        home = side == "home"
        matches[fid] = sl.Match(id=fid, home=int(r["home_team_id"]), away=int(r["away_team_id"]), goals_home=int(r["goals_home"]) if home else 0,
                                goals_away=0 if home else int(r["goals_away"]), extra_time=_length(r["status_short"]) == EXTRA_TIME,
                                kickoff_at=r["kickoff_at"])
        events[fid] = [e for e in told.events.get(fid, ()) if e.side == side and e.event_type != "subst"]
        sheets[fid] = [s for s in told.sheets.get(fid, ()) if s.side == side]
    return sl.unify(sl.count(matches.values(), events, sheets), ())


def of_man(season: sl.Season, player: int) -> dict[str, int]:
    """What the count gives a man, by figure; zeros for one it does not name."""
    t = season.players.get(player) or next((t for t in season.players.values() if player in t.ids), None)
    if t is None:
        return dict.fromkeys(FIGURES, 0)
    return {"goals": t.goals, "penalties_scored": t.penalties, "assists": t.assists, "yellow_cards": t.yellows, "red_cards": t.reds}


@shared(COUNT_SECONDS)
def season_count(conn: Conn, cs_id: int) -> tuple[sl.Season, datetime | None]:
    """The count of a competition season, every match of it, once for all the pages that say it."""
    return sl.read(conn, cs_id)


def recorded(conn: Conn, cs_id: int) -> frozenset[str]:
    """The figures the competition season records."""
    season, _ = season_count(conn, cs_id)
    return frozenset(f for f in FIGURES if season.given(KIND[f]))


def _told(a: Appearance, told: Sources, given: Collection[str]) -> Appearance:
    """His figures as his match tells them (the module's text says when a 0 is one). ``given``: what the season records, for a match
    without a sheet. What the match does not settle - a goal of his side without a scorer, no card in its events - stays as his sheet has
    it, and so does a match without a stored score or without any line. Pure."""
    one = count_side([a.row], told)
    if not one.seen:
        return a
    his, whole = of_man(one, a.player), one.unnamed == 0
    booked = any(e.event_type == "Card" for e in told.events.get(a.fixture_id, ()))
    out: dict[str, int | None] = {}
    for f in FIGURES:
        records = a.sheet or f in given
        if KIND[f] == "topscorers":
            zero = whole and records
        elif f == "assists":
            zero = bool(a.row["detail"]) or a.figures[f] is not None if a.sheet else records
        else:
            zero = records and (booked or not a.figures[f])
        out[f] = his[f] or (0 if zero else a.figures[f])
    return replace(a, figures=out)


# ── the men ─────────────────────────────────────────────────────────────────────────────────────────────────────────


def _appearances(rows: Iterable[Mapping[str, Any]], told: Sources) -> list[Appearance]:
    """The lines that are an appearance, with their minutes. Pure."""
    read: dict[int, list[ev.Event]] = {}
    out: list[Appearance] = []
    for r in rows:
        fid, player, minutes = int(r["fixture_id"]), int(r["provider_player_id"]), r["minutes"]
        if not r["sheet"]:
            length = _length(r["status_short"])
            if fid not in read:
                read[fid] = ev.normalize(told.events.get(fid, ()), extra_time=length == EXTRA_TIME)
            minutes = minutes_of(player, bool(r["started"]), read[fid], length)
        if minutes is not None:
            out.append(Appearance(
                fixture_id=fid, player=player, side=str(r["team_side"]), kickoff_at=r["kickoff_at"], started=bool(r["started"]),
                minutes=int(minutes), sheet=bool(r["sheet"]), rating=r["rating"], cs_id=int(r["cs_id"]), row=r,
                figures={f: None if r[f] is None else int(r[f]) for f in FIGURES}))
    return out


def of_player(conn: Conn, provider_id: int, now: datetime) -> list[Appearance]:
    """His appearances, the latest first, each with what its match tells (``RECENT``)."""
    rows = fetch_all(conn, PLAYER_SQL, {"pid": provider_id, "now": now})
    since = now - RECENT
    told = sources(conn, {int(r["fixture_id"]) for r in rows if not r["sheet"] or r["kickoff_at"] >= since})
    found = _appearances(rows, told)
    given = {cs: recorded(conn, cs) for cs in {a.cs_id for a in found if not a.sheet and a.kickoff_at >= since}}
    return [_told(a, told, given.get(a.cs_id, ())) if not a.sheet or a.kickoff_at >= since else a for a in found]


@dataclass(frozen=True, slots=True)
class Sum:
    """What some appearances of a man add up to."""

    apps: int
    starts: int
    minutes: int
    rating: float | None
    figures: Mapping[str, int | None]
    last_played: datetime


def summed(found: Sequence[Appearance]) -> Sum:
    """Of one man, at least one. A figure is summed over the matches that record it; None when none does. The rating is the mean of the
    rated ones. Pure."""
    rated = [a.rating for a in found if a.rating is not None]
    figures = {f: sum(v for v in values if v is not None) if any(v is not None for v in values) else None
               for f in FIGURES for values in ([a.figures[f] for a in found],)}
    return Sum(apps=len(found), starts=sum(a.started for a in found), minutes=sum(a.minutes for a in found),
               rating=sum(rated) / len(rated) if rated else None, figures=figures, last_played=max(a.kickoff_at for a in found))


@dataclass(frozen=True, slots=True)
class Club:
    """Some matches of a club: how many tell who played (``known``) and what each man adds up to over them, by the provider's number."""

    known: int
    men: Mapping[int, Sum]


def of_club(conn: Conn, sides: Mapping[int, str], league: int | None) -> Club:
    """What every man of a club adds up to over some of its matches (``sides``: match -> the club's side). ``league``: the competition
    season that says what is recorded where the club's matches have no sheet."""
    if not sides:
        return Club(0, {})
    ids = sorted(sides)
    rows = fetch_all(conn, SIDES_SQL, {"ids": ids, "sides": [sides[i] for i in ids]})
    told = sources(conn, ids)
    found = _appearances(rows, told)
    season = count_side(rows, told)
    measured = {f for f in FIGURES if any(a.figures[f] is not None for a in found)}
    if league is not None and any(not a.sheet for a in found):
        measured |= recorded(conn, league)
    men: dict[int, list[Appearance]] = defaultdict(list)
    for a in found:
        men[a.player].append(a)
    out: dict[int, Sum] = {}
    for player, his in men.items():
        given = of_man(season, player) if season.seen else dict.fromkeys(FIGURES, 0)
        out[player] = replace(summed(his), figures={f: given[f] if given[f] or f in measured else None for f in FIGURES})
    return Club(len({a.fixture_id for a in found}), out)
