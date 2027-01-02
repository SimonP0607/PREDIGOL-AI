"""«Así quedó la fecha» (UX-625, the fourth idea to the owner, with his yes on 31-Dec-2026): what a match day of a league came to, once it
is over. ``GET /competitions/{id}/round-recap``.

* **The match day** is the last one of the season whose matches are decided: none in play, none still to be played in its days. One put off to
  another week is not waited for, as nobody waits for it before looking at the table; it is counted in ``moved``. Only rounds with a number
  («Regular Season - 17», «Clausura - 11»): a knock-out round is told by its ties. Nothing once ``SHOWN`` days have passed since it ended.
* **What was said and what happened**: its matches as every list gives them, with the forecast each had (``match_list.forecasts_of``). No
  figure is worked out here: whether it came true is the page's to say, with the rule it has for the day's forecasts (UX-617).
* **Who went up and who went down**: the table of its stage with the match day's results and without them, both by the season's regulation
  (``computed_standings.tables``) and both without what was played after it. Without a regulation on file nothing is said, and nothing either
  when the table the page shows counts the same matches and has another order (``agrees``): two tabs of a page never say two things.
* **The best eleven**: by the stored rating of each match, among who played ``MINUTES`` or more, in the shape of ``SHAPES`` whose ratings add up
  the most. Nothing while less than ``RATED`` of its matches have their ratings.

Kept 300 s per competition. Reads only; writes nothing; asks nobody outside. Never a forecast.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from statistics import median_low
from typing import Any, Final

import structlog

from fbi.api.cache import STALE_LONG, shared
from fbi.api.contracts.center import StandingsTable
from fbi.api.contracts.common import TeamRef
from fbi.api.contracts.matches import ListForecast
from fbi.api.contracts.player_leaders import LeadersCompetition
from fbi.api.contracts.round_recap import (
    RecapEleven,
    RecapLead,
    RecapMatch,
    RecapMove,
    RecapNext,
    RecapPlayer,
    RoundRecapOut,
)
from fbi.api.envelope import Envelope, ok
from fbi.api.repositories import Conn, fetch_all, fetch_one
from fbi.api.repositories import fixtures as repo
from fbi.api.services import center, computed_standings, match_list, matches
from fbi.api.services.season_players import position_of
from fbi.api.switches import profiles_on
from fbi.competitions import rules as rl
from fbi.competitions import season_tables as st
from fbi.competitions.phases import stage_of
from fbi.competitions.stages import match_day_of

log = structlog.get_logger(__name__)

VERSION: Final = "round-recap-v1"
CACHE_SECONDS: Final = 300
SPREAD: Final = timedelta(days=5)
"""A match day's own days: those around the middle one of its matches. One further away was brought forward or put off."""
SHOWN: Final = timedelta(days=30)
LEAST: Final = 3
MOST_OF_IT: Final = 0.6
"""A match day with less than this share of its matches decided did not take place: a storm, a strike, a cup in between."""
MINUTES: Final = 60
RATED: Final = 0.8
SHAPES: Final = ((4, 3, 3), (4, 4, 2), (3, 4, 3), (3, 5, 2), (4, 5, 1), (5, 3, 2))
LINES: Final = ("Defender", "Midfielder", "Attacker")

