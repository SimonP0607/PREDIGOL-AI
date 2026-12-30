"""What became of each reason of a pick once its match is over (IA-635; step 7 of the owner's seventh axis: «se guarda qué razón se cumplió, cuál no»).

Two questions are asked of every fact that spoke for a pick or against it:

    went   whether the match ended where the fact pointed: the side it favoured won, it was a draw, there were three goals or more, or fewer; and of the corners, the
           cards and the shots, whether there were more than the line of the competition, or who took more corners. None when nobody counted them.
    seen   whether the fact itself was seen in the match, when it is about something a match measures: the side that makes more chances made more, the two whose
           matches have goals had them, the player who was out did not play. None when the match does not say it - no statistics - or cannot: how a side arrived and
           what it played for are not things that happen in it.

The two can part, and that is the use of it: a side that made more chances and lost is one thing, and one that was not even better is another. One match proves
nothing about a reason. It is the raw material of the owner's eighth axis, where hundreds of them are read together, and it changes nothing here.

A row a reason, append-only, written once: six hours after the match began when its statistics are in, a day and a half after it when they never came.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from fbi.picks.ideas import catalogue as cat
from fbi.picks.ideas.catalogue import SIDES, Side, other

AFTER: Final = timedelta(hours=6)
WITHOUT_STATISTICS: Final = timedelta(hours=36)
"""How long the statistics of a match are waited for."""
WINDOW: Final = timedelta(days=5)


@dataclass(frozen=True, slots=True)
class Played:
    """What happened in the ninety minutes."""

    home: int
    away: int
    stats: Mapping[Side, Mapping[str, float]] = field(default_factory=dict)
    """Of each side: ``xg``, ``sot``, ``corners``, ``cards`` and ``shots``, the ones its statistics have."""
    on_the_pitch: frozenset[int] | None = None
    """Who had minutes, by provider id; None: nobody says."""
    started: frozenset[int] | None = None

    def goals(self, side: Side) -> int:
        return self.home if side == "home" else self.away

    def of(self, side: Side, what: str) -> float | None:
        return self.stats.get(side, {}).get(what)


def went(reason: Mapping[str, Any], m: Played, central: float | None = None) -> bool | None:
    """Whether the match ended where a fact pointed. ``central``: the line of the competition a count is set against."""
    axis, points = str(reason["axis"]), str(reason["points"])
    if axis == "corner_side":
        return _more(m, "home" if points == "home" else "away", "corners")[0]
    if axis in cat.COUNTS:
        total = _sum(m, axis)
        return None if total is None or central is None else (total > central) == (points == "more")
    return {"home": m.home > m.away, "away": m.away > m.home, "draw": m.home == m.away, "open": m.home + m.away > 2, "closed": m.home + m.away < 3}[points]


def _sum(m: Played, what: str) -> float | None:
    both = [m.of(s, what) for s in SIDES]
    return None if any(x is None for x in both) else round(sum(x or 0.0 for x in both), 2)


def _more(m: Played, side: Side, what: str) -> tuple[bool | None, dict[str, Any]]:
    mine, theirs = m.of(side, what), m.of(other(side), what)
    return (None, {}) if mine is None or theirs is None else (mine > theirs, {"own": mine, "rival": theirs})


def _total(m: Played, what: str, points: str, many: float, few: float) -> tuple[bool | None, dict[str, Any]]:
    total = _sum(m, what)
    return (None, {}) if total is None else (total >= many if points in ("open", "more") else total <= few, {"total": total})


def _standout(reason: Mapping[str, Any], m: Played) -> tuple[bool | None, dict[str, Any]]:
    """A side that stands alone at an end of its table in something it makes or allows: whether this match had as much of it, or as little."""
    metric, end, usual = str(reason["params"].get("metric")), str(reason["params"].get("end")), reason["params"].get("value")
    side: Side = reason["side"]
    whose = side if metric.endswith("_for") else other(side)
    found = float(m.goals(whose)) if metric.startswith("goals") else m.of(whose, "sot") if metric.startswith("sot") else m.of(side, metric)
    if found is None or not isinstance(usual, int | float):
        return None, {}
    return (found >= usual if end == "most" else found <= usual), {"found": found, "usual": usual}


def _out(reason: Mapping[str, Any], m: Played) -> tuple[bool | None, dict[str, Any]]:
    who = {int(x) for x in reason.get("who") or ()}
    had = m.started if reason["code"] == "not_starting" else m.on_the_pitch
    if not who or had is None:
        return None, {}
    played = sorted(who & had)
    return not played, {"played": played}


def seen(reason: Mapping[str, Any], m: Played) -> tuple[bool | None, dict[str, Any]]:
    """Whether a fact was seen in the match itself, and what was found of it; None when the match cannot say."""
    code, points = str(reason["code"]), str(reason["points"])
    total = m.home + m.away
    if code in ("chances_ahead", "shots_ahead"):
        return _more(m, reason["side"], "xg" if code == "chances_ahead" else "sot")
    if code == "chances_total":
        return _total(m, "xg", points, cat.CHANCES_MANY[0], cat.CHANCES_FEW[0])
    if code == "shots_total":
        return _total(m, "sot", points, cat.SHOTS_MANY[0], cat.SHOTS_FEW[0])
    if code in ("goals_seen", "met_goals"):
        return went(reason, m), {"goals": total}
    if code == "both_scored":
        both = m.home > 0 and m.away > 0
        return both == (points == "open"), {"goals": [m.home, m.away]}
    if code in ("stands_out", "count_stands_out"):
        return _standout(reason, m)
    if code in ("corners_ahead", "corners_ground"):
        return _more(m, reason["side"], "corners")
    if code in ("count_seen", "shots_volume", "referee"):
        what = {"shots_volume": "shots", "referee": "cards"}.get(code) or str(reason["params"]["count"])
        count, line = _sum(m, what), float(reason["params"]["line"])
        return (None, {}) if count is None else ((count > line) == (points == "more"), {"total": count})
    if code == "chances_volume":
        return _total(m, "xg", points, cat.COUNT_CHANCES_MANY[0], cat.COUNT_CHANCES_FEW[0])
    return _out(reason, m) if code in ("absent", "keeper_out", "scorer_out", "not_starting") else (None, {})


@dataclass(frozen=True, slots=True)
class Grade:
    speaks: str
    place: int
    code: str
    layer: str
    side: str | None
    points: str
    weight: int
    went: bool | None
    seen: bool | None
    found: Mapping[str, Any]


def grades(content: Mapping[str, Any], m: Played) -> list[Grade]:
    """Every reason a pick was given with, for it and against it, in the order it keeps them. What was told and not weighed (weight 0, IA-649) is no reason: it has none."""
    out, central = [], content["pick"].get("central")
    for speaks, key in (("for", "reasons"), ("against", "against")):
        for i, r in enumerate(content[key]):
            if not int(r["weight"]):
                continue
            was, found = seen(r, m)
            out.append(Grade(speaks, i, str(r["code"]), str(r["layer"]), r["side"], str(r["points"]), int(r["weight"]), went(r, m, central), was, found))
    return out


# ── the pass ───────────────────────────────────────────────────────────────────────────�

OPEN_SQL: Final = """
SELECT p.id, p.fixture_id, p.content, p.kickoff_at, r.reg_goals_home AS home, r.reg_goals_away AS away, f.status_short IN ('AET', 'PEN') AS longer
  FROM intel.idea_picks p JOIN core.fixture_results r ON r.fixture_id = p.fixture_id JOIN core.fixtures f ON f.id = p.fixture_id
 WHERE p.kickoff_at < %(before)s AND p.kickoff_at >= %(since)s AND r.reg_goals_home IS NOT NULL AND r.reg_goals_away IS NOT NULL
   AND EXISTS (SELECT 1 FROM intel.idea_pick_results x WHERE x.pick_id = p.id AND x.status <> 'void')
   AND NOT EXISTS (SELECT 1 FROM intel.idea_reason_grades g WHERE g.pick_id = p.id)
 ORDER BY p.kickoff_at, p.id
