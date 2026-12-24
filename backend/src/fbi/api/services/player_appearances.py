"""Who played in a match, how long and what he did, with the provider's sheet of players or without it (UX-379): what the pages of a player
and of a club add up.

The provider writes a sheet of the players - minutes, rating, shots, passes - of some matches only: on 22-dic-2026, 79 of the 200
competitions measured by C-16 had none and 25 more had them of less than 80 % of their matches. Those pages read the sheets alone, so a man
of those leagues had no season: Fredy Montero, 30 goals in Colombia's second division of 2026, showed as «Temporada» his 7 goals of 2024 in
another club. What such a match does have is its line-ups and its events.

* **An appearance** is a match in which he has a sheet with minutes or, when his side has none, a finished match in which he was in the
  eleven, came on, or scored. The event of a substitution names who goes off and who comes on (``fbi.knowledge.events``); in one of forty
  the provider writes them the other way round, so the first one that names a man on the bench brings him on.
* **A match without a line-up** (UX-385) still names the men of its goals and its substitutions: they played it. Who is named and nobody
  brings on was in the eleven. The others are not known: ``Sum.unknown`` says how many of those matches lie between his first and his last.
* **Its minutes** are the sheet's or, without one, the clock's: from his coming on (0 for the eleven) to his going off, substituted or sent
  off, or to the end (90, or 120 after extra time). Measured on 48 Premier League matches that have both, 1,470 appearances: 1,423 are the
  sheet's minutes and 1,462 within one of them (99.5 %). Without a single substitution in the match nobody knows who stayed until the
  end: he played, and his minutes are None.
* **What he did** - goals, assists, cards - is what the match tells, by the rule of the competition's page (``fbi.knowledge.season_leaders``,
  IA-503): its events when they add up to his side's score, else its sheet. It is told from ``RECENT`` on; the matches before with a sheet
  keep the sheet's.
* **His season** (UX-385) is the count of every match of his club in it (``of_club``), the one the list of scorers is made of, so a man has the
  same goals in the list, in his page, in his club's and in a match. Adding up his own appearances was not enough: on 22-dic-2026, about one in
  five of the leading scorers of the 200 competitions had fewer goals in their page than in the list, for the goals of the matches without a
  line-up and for the ones the provider gives to a second number of the same man (Yacouba Silue: his sheets under one, his line-ups and his
  goals under the other). ``season_leaders`` knows the numbers of each man.
* **A figure nobody records** is None, never a 0. A man is given no goal only where the goals of his side have their scorer. The rest is
  recorded where he has a sheet (his assists, when it has detail: BE-125) and, without one, where his club's matches record it
  (``season_leaders.Season.given``).

What it costs is the pages of the disk it reads, not the sums: on 22-dic-2026, with the server busy, the page of a man of 361 matches took 7.4 s
the first time and 0.4 the second. So a count of many matches is kept while they are the same (``lifetime``, UX-389), and a query reads what the page
says and nothing else.

Reads only; writes nothing; 0 provider requests.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from typing import Any, Final

from fbi.api.cache import kept
from fbi.api.repositories import Conn, fetch_all
from fbi.knowledge import events as ev
from fbi.knowledge import season_leaders as sl

COUNT_SECONDS: Final = 300
"""How long the count of some matches is kept while the newest is of the last day: its events and its sheets are still arriving."""
SETTLED_SECONDS: Final = 6 * 3600
"""And when it is older: only a correction of the provider changes it."""
RECENT: Final = timedelta(days=500)
"""The matches told anew: this season and the one before. An older one with a sheet keeps the sheet's figures."""
KNOWN_SHARE: Final = 0.8
"""The share of a club's matches that tell who played from which its men's appearances are all known, but for a match or two."""
FULL_TIME: Final = 90
EXTRA_TIME: Final = 120
FIGURES: Final[tuple[str, ...]] = ("goals", "penalties_scored", "assists", "yellow_cards", "red_cards")
"""What a match tells of a man; the names are the sheet's columns."""
KIND: Final[dict[str, sl.Kind]] = {"goals": "topscorers", "penalties_scored": "topscorers", "assists": "topassists",
                                   "yellow_cards": "topyellowcards", "red_cards": "topredcards"}
