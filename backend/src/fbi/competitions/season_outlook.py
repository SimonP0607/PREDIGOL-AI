"""«Cómo termina la temporada» (IA-696 and IA-699; the owner's yes of 31-dic-2026 to UX's lámina, protocols ``SA-IA696-TEMPORADA`` and ``SA-IA699-FINALES``):
of each club of a table, in how many of a hundred seasons played out from here it ends champion, in each zone of the regulation and in each place, between
which points, and the same if it wins, draws or loses its next match.

WHERE IT COMES FROM. The scenarios engine plays the matches left with the strengths of each club and what is not known of them
(``fbi.competitions.season_strengths``) and ranks every final table with the regulation's own criteria; what comes after the table - the groups of a
league that splits, the knock-outs that decide the title or the last promotion - is played on from each of those tables (``after_the_table``,
``season_finals``); and this module keeps, of those seasons, what a page shows. One row per reading (``intel.season_outlooks``, migration 0221,
append-only): the newest is the one of now, and the newest of each day makes the line of the season. ``rebuilt`` says a row of a past day was worked out
later, with the results of that day and nothing after.

ONE TABLE, ALL SEASON LONG. A league that splits is one table here, with the key of its first phase: while that is played, its clubs' places at the end
are the ones of the groups each simulated table makes; once it has split, the ones of the groups there are. Each line says what decides it (``by``): the
place in the ``table``, the place at the end after the ``split``, or the ``knockout`` phase. A table that is over stays, with what it decided.

WHAT HAS NO ROW. Only what was examined is told: a table of eight clubs or more in which each plays ten matches or more from zero, and what follows it.
A table whose calendar is not whole, one that is an average or adds two tournaments up, a league without its regulation: no figure, and the reason
(``without``). Once the knock-outs have begun nothing more is said of who wins them: it was examined and did not pass (IA-700: with the first match
played, a tie ends level on aggregate more often than two ordinary matches would).

A SHARE IS NOT A PROOF. ``decided`` says what is settled whatever happens (``in``, ``out``); a share of 1 or 0 without it means that it happened in
every season or in none, and is told as «more than 99» or «fewer than 1».

``record()`` is the examination: in finished seasons the calculation had not seen, how many of the clubs it gave between 50 and 60 of a hundred
made it, band by band.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, time, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any, Final, Literal
from zoneinfo import ZoneInfo

import numpy as np
import psycopg
from numpy.typing import NDArray
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from fbi.competitions import after_the_table as at
from fbi.competitions import line_words
from fbi.competitions import scenarios as sc
from fbi.competitions import season_finals as sf
from fbi.competitions import season_strengths as ss

VERSION: Final = "season-outlook-v1"
TABLE: Final = "intel.season_outlooks"
CONFIG: Final = Path(__file__).resolve().parents[3] / "config" / "competitions"

SMALLEST: Final = 8
FEWEST: Final = 10
"""The smallest table examined, and the fewest matches per club."""
INTERVAL: Final = (0.1, 0.5, 0.9)
"""The points it ends with eight of every ten times, and the middle one."""
ENOUGH: Final = 100
"""Seasons with a given result of its next match; with fewer, that result says nothing (it is one that almost never happens)."""
OVER: Final = 1000
"""The seasons a table that is over is written as: the same place in all, but for a tie that no criterion broke."""

RESULTS: Final = ("win", "draw", "loss")
BOGOTA: Final = ZoneInfo("America/Bogota")
Why = Literal["sin_medir", "calendario_incompleto", "sin_historia"]
By = Literal["table", "split", "knockout"]
Decided = Literal["in", "out"] | None


@dataclass(frozen=True, slots=True)
class Beyond:
    """What the tables of a season do not say of how it ends: what follows each (``after_the_table``), by phase; the seasons its matches are played in; the
    phases that have begun; and the clubs that cannot go up (second teams)."""

    after: Mapping[str, at.After] = field(default_factory=dict)
    seasons: ss.Seasons | None = None
    begun: frozenset[str] = frozenset()
    barred: frozenset[int] = frozenset()


NOTHING: Final = Beyond()


@dataclass(frozen=True, slots=True)
class Line:
    """A line of a table: what is at stake in it and, of each club, whether it ends there in each season (a row per club)."""

    kind: str
    target: str | None
    first: int | None
    last: int | None
    conditional: bool
    by: By
    hit: NDArray[np.bool_] | None
    """None: nothing is said of it but what is decided."""
    decided: Callable[[int], Decided]

    def as_json(self) -> dict[str, Any]:
        return {"kind": self.kind, "target": self.target, "first": self.first, "last": self.last, "conditional": self.conditional, "by": self.by}


def why_not(read: sc.TableRead) -> Why | None:
    """Why a table has no row; None when it has one. A regulation that does not say how many matches a club plays leaves the calendar as it is
    listed: here it has to be whole - the ones its rounds give, or the same for everybody."""
    spec, status = read.spec, read.sim.status
    if spec.size < SMALLEST or spec.carried or spec.halved is not None or spec.kind != "phase":
        return "sin_medir"
    if status == "calendario_incompleto":
        return "calendario_incompleto"
    if status != "ok" and not read.over:
        return "sin_historia"
    listed = {sum(1 for f in spec.fixtures if t in (f.home, f.away)) for t in spec.members}
    each = spec.matches_per_team or (spec.legs * (spec.size - 1) if spec.legs else max(listed))
    if spec.matches_per_team is None and listed != {each}:
        return "calendario_incompleto"
    return "sin_medir" if each < FEWEST else None


# ── the end of each season ────────────────────────────────────────────────────────


def _at_its_end(read: sc.TableRead, sims: int) -> sf.Table:
    """A table at its end in each season played out; when it is over, the one there is - with a tie that no criterion broke drawn in each."""
    clubs, sim = read.spec.members, read.sim
    if sim.status == "ok":
        place, points, difference, scored = (np.stack([of[t] for t in clubs]) for of in (sim.positions, sim.points, sim.difference, sim.scored))
        return sf.Table(clubs, place, points, difference, scored)
    goals = np.zeros((len(clubs), 2), dtype=np.int64)
    row = {t: i for i, t in enumerate(clubs)}
    for f in read.spec.fixtures:
        for t, mine, theirs in ((f.home, f.home_goals or 0, f.away_goals or 0), (f.away, f.away_goals or 0, f.home_goals or 0)):
            if t in row:
                goals[row[t]] += (mine - theirs, mine)
    place = np.repeat(np.array([[read.places[t]] for t in clubs], dtype=np.int64), sims, axis=1)
    spans = read.final or {}
    rng = np.random.default_rng(len(clubs))
    for span in sorted({s for s in spans.values() if s[0] < s[1]}):
        level = [row[t] for t in clubs if spans[t] == span]
        place[level] = span[0] + np.argsort(rng.random((len(level), sims)), axis=0)
    points = np.array([[read.boards[0].points[t]] for t in clubs], dtype=np.int64)
    return sf.Table(clubs, place, *(np.repeat(x, sims, axis=1) for x in (points, goals[:, :1], goals[:, 1:])))


@dataclass(frozen=True, slots=True)
class _End:
    """How a season ends: the table at its end, the places and points after the groups of a league that splits (None for a club whose group cannot be
    told), and the group each club is in once it has split."""

    table: sf.Table
    last: sf.Table
    told: NDArray[np.bool_]
    into: Mapping[int, tuple[sf.Group, sc.TableRead]]


def _its_groups(table: sf.Table, a: at.After, groups: Sequence[sc.TableRead]) -> dict[sf.Group, sc.TableRead]:
    """The table of each group of a league whose first phase is over, where there is one that can be played out."""
    place = dict(zip(table.clubs, table.place[:, 0].tolist(), strict=True))
    out: dict[sf.Group, sc.TableRead] = {}
    for group in a.groups:
        for g in groups:
            middle = float(np.median([place[t] for t in g.spec.members if t in place] or [0]))
            if g.spec.size == group.size and group.first <= middle <= group.last and (g.sim.status == "ok" or g.over):
                out.setdefault(group, g)
    return out


def _end(read: sc.TableRead, a: at.After | None, groups: Sequence[sc.TableRead], beyond: Beyond, *, first_week: int, sims: int) -> _End:
    table, playing = _at_its_end(read, sims), not read.over
    every, none = np.ones(len(table.clubs), dtype=np.bool_), np.zeros(len(table.clubs), dtype=np.bool_)
    if a is None or not a.groups:
        return _End(table, table, every, {})
    found = {} if playing else _its_groups(table, a, groups)
    if len(found) < len(a.groups) and (playing or not set(a.group_phases) & beyond.begun):  # its groups are still the ones of the table
        if beyond.seasons is None:
            return _End(table, table, none, {})
        return _End(table, sf.play_split(table, a.groups, beyond.seasons, first_week=first_week), every, {})
    place, points = table.place.copy(), table.points.copy()
    told, into = every.copy(), dict[int, tuple[sf.Group, sc.TableRead]]()
    for group in a.groups:
        if group not in found:
            told[(table.place[:, 0] >= group.first) & (table.place[:, 0] <= group.last)] = False
            continue
        own = _at_its_end(found[group], sims)
        for i, t in enumerate(own.clubs):
            row = table.clubs.index(t)
            place[row], points[row], told[row] = group.first - 1 + own.place[i], own.points[i], True
            into[t] = (group, found[group])
    return _End(table, sf.Table(table.clubs, place, points, table.difference, table.scored), told, into)


# ── what is settled whatever happens ──────────────────────────────────────────────


def _in_the_table(read: sc.TableRead, first: int, last: int, *, barred: frozenset[int] = frozenset()) -> Callable[[int], Decided]:
    """To end in the places ``first`` to ``last`` of a table, by what is proved of it. ``barred``: the clubs whose place is the next one's; nobody can
    tell yet how many of them end above, so it is proved with any number of them."""
    others = len(barred)

    def of(team: int) -> Decided:
        if team in barred:
            return "out"
        if read.proved(team, last + others) == "descartado" or (first > 1 and read.proved(team, first - 1) == "conseguido"):
            return "out"
        if read.proved(team, last) == "conseguido" and (first == 1 or read.proved(team, first - 1 + others) == "descartado"):
            return "in"
        return None

    return of


def _after_the_groups(read: sc.TableRead, a: at.After, into: Mapping[int, tuple[sf.Group, sc.TableRead]], first: int, last: int) -> Callable[[int], Decided]:
    """To end the season in these places, in a league that splits: a club of a group ends in the places of the group."""
    alone = [(p, p) for p in range(1, read.spec.size + 1) if not any(g.first <= p <= g.last for g in a.groups)]
    blocks = sorted([*((g.first, g.last) for g in a.groups), *alone])

    def of(team: int) -> Decided:
        if team in into:
            group, mine = into[team]
            low, high = max(first, group.first), min(last, group.last)
            return "out" if low > high else _in_the_table(mine, low - group.first + 1, high - group.first + 1)(team)
        open_to = [(f, t) for f, t in blocks if _in_the_table(read, f, t)(team) != "out"]
        if all(t < first or f > last for f, t in open_to):
            return "out"
        return "in" if all(first <= f and t <= last for f, t in open_to) else None

    return of


def _in_the_knock_outs(read: sc.TableRead, a: at.After, barred: frozenset[int]) -> Callable[[int], Decided]:
    """To win the title, or to go up: out is who cannot even play them, and in, who goes up straight from the table."""

    def of(team: int) -> Decided:
        if team in barred or read.proved(team, a.enter.stop - 1 + len(barred)) == "descartado":
            return "out"
        return "in" if a.decides == "promotion" and read.proved(team, a.enter.start - 1) == "conseguido" else None

    return of


# ── what a page shows ─────────────────────────────────────────────────────────────


def _lines(read: sc.TableRead, a: at.After | None, end: _End, beyond: Beyond, *, first_week: int) -> list[Line]:
    """The lines of a table, as its regulation gives them, and after them the ones of what follows it."""
    spec, out = read.spec, list[Line]()
    second = beyond.barred & set(spec.members)
    goes_up = any(z.kind == "promotion" for z in spec.zones)
    allowed = sf.without(end.table, second)
    for z in spec.zones:
        pos = z.positions(spec.size)
        if at.of_a_tie(z) or not pos:
            continue
        if a is not None and a.decides == "promotion" and z.kind == "promotion" and z.conditional and pos.start in a.enter:
            continue  # the third of the Serie B that goes up without playing the play-off: it is in the line of the play-off
        up = z.kind == "promotion" or (z.kind == "playoff_place" and goes_up)
        place, first, last = (allowed if up else end.table).place, pos.start, pos.stop - 1
        out.append(Line(z.kind, z.target, first, last, z.conditional, "table", (place >= first) & (place <= last),
                        _in_the_table(read, first, last, barred=second if up else frozenset())))
    if a is None:
        return out
    if a.rounds:
        begun, up = set(a.knockout_phases) & beyond.begun, a.decides == "promotion"
        won = None if begun or beyond.seasons is None else at.winner(a, end.table, beyond.seasons, first_week=first_week, barred=second)
        out.append(Line("promotion" if up else "champion", a.target if up else None, None, None, False, "knockout", won,
                        _in_the_knock_outs(read, a, second if up else frozenset())))
    for p in a.places:
        out.append(Line(p.kind, p.target, p.first, p.last, p.conditional, "split", (end.last.place >= p.first) & (end.last.place <= p.last),
                        _after_the_groups(read, a, end.into, p.first, p.last)))
    return out


def of_table(read: sc.TableRead, kickoffs: Mapping[int, datetime], beyond: Beyond = NOTHING, groups: Sequence[sc.TableRead] = ()) -> dict[str, Any]:
    """What a page shows of a table that has a row. ``groups``: the tables of the groups it split into, once they are being played."""
    spec = read.spec
    a = beyond.after.get(spec.phases[-1]) if spec.group is None and spec.phases else None
    sims = read.sim.sims or next((g.sim.sims for g in groups if g.sim.sims), OVER if beyond.seasons is None else beyond.seasons.sims)
    last_day = max((kickoffs[i] for i in read.sim.outcomes if i in kickoffs), default=None)
    first_week = 1 + (0 if last_day is None or beyond.seasons is None else beyond.seasons.weeks_to(last_day))
    end = _end(read, a, groups, beyond, first_week=first_week, sims=sims)
    lines, clubs = _lines(read, a, end, beyond, first_week=first_week), end.table.clubs

    def shares(club: int, decided: Sequence[Decided], seasons: NDArray[np.bool_] | None = None) -> list[float | None]:
        out: list[float | None] = []
        for x, settled in zip(lines, decided, strict=True):
            if x.hit is None or (x.by == "split" and not end.told[club]):
                out.append(None if settled is None else float(settled == "in"))
            else:
                out.append(round(float(np.mean(x.hit[club] if seasons is None else x.hit[club][seasons])), 4))
        return out

    teams: list[dict[str, Any]] = []
    for i, t in enumerate(clubs):
        group, now = end.into.get(t, (None, read))
        place = now.places.get(t) if now.played else None  # before the first match nobody has a place
        decided = [x.decided(t) for x in lines]
        low, mid, high = (int(x) for x in np.quantile(end.last.points[i], INTERVAL, method="nearest"))
        row: dict[str, Any] = {
            "team": t, "place": place if place is None or group is None else group.first - 1 + place, "points": now.boards[0].points[t], "played": now.played.get(t, 0),
            "left": now.boards[0].left(t), "zones": shares(i, decided), "decided": decided, "places": None, "ends_with": None, "next": None,
            "second_team": t in beyond.barred}
        if end.told[i]:
            row["places"] = [round(float(np.mean(end.last.place[i] == k)), 4) for k in range(1, spec.size + 1)]
            row["ends_with"] = {"low": low, "mid": mid, "high": high}
        nearest = min((f for f in now.spec.fixtures if not f.played and t in (f.home, f.away)), key=lambda f: (kickoffs[f.id], f.id), default=None)
        if nearest is not None and nearest.id in now.sim.outcomes:
            home, result = nearest.home == t, now.sim.outcomes[nearest.id]
            which = {"win": result == (0 if home else 2), "draw": result == 1, "loss": result == (2 if home else 0)}
            row["next"] = {"fixture": nearest.id, "home": home, **{k: shares(i, decided, m) if int(m.sum()) >= ENOUGH else None for k, m in which.items()}}
        teams.append(row)
    middle = dict(zip(clubs, np.mean(end.last.place, axis=1).tolist(), strict=True))
    teams.sort(key=lambda r: (r["place"] or 0, middle[r["team"]], r["team"]))
    counted = [read] if not end.into else [*{g.spec.key: g for _, g in end.into.values()}.values()]
    matches = {f.id: f.played for r in counted for f in r.spec.fixtures}
    return {"key": spec.key, "name": spec.name, "group": spec.group, "size": spec.size, "matches_per_team": spec.matches_per_team, "has_split": bool(end.into),
            "played": sum(matches.values()), "left": sum(len(r.sim.outcomes) for r in counted), "zones": [x.as_json() for x in lines], "teams": teams}


def _of_a_split(spec: sc.TableSpec, after: Mapping[str, at.After]) -> str | None:
    """The first phase of the league whose split makes this table - of one of its groups, or of all of them together -; None for any other."""
    before = (*spec.before_phases, *spec.phases[:-1])
    return next((ref for ref in before if ref in after and after[ref].groups), None)


def content_of(reads: Sequence[sc.TableRead], skipped: Sequence[Mapping[str, Any]], kickoffs: Mapping[int, datetime], beyond: Beyond = NOTHING) -> dict[str, Any]:
    """A season: its tables with a row, and the ones without it with the reason."""
    groups: dict[str, list[sc.TableRead]] = {}
    own: list[sc.TableRead] = []
    for r in reads:
        first = _of_a_split(r.spec, beyond.after)
        if first is None:
            own.append(r)
        elif r.spec.group is not None or r.spec.kind == "phase":
            groups.setdefault(first, []).append(r)
    told = [(r, why_not(r)) for r in own]
    return {"tables": [of_table(r, kickoffs, beyond, groups.get(r.spec.phases[-1] if r.spec.phases else "", ())) for r, why in told if why is None],
            "without": [{"key": r.spec.key, "name": r.spec.name, "group": r.spec.group, "reason": why} for r, why in told if why is not None]
            + [{"key": s["key"], "name": s["name"], "group": None, "reason": "sin_medir"} for s in skipped]}


# ── what is kept ──────────────────────────────────────────────────────────────────

INSERT_SQL: Final = f"""
INSERT INTO {TABLE} (competition_season_id, league_id, season, as_of, rebuilt, version, model, sims, input_hash, content, code_version)
VALUES (%(cs)s, %(league)s, %(season)s, %(at)s, %(rebuilt)s, %(version)s, %(model)s, %(sims)s, %(hash)s, %(content)s, %(code)s)
RETURNING id
"""
NEWEST_SQL: Final = f"""
SELECT id, competition_season_id, league_id, season, as_of, made_at, rebuilt, version, model, sims, input_hash, content FROM {TABLE}
 WHERE competition_season_id = %(cs)s ORDER BY as_of DESC, id DESC LIMIT 1