"""
STATS_SQL: Final = """
SELECT DISTINCT ON (s.fixture_id, s.team_side) s.fixture_id, s.team_side, s.expected_goals::float8 AS xg, s.shots_on_target::float8 AS sot, s.corners::float8 AS corners,
       s.shots::float8 AS shots, (s.yellow_cards + coalesce(s.red_cards, 0))::float8 AS cards
  FROM core.fixture_team_stats s WHERE s.fixture_id = ANY(%(ids)s::bigint[]) ORDER BY s.fixture_id, s.team_side, (s.source = 'api-football') DESC, s.fetched_at DESC
"""
MINUTES_SQL: Final = """
SELECT s.fixture_id, array_agg(s.provider_player_id) AS men FROM core.fixture_player_stats s
 WHERE s.fixture_id = ANY(%(ids)s::bigint[]) AND s.minutes > 0 AND s.provider_player_id IS NOT NULL GROUP BY 1
"""
STARTED_SQL: Final = """
SELECT l.fixture_id, array_agg(l.provider_player_id) AS men FROM core.fixture_lineup_players l
 WHERE l.fixture_id = ANY(%(ids)s::bigint[]) AND l.is_starter AND l.provider_player_id IS NOT NULL GROUP BY 1 HAVING count(*) >= 22