SEASON_SQL: Final = """
SELECT cs.id, cs.season, c.id AS competition_id, c.name, c.country, c.type, c.provider_league_id AS league
  FROM core.competition_seasons cs JOIN core.competitions c ON c.id = cs.competition_id
 WHERE cs.competition_id = %(c)s
   AND EXISTS (SELECT 1 FROM core.fixtures f WHERE f.competition_season_id = cs.id AND f.status_group = 'finished')
 ORDER BY cs.season DESC LIMIT 1
"""
MATCHES_SQL: Final = """
SELECT f.id, f.provider_fixture_id AS fixture, f.round, f.kickoff_at, f.status_short, f.status_group,
       th.provider_team_id AS home, ta.provider_team_id AS away, r.goals_home, r.goals_away, r.pen_home, r.pen_away
  FROM core.fixtures f
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
  LEFT JOIN core.fixture_results r ON r.fixture_id = f.id
 WHERE f.competition_season_id = %(cs)s
 ORDER BY f.kickoff_at, f.id
"""
RATED_SQL: Final = """
SELECT p.id AS player_id, p.name, p.photo_url, p.position, ps.minutes, ps.rating::float AS rating, ps.goals, ps.assists, ps.fixture_id,
       t.id AS team_id, t.name AS team_name, t.provider_team_id, t.logo_url
  FROM core.fixture_player_stats_sided ps
  JOIN core.players p ON p.provider_player_id = ps.provider_player_id
  JOIN core.fixtures f ON f.id = ps.fixture_id
  JOIN core.teams t ON t.id = CASE ps.team_side WHEN 'home' THEN f.home_team_id ELSE f.away_team_id END
 WHERE ps.fixture_id = ANY(%(fixtures)s) AND ps.source = 'api-football' AND ps.minutes > 0 AND ps.rating > 0
 ORDER BY ps.rating DESC, COALESCE(ps.goals, 0) DESC, COALESCE(ps.assists, 0) DESC, ps.minutes DESC, p.name, p.id
"""


@dataclass(frozen=True, slots=True)
class MatchDay:
    """A match day that is over: its label, its decided matches in order and how many of it are still to come."""

    label: str
    number: int
    played: tuple[Mapping[str, Any], ...]
    moved: int

    @property
    def last_at(self) -> datetime:
        at: datetime = max(r["kickoff_at"] for r in self.played)
        return at


def _now() -> datetime:
    return datetime.now(UTC)


def _decided(r: Mapping[str, Any]) -> bool:
    return r["status_group"] == "finished" and r["goals_home"] is not None and r["goals_away"] is not None


def over(rows: Sequence[Mapping[str, Any]]) -> MatchDay | None:
    """One round's matches as a match day that is over, or None: it has no number, some of it is still being played, or most of it was not."""
    label = rows[0]["round"] if rows else None
    number = match_day_of(label)
    if label is None or number is None:
        return None
    middle = median_low([r["kickoff_at"] for r in rows])
    own = [r for r in rows if abs(r["kickoff_at"] - middle) <= SPREAD]
    if any(not _decided(r) and r["status_group"] not in ("postponed", "cancelled") for r in own):
        return None
    # one brought forward counts with it: it is a result of the match day like the others
    played = tuple(r for r in rows if _decided(r) and r["kickoff_at"] <= middle + SPREAD)
    if len(played) < LEAST or len(played) < MOST_OF_IT * len(rows):
        return None
    return MatchDay(label=label, number=number, played=played, moved=len(rows) - len(played))


def last_over(rows: Sequence[Mapping[str, Any]], *, at: datetime) -> MatchDay | None:
    """The last match day of a season that is over, while it is still worth telling."""
    rounds: dict[str | None, list[Mapping[str, Any]]] = {}
    for r in rows:
        rounds.setdefault(r["round"], []).append(r)
    done = [d for d in (over(own) for own in rounds.values()) if d is not None]
    last = max(done, key=lambda d: (d.last_at, d.number), default=None)
    return last if last is not None and at - last.last_at <= SHOWN else None


def coming(rows: Sequence[Mapping[str, Any]], told: MatchDay, *, at: datetime) -> RecapNext | None:
    """The match day that comes: the one of the first match still to be played, the ones put off aside."""
    left = [r for r in rows if r["status_group"] == "scheduled" and r["kickoff_at"] > at and r["round"] not in (None, told.label)]
    first = next((r for r in left if (match_day_of(r["round"]) or 0) > told.number or stage_of(r["round"]) != stage_of(told.label)), None)
    if first is None:
        return None
    return RecapNext(round=first["round"], matchday=match_day_of(first["round"]), first_at=first["kickoff_at"],
                     matches=sum(1 for r in left if r["round"] == first["round"]))


