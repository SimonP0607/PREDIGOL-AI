"""The difficulty of a team's coming matches served to readers (plan PM, PM-08-05; BE-123): ``GET /teams/{id}/schedule-difficulty``.

The index is ``fbi.competitions.schedule_difficulty`` (BE-079): the mean Elo of the next 5 rivals within 60 days as the team faces them
(the home advantage of the Elo taken off or added), the same mean at home and away, a 95 % margin from how much each rival's rating
moved lately, and ``incierto`` when a rival is rated on few matches. This module only serves it:

* **404 while ``FBI_SCHEDULE_DIFFICULTY`` is off** (the default), like the other readers' switches. The owner signed DM-14 on 17-dic-2026
  («FIRMO TODO», «FIRMO DM-14»); he turns it on in a window of the kit.
* **The league to compare** is the team's newest league season (the competitions of type ``league`` among its matches of the last 120
  days and the next 60): the mean Elo of its teams, the «average rival», and the gap of the index to it.
* **Never a forecast**: ``note`` says «Es la fuerza con la que están valorados los rivales, no un pronóstico de resultados.» and
  ``formula`` is the text Metodología publishes. ``not_available`` with ``sin_partidos`` when no rated rival comes in the next 60 days.

As of now, kept 60 s per team (``fbi.api.cache.shared``). Reads only; writes nothing; 0 provider requests.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Final

from fbi.api.cache import STALE_LONG, shared
from fbi.api.contracts.common import TeamRef
from fbi.api.contracts.schedule_difficulty import (
    NOTE_ES,
    DifficultyCompetition,
    DifficultyIndex,
    DifficultyLeague,
    DifficultyRival,
    DifficultySide,
    EloRun,
    ScheduleDifficultyOut,
)
from fbi.api.envelope import DataStatus, Envelope, ok, unavailable
from fbi.api.problem import ApiError
from fbi.api.repositories import Conn, fetch_all, fetch_one
from fbi.api.switches import schedule_difficulty_on
from fbi.competitions import schedule_difficulty as sd

CACHE_SECONDS: Final = 60
LEAGUE_PAST: Final = timedelta(days=120)

TEAM_SQL: Final = "SELECT id FROM core.teams WHERE id = %(team)s"
TEAMS_SQL: Final = "SELECT id, name, provider_team_id, logo_url FROM core.teams WHERE id = ANY(%(ids)s)"
LEAGUE_SQL: Final = """
SELECT cs.id AS season_id, cs.season, c.id AS competition_id, c.name
  FROM core.fixtures f
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
 WHERE (f.home_team_id = %(team)s OR f.away_team_id = %(team)s) AND c.type = 'league'
   AND f.kickoff_at >= %(lo)s AND f.kickoff_at < %(hi)s AND f.created_at <= %(at)s
 ORDER BY f.kickoff_at DESC, f.id DESC
 LIMIT 1
"""
"""The team's newest league season: the league of its latest match, played or coming, in the window."""


def _now() -> datetime:
    return datetime.now(UTC)


def _guard() -> None:
    if not schedule_difficulty_on():
        raise ApiError(404, "not_found", "not found")


def _round(x: float | None) -> float | None:
    return None if x is None else round(x, 1)


def served(td: sd.TeamDifficulty, teams: dict[int, TeamRef], league: DifficultyLeague | None) -> ScheduleDifficultyOut:
    """The reader's contract of a team's index (a rival the catalogue does not know is left out: never invented)."""
    doc = td.as_json(shadow=False)
    d = doc["difficulty"]
    rivals = [
        DifficultyRival(fixture_id=r["fixture_id"], kickoff_at=r["kickoff_at"], opponent=teams[r["opponent_id"]], venue=r["venue"],
                        elo=r["elo"], elo_faced=r["elo_faced"], rated_matches=r["rated_matches"], flag=r["flag"])
        for r in doc["rivals"] if r["opponent_id"] in teams
    ]
    return ScheduleDifficultyOut(
        version="schedule-difficulty-v1", team_id=td.team_id, as_of=td.at,
        elo_run=None if td.elo_run is None else EloRun(version=td.elo_run[0], run_id=td.elo_run[1]),
        rivals=rivals,
        difficulty=DifficultyIndex(n=d["n"], index=d["index"], margin95=d["margin95"], interval95=d["interval95"],
                                   home=DifficultySide(**d["home"]), away=DifficultySide(**d["away"]), unrated=d["unrated"],
                                   state=d["state"]),
        league=league, formula=sd.FORMULA, note=NOTE_ES)


def league_of(index: float | None, competition_id: int, name: str, season: int, rated: int, mean: float | None) -> DifficultyLeague:
    gap = None if index is None or mean is None else index - mean
    return DifficultyLeague(competition=DifficultyCompetition(id=competition_id, name=name), season=season, rated_teams=rated,
                            mean=_round(mean), gap=_round(gap))


def team(conn: Conn, team_id: int) -> Envelope[ScheduleDifficultyOut]:
    _guard()
    return _cached(conn, team_id)


@shared(CACHE_SECONDS, stale=STALE_LONG)
def _cached(conn: Conn, team_id: int) -> Envelope[ScheduleDifficultyOut]:
    if fetch_one(conn, TEAM_SQL, {"team": team_id}) is None:
        raise ApiError(404, "not_found", "not found")
    at = _now()
    td = sd.team_difficulty(conn, team_id, at=at)
    ids = sorted({r.opponent_id for r in td.rivals})
    teams = {int(r["id"]): TeamRef(id=int(r["id"]), name=str(r["name"]), provider_team_id=int(r["provider_team_id"]),
                                   logo_url=r["logo_url"]) for r in fetch_all(conn, TEAMS_SQL, {"ids": ids})} if ids else {}
    row = fetch_one(conn, LEAGUE_SQL, {"team": team_id, "lo": at - LEAGUE_PAST, "hi": at + sd.HORIZON, "at": at})
    league = None
    if row is not None:
        rated, mean = sd.league_mean(conn, int(row["season_id"]), at=at)
        league = league_of(td.difficulty.index, int(row["competition_id"]), str(row["name"]), int(row["season"]), rated, mean)
    out = served(td, teams, league)
    if td.difficulty.state == "sin_partidos":
        return unavailable(out, "sin_partidos", status=DataStatus.NOT_AVAILABLE, data_as_of=at)
    return ok(out, data_as_of=at)