"""
"""Whose each of them is does not matter here - a player is asked for by his number -, so both read the table and not the view with the sides right (IA-634)."""
INSERT_SQL: Final = """
INSERT INTO intel.idea_reason_grades (pick_id, speaks, place, code, layer, side, points, weight, went, seen, found, graded_at)
VALUES (%(pick)s, %(speaks)s, %(place)s, %(code)s, %(layer)s, %(side)s, %(points)s, %(weight)s, %(went)s, %(seen)s, %(found)s, %(at)s)
ON CONFLICT ON CONSTRAINT idea_reason_grades_once DO NOTHING
"""


def _men(rows: Sequence[Mapping[str, Any]]) -> dict[int, frozenset[int]]:
    return {int(r["fixture_id"]): frozenset(int(x) for x in r["men"]) for r in rows}


def grade_pass(conn: psycopg.Connection[Any], *, at: datetime) -> int:
    """Grades the reasons of the picks whose match is over; how many picks."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(OPEN_SQL, {"before": at - AFTER, "since": at - WINDOW})
        rows = cur.fetchall()
        if not rows:
            return 0
        ids = {"ids": sorted({int(r["fixture_id"]) for r in rows})}
        stats: dict[int, dict[Side, dict[str, float]]] = {}
        cur.execute(STATS_SQL, ids)
        for s in cur.fetchall():
            stats.setdefault(int(s["fixture_id"]), {})[s["team_side"]] = {k: float(s[k]) for k in ("xg", "sot", "corners", "shots", "cards") if s[k] is not None}
        cur.execute(MINUTES_SQL, ids)
        minutes = _men(cur.fetchall())
        cur.execute(STARTED_SQL, ids)
        started = _men(cur.fetchall())
    done = 0
    for r in rows:
        fid = int(r["fixture_id"])
        if fid not in stats and at - r["kickoff_at"] < WITHOUT_STATISTICS:
            continue  # they may still come
        of_90 = {} if r["longer"] else stats.get(fid, {})  # the statistics of a match with extra time are of the hundred and twenty minutes
        found = grades(r["content"], Played(int(r["home"]), int(r["away"]), of_90, minutes.get(fid), started.get(fid)))
        for g in found:
            conn.execute(INSERT_SQL, {"pick": r["id"], "speaks": g.speaks, "place": g.place, "code": g.code, "layer": g.layer, "side": g.side, "points": g.points, "weight": g.weight,
                                      "went": g.went, "seen": g.seen, "found": Jsonb(dict(g.found)), "at": at})
        done += 1
    return done