def _as_match(r: Mapping[str, Any], season: int, *, counted: bool) -> st.Match:
    def score(v: Any) -> int | None:
        return int(v) if counted and v is not None else None

    return st.Match(season=season, fixture=int(r["fixture"]), round=r["round"], status=str(r["status_short"]) if counted else "NS",
                    home=int(r["home"]), away=int(r["away"]), home_goals=score(r["goals_home"]), away_goals=score(r["goals_away"]),
                    pen_home=score(r["pen_home"]), pen_away=score(r["pen_away"]))


def _team(row: Mapping[str, Any]) -> TeamRef:
    return TeamRef(id=int(row["id"]), name=str(row["name"]), provider_team_id=int(row["provider_team_id"]), logo_url=row["logo_url"])


def recap_match(row: Mapping[str, Any], at: datetime, forecast: ListForecast | None) -> RecapMatch:
    """A decided match as it is told: its result and the forecast it had."""
    m = matches.summary(dict(row), at, forecast=forecast)
    assert m.score is not None  # only decided ones are told
    return RecapMatch(id=m.id, kickoff_at=m.kickoff_at, home=m.home, away=m.away, score=m.score, forecast=m.forecast)


def agrees(shown: Sequence[StandingsTable], mine: Sequence[StandingsTable], stage: str) -> bool:
    """Whether the tables of the page say of the stage what these say. One that counts other matches - the provider's is some hours behind, or the
    next match day has begun - says nothing against them."""
    on_page = {r.team_id: r for t in shown if t.stage == stage and t.kind in ("full", "group") for r in t.rows}
    rows = [r for t in mine for r in t.rows]
    if any(r.team_id not in on_page or on_page[r.team_id].played != r.played for r in rows):
        return True
    return all(on_page[r.team_id].rank == r.rank and on_page[r.team_id].points == r.points for r in rows)


def table_of(conn: Conn, season: Mapping[str, Any], rows: Sequence[Mapping[str, Any]], told: MatchDay) -> tuple[list[RecapMove], RecapLead | None] | None:
    """Who went up, who went down and who leads: the stage's table with the match day and without it, and nothing of what came after."""
    if season["league"] is None:
        return None
    answer = rl.rules_for(int(season["league"]), int(season["season"]))
    if not isinstance(answer, rl.Coded):
        return None
    year, own, until = int(season["season"]), {int(r["id"]) for r in told.played}, told.last_at
    clubs = sorted({int(t) for r in rows for t in (r["home"], r["away"])})
    teams = {int(t["provider_team_id"]): t for t in fetch_all(conn, computed_standings.TEAMS_SQL, {"ids": clubs})}
    decisions = st.load_decisions(int(season["league"]))

    def tables(*, with_it: bool) -> list[computed_standings.Own]:
        seen = [_as_match(r, year, counted=with_it if int(r["id"]) in own else r["kickoff_at"] <= until) for r in rows]
        return computed_standings.tables(answer.rules, year, seen, teams, decisions=decisions)

    try:
        after = [t.table for t in tables(with_it=True) if t.stage == stage_of(told.label)]
        before = [t.table for t in tables(with_it=False) if t.stage == stage_of(told.label)]
    except (KeyError, ValueError, IndexError) as exc:  # the rest of the match day is told all the same
        log.warning("round_recap_table_failed", league=season["league"], season=year, error=f"{exc.__class__.__name__}: {exc}"[:200])
        return None
    shown = center.competition_table(conn, int(season["competition_id"]), season=year).data
    if shown is not None and not agrees(shown.tables, after, stage_of(told.label)):
        log.warning("round_recap_table_differs", league=season["league"], season=year, round=told.label)
        return None
    was = {r.team_id: r.rank for t in before for r in t.rows}
    by_id = {int(t["id"]): t for t in teams.values()}
    moves = [RecapMove(team=_team(by_id[r.team_id]), before=was[r.team_id], after=r.rank)
             for t in after for r in t.rows if was.get(r.team_id, r.rank) != r.rank]
    moves.sort(key=lambda m: (-abs(m.before - m.after), m.after))
    if len(after) != 1 or len(before) != 1 or len(after[0].rows) < 2:
        return moves, None
    now, then = after[0].rows, before[0].rows
    stage_over = all((_decided(r) and r["kickoff_at"] <= until) or r["status_group"] == "cancelled"
                     for r in rows if stage_of(r["round"]) == stage_of(told.label))
    lead = RecapLead(
        leader=_team(by_id[now[0].team_id]), points=now[0].points, second=_team(by_id[now[1].team_id]), gap=now[0].points - now[1].points,
        before=_team(by_id[then[0].team_id]), gap_before=then[0].points - then[1].points, stage_over=stage_over,
        champion=stage_over and now[0].zone == "title")
    return moves, lead