"""The list of the season that says whether it records the figure."""
PLAYS: Final = frozenset({ev.GOAL, ev.PENALTY_GOAL, ev.PENALTY_MISSED, ev.OWN_GOAL, ev.SHOOTOUT_GOAL, ev.SHOOTOUT_MISS})
"""The events of a man on the pitch. A card is not one: it is also shown to the bench."""

_SHEET: Final = """ps.fixture_id, ps.team_side, ps.provider_player_id, NOT COALESCE(ps.is_substitute, false) AS started, ps.minutes,
         NULLIF(ps.rating, 0)::float AS rating, true AS sheet, false AS named, ps.goals, ps.penalties_scored, ps.assists, ps.yellow_cards,
         ps.red_cards, ps.passes_total IS NOT NULL AS detail, NULL::text AS position"""
_LINEUP: Final = """l.fixture_id, l.team_side, l.provider_player_id, l.is_starter, NULL, NULL, false, false, NULL, NULL, NULL, NULL, NULL, false,
         l.position"""
_NAMED: Final = """x.fixture_id, x.side, %(man)s::int, NULL::boolean, NULL, NULL, false, true, NULL, NULL, NULL, NULL, NULL, false, NULL"""
_MATCH: Final = """f.kickoff_at, f.status_short, f.status_group = 'finished' AS finished, f.home_team_id, f.away_team_id, r.goals_home, r.goals_away,
       f.competition_season_id AS cs_id"""