"""
LINE_SQL: Final = f"""
SELECT DISTINCT ON ((as_of AT TIME ZONE 'America/Bogota')::date) (as_of AT TIME ZONE 'America/Bogota')::date AS day, as_of, rebuilt, version, content
  FROM {TABLE} WHERE competition_season_id = %(cs)s ORDER BY (as_of AT TIME ZONE 'America/Bogota')::date, as_of DESC, id DESC
"""


def write(conn: psycopg.Connection[Any], *, competition_season_id: int, league_id: int, season: int, at: datetime, sims: int, input_hash: str,
          content: Mapping[str, Any], rebuilt: bool = False, code_version: str | None = None) -> int | None:
    """One row, when some table of the season has figures. The caller commits."""
    if not content["tables"]:
        return None
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(INSERT_SQL, {"cs": competition_season_id, "league": league_id, "season": season, "at": at, "rebuilt": rebuilt,
                                 "version": VERSION, "model": ss.VERSION, "sims": sims, "hash": input_hash, "content": Jsonb(content),
                                 "code": code_version})
        row = cur.fetchone()
    return None if row is None else int(row["id"])


def moments(kickoffs: Iterable[datetime], *, until: datetime) -> list[datetime]:
    """The moments a season gone by is worked out at: the eve of its first match and, after that, the end of each run of days with matches (a
    weekend, a midweek) - once a week at most when there is football every day. Pure."""
    days = sorted({k.astimezone(BOGOTA).date() for k in kickoffs if k < until})
    if not days:
        return []
    ends = [days[0] - timedelta(days=1)]
    for day, after in zip(days, [*days[1:], None], strict=True):
        if after is None or after - day > timedelta(days=1) or day - ends[-1] >= timedelta(days=7):
            ends.append(day)
    at = [datetime.combine(d, time(23, 59, 59), tzinfo=BOGOTA).astimezone(UTC) for d in ends]
    return [m for m in at if m < until]


def named(content: Mapping[str, Any]) -> dict[str, Any]:
    """What a row holds with the name of each line for a reader (``label``, Spanish and English; ``line_words``): put on when it is read, so that a better
    name reaches the rows already written. None: nobody has named it, and it is not shown."""
    tables = []
    for t in content["tables"]:
        names = line_words.names([(z["kind"], z["target"], z["by"]) for z in t["zones"]])
        tables.append({**t, "zones": [{**z, "label": None if n is None else {"es": n[0], "en": n[1]}} for z, n in zip(t["zones"], names, strict=True)]})
    return {**content, "tables": tables}


def newest(conn: psycopg.Connection[Any], competition_season_id: int) -> dict[str, Any] | None:
    """How a season ends as of now: the newest row, with the moment it was known at (``as_of``). None without one."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(NEWEST_SQL, {"cs": competition_season_id})
        row = cur.fetchone()
    return None if row is None else {**row, "content": named(row["content"])}


def line(conn: psycopg.Connection[Any], competition_season_id: int) -> list[dict[str, Any]]:
    """The season day by day, the oldest first: the last thing known on each day (Bogotá) on which something changed."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(LINE_SQL, {"cs": competition_season_id})
        return [{**row, "content": named(row["content"])} for row in cur.fetchall()]


@lru_cache(maxsize=3)
def record(by: By = "table") -> dict[str, Any]:
    """The examination of what stands behind a line (``by``): what it said and what happened, band by band, in finished seasons it had not seen."""
    if by == "table":
        return dict(json.loads((CONFIG / "season_outlook_record.json").read_text(encoding="utf-8")))
    finals = json.loads((CONFIG / "season_finals_record.json").read_text(encoding="utf-8"))
    return {"protocol": finals["protocol"], "examined_on": finals["examined_on"], **finals[by]}
