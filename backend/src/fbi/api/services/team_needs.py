"""«Qué le sirve» (UX-532): the table of a club's next league match, and where each result of it can leave the club when the round is over.

The table is the one the match page shows (``center.match_standings``), brought up to date with the matches that ended after it was read; the
sums are ``fbi.statmath.round_places``. Nothing is said when it could be false: a table whose points cannot be brought up to date, the first
matches of a season, a competition whose points are not three, one and none, or a round that cannot be followed.

The round: every match of the table's stage that is not over and is played before the last one of the round of the club's match - a match put
off from another round and played these days counts too -, and before the club plays again.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Final

import psycopg

from fbi.api.cache import STALE_DAY, shared
from fbi.api.contracts.center import StandingsTable, TableRow
from fbi.api.contracts.product import CompetitionBadge, TeamBadge
from fbi.api.contracts.team_needs import MatchNeeds, NeedsMatch, NeedsReach, NeedsWish, TeamNeeds
from fbi.api.envelope import Envelope, ok
from fbi.api.repositories import center as repo
from fbi.api.repositories import fetch_all, fetch_one
from fbi.api.services.center import match_standings
from fbi.api.services.round_names import match_round
from fbi.competitions import rules as rl
from fbi.competitions.stages import stage_of
from fbi.core.clock import now as clock_now
from fbi.statmath import round_places as rp

KEPT_SECONDS: Final = 60.0
AHEAD: Final = timedelta(days=8)
ROUND: Final = timedelta(days=5)
"""How far from the club's match another one of its round is still the same match day (one put off for weeks is not)."""
LAG: Final = 2
"""The matches of a club a table may be behind by and still be brought up to date."""
PLAYED: Final = 5
"""Before the fifth match of a league a result moves a club half a table, and says nothing. A group has fewer (``SMALL``)."""
SMALL: Final = 6

Conn = psycopg.Connection[Any]
Row = Mapping[str, Any]

NEXT_SQL: Final = """
SELECT f.id FROM core.fixtures f
 WHERE (f.home_team_id = %(team)s OR f.away_team_id = %(team)s) AND f.status_group IN ('scheduled', 'live')
   AND f.kickoff_at > %(since)s AND f.kickoff_at < %(until)s
 ORDER BY f.kickoff_at, f.id LIMIT 4
"""

SEASON_SQL: Final = """
SELECT f.id, f.round, f.home_team_id AS home, f.away_team_id AS away, f.kickoff_at, f.status_group, f.status_short,
       (f.status_group = 'finished' OR f.status_short IN ('AWD', 'WO')) AS over, r.reg_goals_home, r.reg_goals_away, r.goals_home, r.goals_away
  FROM core.fixtures f LEFT JOIN core.fixture_results r ON r.fixture_id = f.id
 WHERE f.competition_season_id = %(cs)s AND f.kickoff_at IS NOT NULL
 ORDER BY f.kickoff_at, f.id
"""

COMPETITION_SQL: Final = """
SELECT c.id, c.name, c.country, c.logo_url, c.flag_url, c.competition_type, c.provider_league_id, s.season
  FROM core.competition_seasons s JOIN core.competitions c ON c.id = s.competition_id WHERE s.id = %(cs)s
"""
TEAMS_SQL: Final = "SELECT id, name, logo_url FROM core.teams WHERE id = ANY(%(ids)s)"
FOLLOWED_SQL: Final = "SELECT team_id FROM customer.favorites WHERE user_id = %(user)s AND kind = 'team' ORDER BY team_id"


@dataclass(frozen=True, slots=True)
class Board:
    """A table with the points of every match that is over, and the matches of the round that are not."""

    points: dict[int, int]
    played: dict[int, int]
    games: list[rp.Game]
    fixtures: dict[int, Row]


def _gain(m: Row, team: int) -> int | None:
    """The points a match that is over gave one of its sides; None without its score."""
    home, away = m["goals_home"], m["goals_away"]
    if home is None or away is None:
        return None
    if home == away:
        return rp.DRAW
    return rp.WIN if (home > away) == (m["home"] == team) else 0


