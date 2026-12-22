"""IA-514: THE TABLE OF A SEASON THE PROVIDER GIVES NONE OF, FROM ITS MATCHES AND ITS RULEBOOK.

On 22-dec-2026 fifteen followed competitions had a league or a group phase, every result of it, and no table: Colombia's women's league and
fourteen cups. The provider does not give one, and the page of the women's league offered only its matches. Where the season has its rulebook
(nine of them) the table is computed with ``fbi.competitions.season_tables`` - the function the daily check compares with every table the
provider does give - and served in the shape of those, so a page draws both the same way.

Only a season with no table of the provider's; the moment it gives one, that is the one served. Nothing without a rulebook: the points of a
shoot-out (EFL Trophy, Scottish League Cup) and the order of level clubs are the regulation's, not a guess. A group carries the name of its
draw when the rulebook has it (``Phase.group_names``); without one the page numbers them.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

import structlog

from fbi.ai import context as ctx
from fbi.api.contracts.center import RowPlace, RowZone, StandingsTable, TableRow, TableSplit
from fbi.api.repositories import Conn, fetch_all, fetch_one
from fbi.competitions import rules as rl
from fbi.competitions import season_tables as st
from fbi.competitions.phases import phase_of, stage_of

log = structlog.get_logger(__name__)

SEASON_SQL: Final = """
SELECT cs.id, cs.season FROM core.competition_seasons cs
 WHERE cs.competition_id = %(c)s AND (%(season)s::int IS NULL OR cs.season = %(season)s::int)
   AND EXISTS (SELECT 1 FROM core.fixtures f WHERE f.competition_season_id = cs.id AND f.status_group = 'finished')
 ORDER BY cs.season DESC LIMIT 1
"""
"""The season asked, or the newest with a match played."""

MATCHES_SQL: Final = """
SELECT f.provider_fixture_id AS fixture, f.round, f.status_short, th.provider_team_id AS home, ta.provider_team_id AS away,
       r.goals_home, r.goals_away, r.pen_home, r.pen_away
  FROM core.fixtures f
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
  LEFT JOIN core.fixture_results r ON r.fixture_id = f.id
 WHERE f.competition_season_id = %(cs)s
 ORDER BY f.kickoff_at, f.id
"""

TEAMS_SQL: Final = "SELECT t.id, t.provider_team_id, t.name, t.logo_url FROM core.teams t WHERE t.provider_team_id = ANY(%(ids)s)"

ZONES: Final[tuple[tuple[str, RowZone, RowPlace | None], ...]] = (
    ("champion", "title", "title"), ("promotion", "promotion", "promotion"), ("next_phase", "playoff", None), ("title_playoff", "playoff", None),
    ("continental", "europe", None), ("relegation", "relegation", "relegation"), ("relegation_playoff", "relegation", "relegation_playoff"),
    ("playoff_place", "promotion", "playoff"))
"""What each zone of a rulebook is in the reading's words (IA-391). A place that gives two things carries the first of them here: the winner of
a group of Concacaf's League B goes up, and to its finals too."""


@dataclass(frozen=True, slots=True)
class Own:
    """A table PrediGol computes, and the provider's label of the stage it ranks (the table may call it otherwise: ``Phase.stage_called``)."""

    stage: str
    table: StandingsTable


@dataclass(frozen=True, slots=True)
class Computed:
    cs_id: int
    season: int
    tables: tuple[Own, ...]


def _int(v: Any) -> int | None:
    return None if v is None else int(v)


def zones_of(reading: st.TableReading, *, with_places: bool) -> dict[int, tuple[RowZone, RowPlace | None]]:
    """What the place of each club gives, by the rulebook. A zone that depends on something outside the table (the best of the runners-up) is
    not told of any club."""
    out: dict[int, tuple[RowZone, RowPlace | None]] = {}
    for kind, zone, place in ZONES:
        for z in reading.zones:
            if z["kind"] == kind and z["state"] != "condicional":
                for team in z["teams"]:
                    out.setdefault(int(team), (zone, place if with_places else None))
    return out


def splits_of(matches: Sequence[st.Match]) -> dict[int, dict[str, TableSplit]]:
    """The home and the away games of each club, from the matches the table counts."""
    out: dict[int, dict[str, Counter[str]]] = {}
    for m in matches:
        if not m.counts or m.home_goals is None or m.away_goals is None:
            continue
        for team, side, scored, against in ((m.home, "home", m.home_goals, m.away_goals), (m.away, "away", m.away_goals, m.home_goals)):
            n = out.setdefault(team, {"home": Counter(), "away": Counter()})[side]
            n["played"] += 1
            n["wins" if scored > against else "losses" if scored < against else "draws"] += 1
            n["goals_for"] += scored
            n["goals_against"] += against
    return {team: {side: TableSplit(**{k: n[k] for k in ("played", "wins", "draws", "losses", "goals_for", "goals_against")})
                   for side, n in sides.items()} for team, sides in out.items()}


