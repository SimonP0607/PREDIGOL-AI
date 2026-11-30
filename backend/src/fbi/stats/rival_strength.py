"""How strong a team's rival was at the date of each match, from the stored Elo (plan RP-6.3, finding H32): ``rival-strength-v1``.

The statistics documents hold a team's matches (``series``: the rival, the date, the goals) but not how strong each rival was. The Elo ratings
do (``features.elo_ratings``, the rating the models read): a walk through every stored result in kick-off order, so a team's rating BEFORE a
match is its rating after its last rated match before that kick-off. This module answers, for one competition season at one moment, in which
third of the league a rival stood at the date of a match:

* the ratings are those of the newest WHOLE run computed by the moment asked (as ``fbi.ai.packet.ELO_RUN_SQL``): a later run is never read,
  and with no run nothing is placed;
* a match is never part of its own past: when the caller names the match, its own rating row and everything rated after it are left out,
  whatever kick-off the ratings kept for it (a match rescheduled between the run and the document must not lend its result to itself);
* a team is *rated* at a date when it has ``MIN_RATED`` rated matches before it - with fewer its rating is still mostly the starting value.
  A rival that is not rated is not placed, and the league's thirds are the thirds of its rated teams;
* the thirds need ``MIN_TEAMS`` rated teams; teams with the same rating share the better rank;
* a rival that cannot be placed says why (``NO_RUN``, ``RIVAL_UNRATED``, ``RIVAL_FEW_MATCHES``, ``FEW_TEAMS``): it is never guessed.

A third DESCRIBES the rivals a team's past figures were made against. It forecasts nothing and decides nothing.

Read only: three SELECTs per competition season and moment. A caller that cuts several teams of one season loads it once.
"""

from __future__ import annotations

from bisect import bisect_left
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final

import psycopg

VERSION: Final = "rival-strength-v1"

TOP: Final = "top"
MID: Final = "mid"
BOTTOM: Final = "bottom"
THIRDS: Final = (TOP, MID, BOTTOM)
"""By the rival's strength, the strongest third first."""

MIN_RATED: Final = 10
"""As ``fbi.backtesting.walkforward.MIN_ELO_HISTORY`` (a test keeps them equal)."""
MIN_TEAMS: Final = 8
"""As ``fbi.stats.team.MIN_TEAMS``, the teams a league's percentile needs (a test keeps them equal)."""

NO_RUN: Final = "sin_corrida_de_fuerza"
RIVAL_UNRATED: Final = "rival_sin_fuerza"
RIVAL_FEW_MATCHES: Final = "rival_pocas_partidas"
FEW_TEAMS: Final = "pocos_equipos_con_fuerza"
REASONS: Final = (NO_RUN, RIVAL_UNRATED, RIVAL_FEW_MATCHES, FEW_TEAMS)

TABLES: Final = ("features.elo_ratings", "core.fixtures")


@dataclass(frozen=True, slots=True)
class History:
    """One team's rated matches of one Elo run, oldest first: when each kicked off and the team's rating after it."""

    kickoffs: tuple[datetime, ...] = ()
    ratings: tuple[float, ...] = ()
    position: Mapping[int, int] = field(default_factory=dict, compare=False, repr=False)
    """Where each match (``fixture_id``) sits in the history, when the loader knows it."""

    def before(self, moment: datetime, *, fixture_id: int | None = None) -> tuple[float | None, int]:
        """The team's rating going into ``moment`` and the rated matches it stands on: only matches that kicked off strictly before it, and
        never the match ``fixture_id`` itself nor anything rated after it, whatever kick-off the ratings kept for that match."""
        n = bisect_left(self.kickoffs, moment)
        own = self.position.get(fixture_id) if fixture_id is not None else None
        if own is not None and own < n:
            n = own
        return (self.ratings[n - 1] if n else None), n


@dataclass(frozen=True, slots=True)
class Placement:
    """Where a rival stood in its league at the date of a match, or why that cannot be said."""

    third: str | None
    reason: str | None = None
    rating: float | None = None
    rank: int | None = None
    """1 is the strongest of the rated teams; equal ratings share the better rank."""
    rated_teams: int = 0


def third_of(rank: int, rated_teams: int) -> str:
    """The third of the ``rank``-th of ``rated_teams`` teams: with 20, ranks 1-7, 8-14 and 15-20. Pure."""
    if not 1 <= rank <= rated_teams:
        raise ValueError(f"rank {rank} of {rated_teams} teams")
    if (rank - 1) * 3 < rated_teams:
        return TOP
    return MID if (rank - 1) * 3 < 2 * rated_teams else BOTTOM