def brought_up(rows: Sequence[TableRow], stage: Sequence[Row], read_at: datetime) -> tuple[dict[int, int], dict[int, int]] | None:
    """Each club's points and matches with the ones that ended after the table was read. None when they cannot be known: a club too many
    matches behind, one of them without its score, or a table that counts more matches than its stage has (it carries another's) and may be
    behind. Pure."""
    points, played = {r.team_id: r.points for r in rows}, {r.team_id: r.played for r in rows}
    for r in rows:
        mine = [m for m in stage if m["over"] and r.team_id in (m["home"], m["away"])]
        behind = len(mine) - r.played
        if behind < 0:
            if any(m["kickoff_at"] + timedelta(minutes=110) > read_at for m in mine):
                return None
            continue
        if behind > LAG:
            return None
        for m in mine[len(mine) - behind:]:
            gain = _gain(m, r.team_id)
            if gain is None:
                return None
            points[r.team_id] += gain
            played[r.team_id] += 1
    return points, played


def round_left(stage: Sequence[Row], match: Row, team: int) -> list[Row]:
    """The matches left of the match day of ``match`` (module). Pure."""
    left = [m for m in stage if not m["over"] and m["status_group"] in ("scheduled", "live")]
    same = [m["kickoff_at"] for m in left if m["round"] == match["round"] and abs(m["kickoff_at"] - match["kickoff_at"]) <= ROUND]
    until = max([match["kickoff_at"], *same])
    again = [m["kickoff_at"] for m in left if team in (m["home"], m["away"]) and m["kickoff_at"] > match["kickoff_at"]]
    if again:
        until = min(until, min(again) - timedelta(minutes=1))
    return [m for m in left if m["id"] == match["id"] or (m["kickoff_at"] <= until and team not in (m["home"], m["away"]))]


def own_group(rows: Sequence[TableRow], stage: Sequence[Row], team: int) -> list[TableRow] | None:
    """The club's own group, where the provider files several under one name (the two cuadrangulares of the Liga BetPlay: places 1 to 4 twice):
    the clubs that meet in the stage. The table itself when it is one; None when the groups cannot be told apart. Pure."""
    if len({r.rank for r in rows}) == len(rows):
        return list(rows)
    clubs, group, met = {r.team_id for r in rows}, {team}, {team}
    while met:
        met = {t for m in stage if {m["home"], m["away"]} <= clubs and {m["home"], m["away"]} & met for t in (m["home"], m["away"])} - group
        group |= met
    mine = [r for r in rows if r.team_id in group]
    return mine if len(mine) > 1 and sorted(r.rank for r in mine) == list(range(1, len(mine) + 1)) else None


def _table_of(tables: Sequence[StandingsTable], team: int) -> StandingsTable | None:
    return next((t for t in tables if t.kind in ("full", "group") and any(r.team_id == team for r in t.rows)), None)


def _plain_points(league: int | None, season: int | None) -> bool:
    """A win is worth three points, a draw one, and nothing else is given (a shoot-out after a level match, in two cups of the British Isles)."""
    if league is None or season is None:
        return True
    answer = rl.rules_for(int(league), int(season))
    points = getattr(getattr(answer, "rules", None), "points", None)
    return points is None or (points.win, points.draw, points.loss, points.shootout) == (rp.WIN, rp.DRAW, 0, 0)


def _ranked(rows: Sequence[TableRow], points: Mapping[int, int], played: Mapping[int, int]) -> list[TableRow]:
    """The rows in their order of now: by points, and level clubs as the table had them. The marks of a zone stay with its places."""
    order = sorted(rows, key=lambda r: (-points[r.team_id], r.rank))
    marks = sorted(rows, key=lambda r: r.rank)
    return [r.model_copy(update={"rank": m.rank, "points": points[r.team_id], "played": played[r.team_id], "description": m.description,
                                 "zone": m.zone, "place": m.place}) for r, m in zip(order, marks, strict=True)]


def _reach(x: rp.Reach) -> NeedsReach:
    return NeedsReach(points=x.points, best=x.best, worst=x.worst, level=list(x.level),
                      wishes=[NeedsWish(fixture_id=w.game, results=list(w.results)) for w in x.wishes])