def _group_name(phase: rl.Phase, members: set[int]) -> str | None:
    return next((name for name, club in phase.group_names.items() if club in members), None)


def tables(rules: rl.CompetitionRules, season: int, matches: Sequence[st.Match], teams: Mapping[int, Mapping[str, Any]], *,
           decisions: Mapping[int, st.Decisions] | None = None, with_places: bool = False) -> list[Own]:
    """Every phase of the season that is ranked and has begun, in the order they are played; its groups by the name of the draw. ``teams``: the
    clubs' own rows by the provider's id. Pure."""
    reading = st.compute(rules, season, matches, decisions=decisions)
    phases = {f"{t.key}.{p.key}": p for t, p in rules.phases()}
    of = {m.fixture: m for m in matches}
    plain = (rules.points.win, rules.points.draw, rules.points.loss, rules.points.shootout) == (3, 1, 0, 0)
    """The page counts the points of the home and the away games itself, 3 and 1: where a shoot-out gives one more, they are not offered."""
    out: list[tuple[int, str, Own]] = []
    for r in reading.phases:
        key, _, number = r.key.partition(":")
        phase = phases[key]
        own = [of[f] for f in r.fixtures if f in of]
        stage = Counter(stage_of(m.round) for m in own if phase.covers(m.round)).most_common(1)[0][0]
        called = phase.stage_called or stage
        members = {int(x["team"]) for x in r.rows}
        label = (_group_name(phase, members) if number else None) or called
        zones = zones_of(r, with_places=with_places)
        sides = splits_of(own) if plain else {}
        rows: list[TableRow] = []
        for rank, x in enumerate(r.rows, start=1):  # clubs still level are numbered one after the other, as the provider and the leagues do
            club, row = int(x["team"]), teams[int(x["team"])]
            zone, place = zones.get(club, (None, None))
            split = sides.get(club, {})
            rows.append(TableRow(
                rank=rank, team_id=int(row["id"]), team=str(row["name"]), team_logo=row["logo_url"], played=int(x["played"]),
                wins=int(x["wins"]), draws=int(x["draws"]), losses=int(x["losses"]), goals_for=int(x["goals_for"]),
                goals_against=int(x["goals_against"]), goals_diff=int(x["goal_difference"]), points=int(x["points"]), form=None, group=None,
                zone=zone, place=place, home=split.get("home"), away=split.get("away")))
        table = StandingsTable(
            key=r.key, label=label, stage=called, stages=[called], phase=phase_of(called), kind="group" if number else "full", method="label",
            agreement=f"{len(rows)}/{len(rows)}", note=r.note or "", is_current=False, rows=rows, zones_reviewed=True)
        out.append((list(phases).index(key), label if label != called else f"~{int(number or 0):03}", Own(stage, table)))
    return [t for _order, _name, t in sorted(out, key=lambda x: (x[0], x[1]))]


def of_season(conn: Conn, competition_id: int, league: int | None, *, season: int | None, given: Sequence[int]) -> Computed | None:
    """The season's own tables when the provider gives none of it (``given``: the seasons it does): the season asked, else the newest played.
    None when the season has the provider's table, no rulebook or no ranked phase begun."""
    if league is None:
        return None
    chosen = fetch_one(conn, SEASON_SQL, {"c": competition_id, "season": season})
    if chosen is None or int(chosen["season"]) in given:
        return None
    cs_id, played = int(chosen["id"]), int(chosen["season"])
    answer = rl.rules_for(league, played)
    if not isinstance(answer, rl.Coded) or all(p.ranking is None for _t, p in answer.rules.phases()):
        return None
    matches = [st.Match(season=played, fixture=int(r["fixture"]), round=r["round"], status=str(r["status_short"]), home=int(r["home"]),
                        away=int(r["away"]), home_goals=_int(r["goals_home"]), away_goals=_int(r["goals_away"]), pen_home=_int(r["pen_home"]),
                        pen_away=_int(r["pen_away"])) for r in fetch_all(conn, MATCHES_SQL, {"cs": cs_id})]
    clubs = sorted({t for m in matches for t in (m.home, m.away)})
    teams = {int(r["provider_team_id"]): r for r in fetch_all(conn, TEAMS_SQL, {"ids": clubs})}
    try:
        found = tables(answer.rules, played, matches, teams, decisions=st.load_decisions(league), with_places=ctx.places_mode() == "on")
    except (KeyError, ValueError, IndexError) as exc:  # a page without its table, never a page that does not open
        log.warning("computed_standings_failed", league=league, season=played, error=f"{exc.__class__.__name__}: {exc}"[:200])
        return None
    return Computed(cs_id, played, tuple(found)) if found else None