def best_eleven(rows: Sequence[Mapping[str, Any]], played: int) -> RecapEleven | None:
    """The shape of ``SHAPES`` whose eleven best rated add up the most; the first of two equal ones. ``rows``: the rated players, in order. Pure."""
    if len({int(r["fixture_id"]) for r in rows}) < RATED * played:
        return None
    of: dict[str, list[Mapping[str, Any]]] = {}
    for r in rows:
        position = position_of(r["position"])
        if position is not None and int(r["minutes"]) >= MINUTES:
            of.setdefault(position, []).append(r)
    keepers = of.get("Goalkeeper", [])
    shapes = [s for s in SHAPES if keepers and all(len(of.get(line, [])) >= n for line, n in zip(LINES, s, strict=True))]
    if not shapes:
        return None

    def chosen(shape: tuple[int, int, int]) -> list[tuple[str, Mapping[str, Any]]]:
        return [("Goalkeeper", keepers[0]), *((line, r) for line, n in zip(LINES, shape, strict=True) for r in of[line][:n])]

    best = max(shapes, key=lambda s: round(sum(float(r["rating"]) for _p, r in chosen(s)), 2))
    return RecapEleven(formation="-".join(map(str, best)), players=[RecapPlayer(
        player_id=int(r["player_id"]), name=str(r["name"]), photo_url=r["photo_url"], position=position,  # type: ignore[arg-type]
        team=TeamRef(id=int(r["team_id"]), name=str(r["team_name"]), provider_team_id=int(r["provider_team_id"]), logo_url=r["logo_url"]),
        rating=round(float(r["rating"]), 2), minutes=int(r["minutes"]), goals=r["goals"], assists=r["assists"], fixture_id=int(r["fixture_id"]))
        for position, r in chosen(best)])


@shared(CACHE_SECONDS, stale=STALE_LONG)
def recap(conn: Conn, competition_id: int) -> RoundRecapOut | None:
    season = fetch_one(conn, SEASON_SQL, {"c": competition_id})
    if season is None or season["type"] == "friendly":
        return None
    at = _now()
    rows = fetch_all(conn, MATCHES_SQL, {"cs": int(season["id"])})
    told = last_over(rows, at=at)
    if told is None:
        return None
    ids = [int(r["id"]) for r in told.played]
    listed, _total = repo.list_fixtures(conn, repo.FixtureFilter(fixture_ids=ids), limit=len(ids), offset=0, order="asc")
    forecasts = match_list.forecasts_of(conn, ids, at)
    table = table_of(conn, season, rows, told)
    return RoundRecapOut(
        version=VERSION,
        competition=LeadersCompetition(id=int(season["competition_id"]), name=str(season["name"]), country=season["country"]),
        season=int(season["season"]), round=told.label, matchday=told.number, first_at=told.played[0]["kickoff_at"], last_at=told.last_at,
        matches=[recap_match(r, at, forecasts.get(int(r["id"]))) for r in listed], moved=told.moved,
        moves=None if table is None else table[0], lead=None if table is None else table[1],
        eleven=best_eleven(fetch_all(conn, RATED_SQL, {"fixtures": ids}), len(ids)) if profiles_on() else None,
        next=coming(rows, told, at=at))


def public(conn: Conn, competition_id: int) -> Envelope[RoundRecapOut | None]:
    return ok(recap(conn, competition_id))