PLAYER_SQL: Final = f"""
WITH sheets AS MATERIALIZED (
  SELECT {_SHEET}
    FROM core.fixture_player_stats_sided ps WHERE ps.provider_player_id = ANY(%(numbers)s::int[]) AND ps.source = 'api-football'
),
listed AS MATERIALIZED (
  SELECT l.fixture_id FROM core.fixture_lineup_players l WHERE l.provider_player_id = ANY(%(numbers)s::int[])
  EXCEPT
  SELECT fixture_id FROM sheets
),
lineups AS MATERIALIZED (
  SELECT l.* FROM listed JOIN core.fixture_lineup_players_sided l ON l.fixture_id = listed.fixture_id
   WHERE l.provider_player_id = ANY(%(numbers)s::int[]) AND l.source = 'api-football'
),
mine AS (
  SELECT * FROM sheets WHERE minutes > 0
  UNION ALL
  SELECT {_LINEUP}
    FROM lineups l
   WHERE NOT EXISTS (SELECT 1 FROM core.fixture_player_stats_sided s WHERE s.fixture_id = l.fixture_id AND s.source = 'api-football'
                        AND s.team_side = l.team_side AND s.minutes > 0)
  UNION ALL
  SELECT {_NAMED}
    FROM unnest(%(named)s::bigint[], %(named_sides)s::text[]) AS x(fixture_id, side)
)
SELECT m.*, {_MATCH}, cs.season, c.id AS competition_id, c.name AS competition, c.country, t.id AS team_id, t.name AS team, o.name AS opponent,
       COALESCE(k.is_national, t.is_national, false) AS national
  FROM mine m
  JOIN core.fixtures f ON f.id = m.fixture_id
  LEFT JOIN LATERAL (SELECT x.goals_home, x.goals_away FROM core.fixture_results x
                      WHERE x.fixture_id = f.id AND (NOT m.sheet OR f.kickoff_at >= %(since)s) LIMIT 1) r ON true
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
  JOIN core.teams t ON t.id = CASE m.team_side WHEN 'home' THEN f.home_team_id ELSE f.away_team_id END
  JOIN core.teams o ON o.id = CASE m.team_side WHEN 'home' THEN f.away_team_id ELSE f.home_team_id END
  LEFT JOIN core.team_kind k ON k.team_id = t.id
 WHERE f.kickoff_at <= %(now)s AND (m.sheet OR f.status_group = 'finished')
"""
"""Every match of a man, by his provider's numbers, with a sheet, or a line-up where his side has no sheet; and the ones in ``named``. His own
sheets are looked at first: the other question - has anyone of his side one? - reads the match's page of the table, and is asked of the
matches without his alone. His line-ups are listed from the index, and read for those too; the score, only of a match told anew (``_told``)."""
SIDES_SQL: Final = f"""
WITH x AS (SELECT * FROM unnest(%(ids)s::bigint[], %(sides)s::text[]) AS u(fixture_id, side)),
sheets AS MATERIALIZED (
  SELECT {_SHEET}
    FROM x JOIN core.fixture_player_stats_sided ps ON ps.fixture_id = x.fixture_id AND ps.team_side = x.side
   WHERE ps.source = 'api-football' AND ps.minutes > 0
)
SELECT * FROM sheets
UNION ALL
SELECT {_LINEUP}
  FROM x JOIN core.fixture_lineup_players_sided l ON l.fixture_id = x.fixture_id AND l.team_side = x.side
 WHERE l.source = 'api-football' AND NOT EXISTS (SELECT 1 FROM sheets s WHERE s.fixture_id = l.fixture_id)
"""
"""The same for every man of one side of each match."""
MATCHES_SQL: Final = f"""
SELECT x.fixture_id, x.side AS team_side, {_MATCH}
  FROM unnest(%(ids)s::bigint[], %(sides)s::text[]) AS x(fixture_id, side)
  JOIN core.fixtures f ON f.id = x.fixture_id
  LEFT JOIN core.fixture_results r ON r.fixture_id = f.id
"""
PLAYED_SQL: Final = """
SELECT count(*) AS n, max(f.kickoff_at) AS newest FROM core.fixtures f WHERE f.competition_season_id = %(cs)s AND f.status_group = 'finished'
"""
SEASON_SQL: Final = """
SELECT f.id, CASE WHEN f.home_team_id = %(team)s THEN 'home' ELSE 'away' END AS side
  FROM core.fixtures f
 WHERE f.competition_season_id = %(cs)s AND f.status_group = 'finished' AND (f.home_team_id = %(team)s OR f.away_team_id = %(team)s)
"""
"""A team's finished matches of a competition season, each with its side."""
CLUBS_SQL: Final = """
WITH his AS (
  SELECT unnest(%(teams)s::bigint[]) AS team_id
  UNION
  SELECT m.team_id FROM core.squad_members m JOIN core.teams t ON t.id = m.team_id
   WHERE m.provider_player_id = %(number)s AND m.last_seen_at = t.squad_checked_at
  UNION
  SELECT t.id FROM core.player_spells s JOIN core.teams t ON t.provider_team_id = s.provider_team_id
   WHERE s.provider_player_id = %(number)s AND (s.valid_to IS NULL OR s.valid_to >= %(since)s)
)
SELECT his.team_id, f.competition_season_id AS cs_id FROM his JOIN core.fixtures f ON f.home_team_id = his.team_id
 WHERE f.status_group = 'finished' AND f.kickoff_at >= %(since)s AND f.kickoff_at <= %(now)s
UNION
SELECT his.team_id, f.competition_season_id FROM his JOIN core.fixtures f ON f.away_team_id = his.team_id
 WHERE f.status_group = 'finished' AND f.kickoff_at >= %(since)s AND f.kickoff_at <= %(now)s
"""
"""The competition seasons in which the teams of a man - of his matches, of the squads of now and of his history - have played lately: in a league
without line-ups nothing else says where he plays."""
EVENTS_SQL: Final = """
SELECT e.fixture_id, e.seq, e.minute, e.extra_minute, e.team_side, e.event_type, e.detail, e.comments, e.provider_player_id, e.player_name,
       e.provider_assist_id, e.assist_name
  FROM core.fixture_events_sided e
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
    started: bool | None
    """None: no line-up says it, nor his match's substitutions."""
    minutes: int | None
    """None: he played, and nobody knows how long."""
    sheet: bool
    rating: float | None
    figures: Mapping[str, int | None]
    """``FIGURES``; None: not recorded."""
    cs_id: int
    row: Mapping[str, Any]
    """The line it comes from."""
    named: bool = False
    """Only the events of the match name him: no sheet nor line-up has him."""


