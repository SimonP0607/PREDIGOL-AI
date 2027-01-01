"""«Cómo termina la temporada» (IA-696; the owner's yes of 31-dic-2026 to UX's lámina, protocol ``SA-IA696-TEMPORADA``): of each club of a
table, in how many of a hundred seasons played out from here it ends in each zone of the regulation and in each place, between which points, and
the same if it wins, draws or loses its next match.

WHERE IT COMES FROM. The scenarios engine plays the matches left with the strengths of each club and what is not known of them
(``fbi.competitions.season_strengths``) and ranks every final table with the regulation's own criteria; this module keeps, of those seasons, what a
page shows. One row per reading (``intel.season_outlooks``, migration 0221, append-only): the newest is the one of now, and the newest of each day
makes the line of the season. ``rebuilt`` says a row of a past day was worked out later, with the results of that day and nothing after.

WHAT HAS NO ROW. Only what was examined is told: a table of eight clubs or more in which each plays ten matches or more from zero. A group that
starts with points of the phase before, a table whose calendar is not whole, one that is an average, a league without its regulation: no figure,
and the reason (``without``). Where the title is decided in a phase that is not on the calendar yet the table says what it decides - who goes on
to that phase - and nothing of the title.

A SHARE IS NOT A PROOF. ``decided`` says what is settled whatever happens (``in``, ``out``); a share of 1 or 0 without it means that it happened in
every season or in none, and is told as «more than 99» or «fewer than 1».

``record()`` is the examination: in finished seasons the calculation had not seen, how many of the clubs it gave between 50 and 60 of a hundred
made it, band by band.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping, Sequence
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

from fbi.competitions import scenarios as sc
from fbi.competitions import season_strengths as ss
from fbi.competitions.rules import Zone

VERSION: Final = "season-outlook-v1"
TABLE: Final = "intel.season_outlooks"
RECORD_FILE: Final = Path(__file__).resolve().parents[3] / "config" / "competitions" / "season_outlook_record.json"

SMALLEST: Final = 8
FEWEST: Final = 10
"""The smallest table examined, and the fewest matches per club."""
INTERVAL: Final = (0.1, 0.5, 0.9)
"""The points it ends with eight of every ten times, and the middle one."""
ENOUGH: Final = 100
"""Seasons with a given result of its next match; with fewer, that result says nothing (it is one that almost never happens)."""

RESULTS: Final = ("win", "draw", "loss")
BOGOTA: Final = ZoneInfo("America/Bogota")
Why = Literal["sin_medir", "calendario_incompleto", "sin_historia", "terminada"]


def why_not(spec: sc.TableSpec, sim: sc.Simulation) -> Why | None:
    """Why a table has no row; None when it has one. A regulation that does not say how many matches a club plays leaves the calendar as it is
    listed: here it has to be whole - the ones its rounds give, or the same for everybody."""
    if sim.status == "sin_partidos":
        return "terminada"
    if spec.size < SMALLEST or spec.carried or spec.halved is not None or spec.kind != "phase":
        return "sin_medir"
    if sim.status == "calendario_incompleto":
        return "calendario_incompleto"
    if sim.status != "ok":
        return "sin_historia"
    listed = {sum(1 for f in spec.fixtures if t in (f.home, f.away)) for t in spec.members}
    each = spec.matches_per_team or (spec.legs * (spec.size - 1) if spec.legs else max(listed))
    if spec.matches_per_team is None and listed != {each}:
        return "calendario_incompleto"
    return "sin_medir" if each < FEWEST else None


def of_a_tie(zone: Zone) -> bool:
    """Whether a line of a regulation is not about places: a match between two clubs level on points (Italy's for the title and for staying up).
    To finish in one of those places is not to play it."""
    return zone.kind == "title_playoff" or (zone.kind == "relegation_playoff" and zone.conditional and zone.target is None)


def _zones(places: NDArray[np.int64], lines: Sequence[tuple[int, int]]) -> list[float]:
    return [round(float(np.mean((places >= first) & (places <= last))), 4) for first, last in lines]


def _decided(read: sc.TableRead, team: int, first: int, last: int) -> Literal["in", "out"] | None:
    above, within = read.proved(team, first - 1), read.proved(team, last)
    if within == "conseguido" and above == "descartado":
        return "in"
    return "out" if within == "descartado" or above == "conseguido" else None


def of_table(read: sc.TableRead, kickoffs: Mapping[int, datetime]) -> dict[str, Any]:
    """What a page shows of a table that has a row."""
    spec, sim = read.spec, read.sim
    zones = [(z, pos.start, pos.stop - 1) for z in spec.zones if not of_a_tie(z) and (pos := z.positions(spec.size))]
    lines = [(first, last) for _, first, last in zones]
    left = sorted((f for f in spec.fixtures if not f.played), key=lambda f: (kickoffs[f.id], f.id))
    board = read.boards[0]
    teams: list[dict[str, Any]] = []
    for t in sorted(spec.members, key=lambda x: (read.places.get(x, spec.size), x)):
        places, points = sim.positions[t], sim.points[t]
        low, mid, high = (int(x) for x in np.quantile(points, INTERVAL, method="nearest"))
        row: dict[str, Any] = {
            "team": t, "place": read.places.get(t), "points": board.points[t], "played": read.played.get(t, 0), "left": board.left(t),
            "zones": _zones(places, lines), "decided": [_decided(read, t, first, last) for first, last in lines],
            "places": [round(float(np.mean(places == k)), 4) for k in range(1, spec.size + 1)],
            "ends_with": {"low": low, "mid": mid, "high": high}, "next": None}
        nearest = next((f for f in left if t in (f.home, f.away)), None)
        if nearest is not None:
            home, result = nearest.home == t, sim.outcomes[nearest.id]
            seasons = {"win": result == (0 if home else 2), "draw": result == 1, "loss": result == (2 if home else 0)}
            row["next"] = {"fixture": nearest.id, "home": home,
                           **{k: _zones(places[m], lines) if int(m.sum()) >= ENOUGH else None for k, m in seasons.items()}}
        teams.append(row)
    return {"key": spec.key, "name": spec.name, "group": spec.group, "size": spec.size, "matches_per_team": spec.matches_per_team,
            "played": sum(1 for f in spec.fixtures if f.played), "left": len(sim.outcomes),
            "zones": [{"kind": z.kind, "target": z.target, "first": first, "last": last, "conditional": z.conditional} for z, first, last in zones],
            "teams": teams}


def content_of(reads: Sequence[sc.TableRead], skipped: Sequence[Mapping[str, Any]], kickoffs: Mapping[int, datetime]) -> dict[str, Any]:
    """A season: its tables with a row, and the ones without it with the reason."""
    told = [(r, why_not(r.spec, r.sim)) for r in reads]
    return {"tables": [of_table(r, kickoffs) for r, why in told if why is None],
            "without": [{"key": r.spec.key, "name": r.spec.name, "group": r.spec.group, "reason": why} for r, why in told if why is not None]
            + [{"key": s["key"], "name": s["name"], "group": None, "reason": "sin_medir"} for s in skipped]}


# ── what is kept ──────────────────────────────────────────────────────────────────

INSERT_SQL: Final = f"""
INSERT INTO {TABLE} (competition_season_id, league_id, season, as_of, rebuilt, version, model, sims, input_hash, content, code_version)
VALUES (%(cs)s, %(league)s, %(season)s, %(at)s, %(rebuilt)s, %(version)s, %(model)s, %(sims)s, %(hash)s, %(content)s, %(code)s)
RETURNING id
"""
NEWEST_SQL: Final = f"""
SELECT id, competition_season_id, league_id, season, as_of, made_at, rebuilt, version, model, sims, content FROM {TABLE}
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


def newest(conn: psycopg.Connection[Any], competition_season_id: int) -> dict[str, Any] | None:
    """How a season ends as of now: the newest row, with the moment it was known at (``as_of``). None without one."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(NEWEST_SQL, {"cs": competition_season_id})
        return cur.fetchone()


def line(conn: psycopg.Connection[Any], competition_season_id: int) -> list[dict[str, Any]]:
    """The season day by day, the oldest first: the last thing known on each day (Bogotá) on which something changed."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(LINE_SQL, {"cs": competition_season_id})
        return cur.fetchall()


@lru_cache(maxsize=1)
def record() -> dict[str, Any]:
    """The examination: what it said and what happened, band by band, in finished seasons it had not seen."""
    return dict(json.loads(RECORD_FILE.read_text(encoding="utf-8")))