@dataclass(frozen=True, slots=True)
class LeagueStrength:
    """What the Elo says of the teams of one competition season, as known at ``at`` (None: no cut-off)."""

    competition_season_id: int
    at: datetime | None
    run: tuple[str, int] | None
    """(``elo_version``, ``run_id``) of the run it reads, or None when no whole run had been computed by the moment asked."""
    teams: frozenset[int] = frozenset()
    histories: Mapping[int, History] = field(default_factory=dict)

    @property
    def run_id(self) -> str | None:
        """The run as a fact cites it: ``elo-v2.0:412``."""
        return None if self.run is None else f"{self.run[0]}:{self.run[1]}"

    def place(self, rival_id: int, kickoff: datetime, *, fixture_id: int | None = None) -> Placement:
        """The third of the league ``rival_id`` stood in going into a match that kicked off at ``kickoff``. ``fixture_id`` names that match,
        so that nobody's rating - the rival's or another team's of the league - counts it or anything rated after it. Pure."""
        if self.run is None:
            return Placement(None, NO_RUN)
        rating, rated_matches = self.histories.get(rival_id, History()).before(kickoff, fixture_id=fixture_id)
        if rating is None:
            return Placement(None, RIVAL_UNRATED)
        if rated_matches < MIN_RATED:
            return Placement(None, RIVAL_FEW_MATCHES, rating)
        others = [r for r, n in (self.histories.get(t, History()).before(kickoff, fixture_id=fixture_id) for t in self.teams if t != rival_id)
                  if r is not None and n >= MIN_RATED]
        rated_teams = len(others) + 1
        if rated_teams < MIN_TEAMS:
            return Placement(None, FEW_TEAMS, rating, None, rated_teams)
        rank = 1 + sum(1 for r in others if r > rating)
        return Placement(third_of(rank, rated_teams), None, rating, rank, rated_teams)


# ── the database ─────────────────────────────────────────────────────────────────────────────────────────────

RUN_SQL: Final = """
WITH RECURSIVE runs AS (
    (SELECT elo_version, run_id, computed_at FROM features.elo_ratings ORDER BY elo_version DESC, run_id DESC LIMIT 1)
    UNION ALL
    SELECT nxt.elo_version, nxt.run_id, nxt.computed_at FROM runs, LATERAL (
        SELECT e.elo_version, e.run_id, e.computed_at FROM features.elo_ratings e
         WHERE (e.elo_version, e.run_id) < (runs.elo_version, runs.run_id)
         ORDER BY e.elo_version DESC, e.run_id DESC LIMIT 1) nxt
)
SELECT elo_version, run_id FROM runs WHERE %(at)s::timestamptz IS NULL OR computed_at <= %(at)s LIMIT 1
"""
"""The newest whole Elo run computed by the moment asked, walked on the primary key (the same walk as ``fbi.ai.packet.ELO_RUN_SQL``)."""

TEAMS_SQL: Final = """
SELECT DISTINCT t FROM core.fixtures f, LATERAL (VALUES (f.home_team_id), (f.away_team_id)) v(t)
 WHERE f.competition_season_id = %(cs)s
"""
"""The teams of the season: the league whose thirds are cut."""

HISTORY_SQL: Final = """
SELECT team_id, kickoff_at, rating_after, fixture_id
  FROM features.elo_ratings
 WHERE elo_version = %(version)s AND run_id = %(run)s AND team_id = ANY(%(teams)s)
   AND (%(at)s::timestamptz IS NULL OR kickoff_at < %(at)s)
 ORDER BY team_id, kickoff_at, fixture_id
"""
"""Every rated match of those teams in that run, oldest first, in any competition: a rating is a team's, not a league's."""


def load(conn: psycopg.Connection[Any], *, competition_season_id: int, at: datetime | None = None) -> LeagueStrength:
    """What the Elo says of the teams of a competition season as known at ``at`` (None: no cut-off). Read only."""
    with conn.cursor() as cur:
        cur.execute(RUN_SQL, {"at": at})
        found = cur.fetchone()
        if found is None:
            return LeagueStrength(competition_season_id, at, None)
        run = (str(found[0]), int(found[1]))
        cur.execute(TEAMS_SQL, {"cs": competition_season_id})
        teams = frozenset(int(r[0]) for r in cur.fetchall())
        if not teams:
            return LeagueStrength(competition_season_id, at, run)
        cur.execute(HISTORY_SQL, {"version": run[0], "run": run[1], "teams": sorted(teams), "at": at})
        kickoffs: dict[int, list[datetime]] = {}
        ratings: dict[int, list[float]] = {}
        position: dict[int, dict[int, int]] = {}
        for team_id, kickoff_at, rating_after, fixture_id in cur.fetchall():
            position.setdefault(int(team_id), {})[int(fixture_id)] = len(kickoffs.setdefault(int(team_id), []))
            kickoffs[int(team_id)].append(kickoff_at)
            ratings.setdefault(int(team_id), []).append(float(rating_after))
    return LeagueStrength(competition_season_id, at, run, teams,
                          {t: History(tuple(kickoffs[t]), tuple(ratings[t]), position[t]) for t in kickoffs})


__all__ = ["BOTTOM", "FEW_TEAMS", "MID", "MIN_RATED", "MIN_TEAMS", "NO_RUN", "REASONS", "RIVAL_FEW_MATCHES", "RIVAL_UNRATED", "TABLES", "THIRDS",
           "TOP", "VERSION", "History", "LeagueStrength", "Placement", "load", "third_of"]
