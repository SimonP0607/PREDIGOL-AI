"""The report of the cuts of RP-6.3 over the real documents: for the teams of the coming matches, which cuts each one can use and how its
series splits by the strength of the rival (``stats-cuts-report-v1``).

Read only. It reads the documents and the Elo through ``fbi.stats.cuts`` (the strength of each competition season is loaded once and shared
by its teams); it builds no fact, forecasts nothing and writes nothing. Six cuts are counted for a team: at home, away, by halves, and against
the strongest, the middle and the weakest third of its league. A cut is *available* with enough sample; the others say why not, and a match
of a series whose rival could not be placed is counted with its reason - the report never fills one in.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta
from typing import Any, Final

import psycopg

from fbi.stats import cuts, rival_strength

VERSION: Final = "stats-cuts-report-v1"
UPCOMING_DAYS: Final = 7
CUT_NAMES: Final = ("home", "away", "halves", *cuts.RIVAL_THIRDS)
"""The six cuts counted for a team. How the series was split (``rival_strength``) is reported apart: it is not a cut of figures."""
SPLIT_COUNTS: Final = ("matches", "placed", *rival_strength.THIRDS)
"""The keys of the split that are not reasons."""

UPCOMING_SQL: Final = """
SELECT competition_season_id, home_team_id, away_team_id FROM core.fixtures
 WHERE kickoff_at > %(at)s AND kickoff_at <= %(hi)s AND status_group = 'scheduled' ORDER BY kickoff_at, id
"""


def named(team: cuts.TeamCuts) -> dict[str, cuts.Cut]:
    """A team's six cuts by name. A third that was not cut (no split) is absent: the caller counts it with the split's own state."""
    return {"home": team.home, "away": team.away, "halves": team.halves} | {c.name: c for c in team.rival_thirds}


def team_json(team: cuts.TeamCuts) -> dict[str, Any]:
    """One team's cuts as plain data: each with its sample, its state and its figures, and how the series was split."""
    def one(c: cuts.Cut) -> dict[str, Any]:
        return {"sample": c.sample, "state": c.state, "reason": c.reason, "document_id": c.document_id,
                "computed_at": None if c.computed_at is None else c.computed_at.isoformat(), "basis": c.basis, "values": dict(c.values)}

    return {"scope": team.scope, "cuts": {name: one(c) for name, c in named(team).items()}, "rival_strength": one(team.rival_strength),
            "available": cuts.available(list(named(team).values()))}


def upcoming(conn: psycopg.Connection[Any], *, at: datetime, days: int, scope: str, min_sample: int) -> dict[str, Any]:
    """The cuts of the teams that play in the ``days`` days after ``at``, read at the cut-off ``at``."""
    with conn.cursor() as cur:
        cur.execute(UPCOMING_SQL, {"at": at, "hi": at + timedelta(days=days)})
        fixtures = [(int(cs), int(home), int(away)) for cs, home, away in cur.fetchall()]
    strengths: dict[int, rival_strength.LeagueStrength] = {}
    available: dict[tuple[int, int], int] = {}
    states: dict[str, Counter[str]] = {name: Counter() for name in CUT_NAMES}
    split_states: Counter[str] = Counter()
    split_reasons: Counter[str] = Counter()
    left: Counter[str] = Counter()
    by_third: Counter[str] = Counter()
    series_matches = placed = 0
    for cs, home, away in fixtures:
        if cs not in strengths:
            strengths[cs] = rival_strength.load(conn, competition_season_id=cs, at=at)
        for team_id in (home, away):
            if (cs, team_id) in available:
                continue
            team = cuts.read_team_cuts(conn, team_id=team_id, competition_season_id=cs, scope=scope, as_of=at, min_sample=min_sample,
                                       strength=strengths[cs])
            mine = named(team)
            split = team.rival_strength
            for name in CUT_NAMES:
                states[name][mine[name].state if name in mine else split.state] += 1
            available[(cs, team_id)] = cuts.available(list(mine.values()))
            split_states[split.state] += 1
            if split.reason:
                split_reasons[split.reason] += 1
            series_matches += int(split.values.get("matches", 0))
            placed += int(split.values.get("placed", 0))
            by_third.update({third: int(split.values.get(third, 0)) for third in rival_strength.THIRDS})
            left.update({k: int(v) for k, v in split.values.items() if k not in SPLIT_COUNTS})
    per_team = list(available.values())
    per_match = [available[(cs, home)] + available[(cs, away)] for cs, home, away in fixtures]
    runs = sorted({s.run_id for s in strengths.values() if s.run_id is not None})
    return {
        "matches": len(fixtures), "teams": len(per_team), "seasons": len(strengths),
        "seasons_without_strength_run": sum(1 for s in strengths.values() if s.run is None), "elo_runs": runs,
        "cuts": {name: dict(sorted(states[name].items())) for name in CUT_NAMES},
        "available_per_team": {"mean": round(sum(per_team) / len(per_team), 3) if per_team else None,
                               "distribution": {str(k): sum(1 for v in per_team if v == k) for k in range(len(CUT_NAMES) + 1)}},
        "available_per_match": {"mean": round(sum(per_match) / len(per_match), 3) if per_match else None},
        "rival_split": {"by_state": dict(sorted(split_states.items())), "by_reason": dict(sorted(split_reasons.items())),
                        "series_matches": series_matches, "placed": placed,
                        "placed_share": round(placed / series_matches, 4) if series_matches else None,
                        "by_third": {third: by_third[third] for third in rival_strength.THIRDS}, "left_out": dict(sorted(left.items()))},
    }


def report(conn: psycopg.Connection[Any], *, at: datetime, days: int, scope: str, min_sample: int) -> dict[str, Any]:
    """What the command prints: the cuts of the teams of the coming ``days`` days at ``at``, with what it was asked for."""
    return {"version": VERSION, "cuts_version": cuts.VERSION, "strength_version": rival_strength.VERSION, "as_of": at.isoformat(),
            "days": days, "scope": scope, "min_sample": min_sample, "min_rated": rival_strength.MIN_RATED,
            "min_teams": rival_strength.MIN_TEAMS} | upcoming(conn, at=at, days=days, scope=scope, min_sample=min_sample)


def one_team(conn: psycopg.Connection[Any], *, team_id: int, competition_season_id: int, at: datetime, scope: str,
             min_sample: int) -> dict[str, Any]:
    """One team's cuts at ``at``, to be checked by hand against its documents and the Elo."""
    team = cuts.read_team_cuts(conn, team_id=team_id, competition_season_id=competition_season_id, scope=scope, as_of=at, min_sample=min_sample)
    return {"version": VERSION, "cuts_version": cuts.VERSION, "strength_version": rival_strength.VERSION, "as_of": at.isoformat(),
            "team_id": team_id, "competition_season_id": competition_season_id, "min_sample": min_sample} | team_json(team)


__all__ = ["CUT_NAMES", "SPLIT_COUNTS", "UPCOMING_DAYS", "VERSION", "named", "one_team", "report", "team_json", "upcoming"]