# ── the clock ───────────────────────────────────────────────────────────────────────────────────────────────────────


def clock(numbers: Collection[int], started: bool | None, read: Sequence[ev.Event], length: int) -> tuple[bool | None, int | None] | None:
    """Whether he was in the eleven, and his minutes by the clock of the match (``read``: its events; ``length``: 90 or 120); None when he did
    not play. ``started``: what the line-up says; None without one. Pure."""
    subs = [e for e in read if e.kind == ev.SUBSTITUTION]
    his = [e for e in subs if e.player_id in numbers or e.assist_id in numbers]
    plays = any((e.kind in PLAYS and e.player_id in numbers) or (e.kind == ev.GOAL and e.assist_id in numbers) for e in read)
    if started is None and subs and (his or plays):
        started = not his or his[0].assist_id not in numbers
    if not (started or his or plays):
        return None
    if not subs or not (started or his):
        return started, None
    on, rest = (0, his) if started else (his[0].minute, his[1:])
    out = [*(e.minute for e in rest), *(e.minute for e in read if e.kind in ev.DISMISSALS and e.player_id in numbers and e.minute >= on)]
    return started, max(1, min([length, *out]) - min(on, length))


def named_men(read: Sequence[ev.Event]) -> dict[int, str]:
    """The men the events of a match show on the pitch, by the provider's number, and the side of each. Pure."""
    out: dict[int, str | None] = {}
    for e in read:
        if e.kind in PLAYS and e.player_id:
            out[e.player_id] = e.player_side
        if e.kind == ev.SUBSTITUTION and e.player_id:
            out[e.player_id] = e.side
        if e.kind in (ev.GOAL, ev.SUBSTITUTION) and e.assist_id:
            out[e.assist_id] = e.side
    return {i: side for i, side in out.items() if side in sl.SIDES}


def _length(status: str | None) -> int:
    return EXTRA_TIME if status in ("AET", "PEN") else FULL_TIME


# ── what a match tells ──────────────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class Sources:
    """The events of some matches and the lines of their sheets with a goal or an assist, by match."""

    events: Mapping[int, Sequence[ev.RawEvent]]
    sheets: Mapping[int, Sequence[sl.SheetLine]]

    def read(self, match: Mapping[str, Any]) -> list[ev.Event]:
        return ev.normalize(self.events.get(int(match["fixture_id"]), ()), extra_time=_length(match["status_short"]) == EXTRA_TIME)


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


def count_side(matches: Iterable[Mapping[str, Any]], told: Sources) -> sl.Season:
    """The count of one side of each match (``matches``: a line of each one, with its side): the men of a club, not its rivals'. A man with two
    numbers is two here. Pure."""
    games: dict[int, sl.Match] = {}
    events: dict[int, list[ev.RawEvent]] = {}
    sheets: dict[int, list[sl.SheetLine]] = {}
    for r in matches:
        fid, side = int(r["fixture_id"]), str(r["team_side"])
        if fid in games or r["goals_home"] is None or r["goals_away"] is None:
            continue
        home = side == "home"
        games[fid] = sl.Match(id=fid, home=int(r["home_team_id"]), away=int(r["away_team_id"]), goals_home=int(r["goals_home"]) if home else 0,
                              goals_away=0 if home else int(r["goals_away"]), extra_time=_length(r["status_short"]) == EXTRA_TIME,
                              kickoff_at=r["kickoff_at"])
        events[fid] = [e for e in told.events.get(fid, ()) if e.side == side and e.event_type != "subst"]
        sheets[fid] = [s for s in told.sheets.get(fid, ()) if s.side == side]
    return sl.count(games.values(), events, sheets)