def _build(conn: Conn, fixture_id: int, teams: Sequence[int]) -> dict[int, TeamNeeds]:
    """What each of the clubs asked needs in a match of theirs; one with nothing to tell is left out."""
    fx = fetch_one(conn, repo.FIXTURE, {"f": fixture_id})
    if fx is None or fx["status_group"] not in ("scheduled", "live") or not _plain_points(fx["provider_league_id"], fx["season"]):
        return {}
    lines, _, tables = match_standings(conn, fx)
    if not lines:
        return {}
    season = fetch_all(conn, SEASON_SQL, {"cs": fx["competition_season_id"]})
    out: dict[int, TeamNeeds] = {}
    competition = fetch_one(conn, COMPETITION_SQL, {"cs": fx["competition_season_id"]}) or {}
    for team in teams:
        table = _table_of(tables, team)
        if table is None or table.stage is None:
            continue
        stage = [m for m in season if stage_of(m["round"]) == table.stage]
        mine = next((m for m in stage if m["id"] == fixture_id), None)
        group = own_group(table.rows, stage, team)
        now = None if group is None else brought_up(group, stage, lines[0].snapshot_at)
        if mine is None or group is None or now is None:
            continue
        points, played = now
        if played[team] < (1 if len(group) <= SMALL else PLAYED):
            continue
        games = {m["id"]: m for m in round_left(stage, mine, team)}
        reaches = rp.reaches(points, team, rp.Game(mine["id"], mine["home"], mine["away"]),
                             [rp.Game(m["id"], m["home"], m["away"]) for m in games.values()])
        if reaches is None:
            continue
        wished = {w.game for r in reaches.values() for w in r.wishes} | {fixture_id}
        names = {int(r["id"]): TeamBadge(**r) for r in fetch_all(conn, TEAMS_SQL, {
            "ids": sorted({team} | {t for g in wished for t in (games[g]["home"], games[g]["away"])})})}

        def as_match(m: Row, names: Mapping[int, TeamBadge] = names) -> NeedsMatch:
            return NeedsMatch(fixture_id=m["id"], kickoff_at=m["kickoff_at"], status_group=m["status_group"], home=names[m["home"]],
                              away=names[m["away"]])
        rows = _ranked(group, points, played)
        out[team] = TeamNeeds(
            team=names[team], competition=CompetitionBadge(**{k: competition[k] for k in ("id", "name", "country", "logo_url", "flag_url")}),
            round=fx["round"], round_name=match_round(fx["provider_league_id"], fx["season"], fx["round"], competition["competition_type"]),
            match=as_match(mine), rank=next(r.rank for r in rows if r.team_id == team), rows=rows, zones_reviewed=table.zones_reviewed,
            win=_reach(reaches["win"]), draw=_reach(reaches["draw"]), loss=_reach(reaches["loss"]),
            others=[as_match(m) for m in games.values() if m["id"] in wished and m["id"] != fixture_id])
    return out


@shared(KEPT_SECONDS, stale=STALE_DAY)
def of_team(conn: Conn, team_id: int) -> Envelope[TeamNeeds | None]:
    """The club's next match with a table, in the next eight days (or being played)."""
    at = clock_now()
    for r in fetch_all(conn, NEXT_SQL, {"team": team_id, "since": at - timedelta(hours=4), "until": at + AHEAD}):
        found = _build(conn, int(r["id"]), [team_id]).get(team_id)
        if found is not None:
            return ok(found, data_as_of=at)
    return ok(None, data_as_of=at)


@shared(KEPT_SECONDS, stale=STALE_DAY)
def of_match(conn: Conn, fixture_id: int) -> Envelope[MatchNeeds]:
    """What each side of a match needs."""
    fx = fetch_one(conn, repo.FIXTURE, {"f": fixture_id}) or {}
    home, away = fx.get("home_team_id"), fx.get("away_team_id")
    found = _build(conn, fixture_id, [t for t in (home, away) if t is not None])
    return ok(MatchNeeds(fixture_id=fixture_id, home=found.get(home) if home else None, away=found.get(away) if away else None),
              data_as_of=clock_now())


def of_reader(conn: Conn, user_id: int) -> Envelope[list[TeamNeeds]]:
    """The reader's clubs that have something to tell, the first to play first."""
    teams = [int(r["team_id"]) for r in fetch_all(conn, FOLLOWED_SQL, {"user": user_id})]
    found = [x.data for t in teams if (x := of_team(conn, t)).data is not None]
    mine = sorted((x for x in found if x is not None), key=lambda x: (x.match.kickoff_at, x.team.id))
    return ok(mine, count=len(mine), data_as_of=clock_now())