def of_man(season: sl.Season, numbers: Collection[int]) -> dict[str, int]:
    """What the count gives a man, by figure; zeros for one it does not name."""
    his = [t for t in season.players.values() if t.key in numbers or not t.ids.isdisjoint(numbers)]
    return {"goals": sum(t.goals for t in his), "penalties_scored": sum(t.penalties for t in his), "assists": sum(t.assists for t in his),
            "yellow_cards": sum(t.yellows for t in his), "red_cards": sum(t.reds for t in his)}


def lifetime(newest: datetime | None) -> float:
    """How long the count of some matches is kept, the newest of them played at ``newest``."""
    return SETTLED_SECONDS if newest is not None and datetime.now(UTC) - newest > timedelta(days=1) else COUNT_SECONDS


def season_mark(conn: Conn, cs_id: int) -> tuple[int, datetime | None]:
    """The finished matches of a competition season and when the newest was: a count of the season is good while they are the same."""
    r = fetch_all(conn, PLAYED_SQL, {"cs": cs_id})[0]
    return int(r["n"]), r["newest"]


def season_count(conn: Conn, cs_id: int) -> tuple[sl.Season, datetime | None]:
    """The count of a competition season, every match of it, once for all the pages that say it."""
    mark = season_mark(conn, cs_id)
    return kept("season_count", cs_id, mark, lambda _: lifetime(mark[1]), lambda: sl.read(conn, cs_id))


def _told(a: Appearance, told: Sources, given: Collection[str], numbers: Collection[int]) -> Appearance:
    """His figures as his match tells them (the module's text says when a 0 is one). ``given``: what his club's matches record, for one
    without a sheet; ``numbers``: all of his. What the match does not settle - a goal of his side without a scorer, no card in its events -
    stays as his sheet has it, and so does a match without a stored score or without any line. Pure."""
    one = sl.unify(count_side([a.row], told), ())
    if not one.matches or not (told.events.get(a.fixture_id) or told.sheets.get(a.fixture_id)):
        return a
    his, whole = of_man(one, numbers), one.unnamed == 0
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


# ── the men of a club ───────────────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class Sum:
    """What some appearances of a man add up to."""

    apps: int
    starts: int
    minutes: int | None
    """Of the matches that tell them; None when none does."""
    rating: float | None
    figures: Mapping[str, int | None]
    last_played: datetime
    unknown: int = 0
    """The matches of his side between his first and his last that do not tell who played: he may be in them."""


@dataclass(frozen=True, slots=True)
class Club:
    """Some matches of a club and what each of its men adds up to over them."""

    played: int = 0
    known: int = 0
    """The ones that tell who played, by a sheet or a line-up."""
    newest: datetime | None = None
    men: Mapping[int, Sum] = field(default_factory=dict)
    """By any of the provider's numbers of each."""
    numbers: Mapping[int, frozenset[int]] = field(default_factory=dict)
    """All the numbers of a man with more than one, by each of them."""
    first: frozenset[int] = frozenset()
    """One number of every man: the one with a file, where he has two."""
    named: Mapping[int, Mapping[int, str]] = field(default_factory=dict)
    """The matches only the events name a man in, and his side in each."""
    given: frozenset[str] = frozenset()
    """The figures its matches record without a sheet."""

    @property
    def tells(self) -> bool:
        """Its matches tell who played them, but for a few."""
        return self.known >= KNOWN_SHARE * self.played


def _appearance(r: Mapping[str, Any], numbers: Collection[int], read: Sequence[ev.Event]) -> Appearance | None:
    """A line of ``PLAYER_SQL`` or ``SIDES_SQL`` as an appearance, or None when he stayed on the bench. ``read``: the events of a match without
    a sheet. Pure."""
    started, minutes = r["started"], r["minutes"]
    if not r["sheet"]:
        found = clock(numbers, started, read, _length(r["status_short"]))
        if found is None:
            return None
        started, minutes = found
    return Appearance(
        fixture_id=int(r["fixture_id"]), player=int(r["provider_player_id"]), side=str(r["team_side"]), kickoff_at=r["kickoff_at"],
        started=None if started is None else bool(started), minutes=None if minutes is None else int(minutes), sheet=bool(r["sheet"]),
        rating=r["rating"], cs_id=int(r["cs_id"]), row=r, named=bool(r["named"]), figures={f: None if r[f] is None else int(r[f]) for f in FIGURES})


def summed(found: Sequence[Appearance], figures: Mapping[str, int | None] | None = None, silent: Iterable[datetime] = ()) -> Sum:
    """Of one man, at least one. A figure is summed over the matches that record it, or is the one of ``figures``; None when none does. The
    rating is the mean of the rated ones. ``silent``: when the matches were that do not tell who played, nor name him. Pure."""
    rated = [a.rating for a in found if a.rating is not None]
    told = [a.minutes for a in found if a.minutes is not None]
    first, last = min(a.kickoff_at for a in found), max(a.kickoff_at for a in found)
    if figures is None:
        figures = {f: sum(v for v in values if v is not None) if any(v is not None for v in values) else None
                   for f in FIGURES for values in ([a.figures[f] for a in found],)}
    return Sum(apps=len(found), starts=sum(a.started is True for a in found), minutes=sum(told) if told else None,
               rating=sum(rated) / len(rated) if rated else None, figures=figures, last_played=last,
               unknown=sum(first < at < last for at in silent))


def of_club(conn: Conn, sides: Mapping[int, str]) -> Club:
    """What every man of a club adds up to over some of its matches (``sides``: match -> the club's side): the figures are the count of all of
    them, as in the competition's list of scorers."""
    if not sides:
        return Club()
    ids = sorted(sides)
    asked = {"ids": ids, "sides": [sides[i] for i in ids]}
    lines: dict[int, list[Mapping[str, Any]]] = defaultdict(list)
    for r in fetch_all(conn, SIDES_SQL, asked):
        lines[int(r["fixture_id"])].append(r)
    matches = {int(r["fixture_id"]): r for r in fetch_all(conn, MATCHES_SQL, asked) if r["finished"] or int(r["fixture_id"]) in lines}
    if not matches:
        return Club()
    told = sources(conn, matches)
    season = sl.joined(conn, count_side(matches.values(), told), sorted(matches), min(r["kickoff_at"] for r in matches.values()))
    season.carded = sum(any(e.event_type == "Card" for e in told.events.get(i, ())) for i in matches)  # of either side: whether they are written
    given = frozenset(f for f in FIGURES if season.given(KIND[f]))
    detailed = sum(any(r["detail"] for r in his) for his in lines.values())
    measured = frozenset(FIGURES) if detailed >= KNOWN_SHARE * len(matches) else given
    numbers = {i: frozenset(t.ids) for t in season.players.values() if len(t.ids) > 1 for i in t.ids}

    men: dict[frozenset[int], dict[int, Appearance]] = defaultdict(dict)
    for fid, match in matches.items():
        read = [] if any(r["sheet"] for r in lines[fid]) else told.read(match)
        present = {i for r in lines[fid] for i in numbers.get(int(r["provider_player_id"]), {int(r["provider_player_id"])})}
        named: list[Mapping[str, Any]] = [
            {**dict.fromkeys((*FIGURES, "started", "minutes", "rating")), "provider_player_id": i, "sheet": False, "named": True, "detail": False}
            for i, side in named_men(read).items() if side == match["team_side"] and i not in present]
        for line in (*lines[fid], *named):
            man = numbers.get(int(line["provider_player_id"]), frozenset({int(line["provider_player_id"])}))
            a = _appearance({**line, **match}, man, read)
            if a is not None and fid not in men[man]:
                men[man][fid] = a

    silent = {fid: r["kickoff_at"] for fid, r in matches.items() if not lines[fid]}
    sums: dict[int, Sum] = {}
    for man, his in men.items():
        if his:
            count = of_man(season, man)
            s = summed(list(his.values()), {f: count[f] or (0 if f in measured else None) for f in FIGURES},
                       [at for fid, at in silent.items() if fid not in his])
            sums.update(dict.fromkeys(man, s))
    return Club(
        played=len(matches), known=len(matches) - len(silent), newest=max(r["kickoff_at"] for r in matches.values()), men=sums, numbers=numbers,
        first=frozenset(i for i in sums if i not in numbers) | frozenset(t.key for t in season.players.values() if isinstance(t.key, int) and t.key in sums),
        named={i: {fid: a.side for fid, a in his.items() if a.named} for man, his in men.items() if any(a.named for a in his.values()) for i in man},
        given=given)


def kept_club(conn: Conn, key: tuple[object, ...], sides: Mapping[int, str]) -> Club:
    """``of_club``, once for every page that says it, while they are the same matches."""
    return kept("club", key, frozenset(sides), lambda club: lifetime(club.newest), lambda: of_club(conn, sides))


def club_season(conn: Conn, team_id: int, cs_id: int) -> Club:
    """A team's finished matches of a competition season: for its men's pages and its matches'."""
    return kept_club(conn, (team_id, cs_id), {int(r["id"]): str(r["side"]) for r in fetch_all(conn, SEASON_SQL, {"team": team_id, "cs": cs_id})})


# ── a man ───────────────────────────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class Man:
    """A man's appearances, the latest first, and his latest seasons, each with one team."""

    found: Sequence[Appearance] = ()
    seasons: Mapping[tuple[int, int], Sum] = field(default_factory=dict)
    """By competition season and team: of the ones since ``RECENT``."""

    def season(self, a: Appearance) -> Sum | None:
        return self.seasons.get((a.cs_id, int(a.row["team_id"])))

    def whole(self, a: Appearance) -> bool:
        """The matches of the season of this one tell whether he played them, but for a few: its order and its means say something."""
        s = self.season(a)
        return s is None or s.apps >= KNOWN_SHARE * (s.apps + s.unknown)

    def latest(self) -> list[Appearance]:
        """His matches as his last ones: where most do not tell who played, without the ones known only because he scored."""
        return [a for a in self.found if not a.named or self.whole(a)]


def of_player(conn: Conn, provider_id: int, now: datetime) -> Man:
    """His appearances and what his latest seasons add up to, each match with what it tells (``RECENT``)."""
    since = now - RECENT
    asked: dict[str, Any] = {"numbers": [provider_id], "man": provider_id, "named": [], "named_sides": [], "now": now, "since": since}
    rows = {int(r["fixture_id"]): r for r in fetch_all(conn, PLAYER_SQL, asked)}
    teams = sorted({int(r["team_id"]) for r in rows.values() if r["kickoff_at"] >= since})
    clubs: dict[tuple[int, int], Club] = {}
    for c in fetch_all(conn, CLUBS_SQL, {"number": provider_id, "teams": teams, "since": since, "now": now}):
        club = club_season(conn, int(c["team_id"]), int(c["cs_id"]))
        if provider_id in club.men:
            clubs[(int(c["cs_id"]), int(c["team_id"]))] = club
    numbers = frozenset({provider_id}).union(*(club.numbers.get(provider_id, ()) for club in clubs.values()))
    named = {fid: side for club in clubs.values() for fid, side in club.named.get(provider_id, {}).items() if fid not in rows}
    if len(numbers) > 1 or named:
        asked |= {"numbers": sorted(numbers - {provider_id}), "named": list(named), "named_sides": list(named.values())}
        for r in sorted(fetch_all(conn, PLAYER_SQL, asked), key=lambda r: (not r["sheet"], r["named"])):
            if int(r["fixture_id"]) not in rows or (r["sheet"] and not rows[int(r["fixture_id"])]["sheet"]):
                rows[int(r["fixture_id"])] = r
    told = sources(conn, {fid for fid, r in rows.items() if not r["sheet"] or r["kickoff_at"] >= since})
    found = []
    for r in sorted(rows.values(), key=lambda r: (r["kickoff_at"], r["fixture_id"]), reverse=True):
        a = _appearance(r, numbers, [] if r["sheet"] else told.read(r))
        if a is not None:
            his = clubs.get((a.cs_id, int(r["team_id"])))
            found.append(_told(a, told, his.given if his else (), numbers) if not a.sheet or a.kickoff_at >= since else a)
    return Man(found, {key: club.men[provider_id] for key, club in clubs.items()})
