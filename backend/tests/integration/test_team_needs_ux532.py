"""«Qué le sirve» (UX-532) against the migrated database: the table of a club's next match, up to date, and what each result does to its place.

* The points are the table's, with the matches that ended after it was read; a table that cannot be brought up to date says nothing.
* The round is the one of the club's match: one put off from another round and played these days counts, one of this round put off for weeks does
  not, and nothing after the club plays again.
* A cup's match, a match in more than eight days and the first matches of a season say nothing.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.api.contracts.team_needs import NeedsReach, TeamNeeds
from fbi.api.services import team_needs as svc
from fbi.core.clock import FrozenClock, SystemClock, set_clock
from tests.integration.conftest import Seed
from tests.integration.helpers import scalar

pytestmark = pytest.mark.integration

AT = datetime(2026, 12, 26, 15, 0, tzinfo=UTC)
HOUR, DAY = timedelta(hours=1), timedelta(days=1)
CLUBS = ("Lider", "Segundo", "Tercero", "Cuarto", "Quinto", "Sexto", "Septimo", "Octavo")
POINTS = (17, 15, 14, 13, 9, 7, 5, 2)
"""After six rounds: the points of each club."""


class World:
    def __init__(self, conn: psycopg.Connection[Any]) -> None:
        self.conn, self.n = conn, 0
        self.cs = self.season(7_732_001, "Liga de Prueba", "league")
        self.team = {name: int(scalar(conn.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (%s, %s) RETURNING id",
                                                   (7_732_100 + i, name)))) for i, name in enumerate(CLUBS)}
        self.name = {v: k for k, v in self.team.items()}

    def season(self, provider: int, name: str, kind: str) -> int:
        cid = scalar(self.conn.execute(
            "INSERT INTO core.competitions (provider_league_id, name, country, type, entity_scope, competition_type, is_tracked) "
            "VALUES (%s, %s, 'Colombia', %s, 'club', %s, true) RETURNING id",
            (provider, name, kind, {"league": "domestic_league", "cup": "domestic_cup"}[kind])))
        return int(scalar(self.conn.execute(
            "INSERT INTO core.competition_seasons (competition_id, season, is_current) VALUES (%s, 2026, true) RETURNING id", (cid,))))

    def match(self, home: str, away: str, at: datetime, label: str | None, score: tuple[int, int] | None = None, *, cs: int | None = None,
              group: str | None = None) -> int:
        self.n += 1
        fid = int(scalar(self.conn.execute(
            "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, status_group, "
            "status_short, round) VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
            (7_732_500 + self.n, cs or self.cs, self.team[home], self.team[away], at, group or ("finished" if score else "scheduled"),
             "FT" if score else "NS", label))))
        if score:
            self.conn.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away) VALUES (%s, %s, %s)", (fid, *score))
        return fid

    def played(self, rounds: int, last: datetime) -> None:
        """Rounds already played, a week apart: who plays whom does not matter, how many matches each club has does."""
        for r in range(rounds):
            turned = [CLUBS[0], *(CLUBS[1:][(i + r) % 7] for i in range(7))]
            for i in range(4):
                self.match(turned[i], turned[7 - i], last - 7 * DAY * (rounds - 1 - r), f"Regular Season - {r + 1}", (1, 1))

    def table(self, at: datetime, points: tuple[int, ...] = POINTS, played: int = 6, marks: dict[int, str] | None = None) -> None:
        for i, (name, pts) in enumerate(zip(CLUBS, points, strict=True), start=1):
            self.conn.execute(
                "INSERT INTO core.standings (competition_season_id, team_id, snapshot_at, rank, points, played, wins, draws, losses, goals_for, "
                "goals_against, goals_diff, description) VALUES (%s, %s, %s, %s, %s, %s, 0, 0, 0, 0, 0, %s, %s)",
                (self.cs, self.team[name], at, i, pts, played, 10 - i, (marks or {}).get(i)))

    def needs(self, name: str) -> TeamNeeds | None:
        return svc._build(self.conn, self.next_of(name), [self.team[name]]).get(self.team[name])

    def next_of(self, name: str) -> int:
        return int(scalar(self.conn.execute(
            "SELECT id FROM core.fixtures WHERE %s IN (home_team_id, away_team_id) AND status_group IN ('scheduled', 'live') ORDER BY kickoff_at LIMIT 1",
            (self.team[name],))))

    def wishes(self, r: NeedsReach) -> dict[int, list[str]]:
        return {w.fixture_id: list(w.results) for w in r.wishes}


@pytest.fixture()
def world(db: psycopg.Connection[Any], seed: Seed) -> Any:
    set_clock(FrozenClock(AT))
    yield World(db)
    set_clock(SystemClock())


def _seventh(world: World) -> dict[str, int]:
    """The round to come: today and tomorrow."""
    return {"mine": world.match("Segundo", "Octavo", AT + 3 * HOUR, "Regular Season - 7"),
            "first": world.match("Quinto", "Lider", AT + 5 * HOUR, "Regular Season - 7"),
            "third": world.match("Sexto", "Tercero", AT + DAY, "Regular Season - 7"),
            "fourth": world.match("Cuarto", "Septimo", AT + DAY + 2 * HOUR, "Regular Season - 7")}


def test_a_club_reads_where_each_result_leaves_it(world: World) -> None:
    world.played(6, AT - 6 * DAY)
    world.table(AT - 5 * DAY, marks={1: "Promotion - Champions League", 8: "Relegation"})
    g = _seventh(world)
    told = world.needs("Segundo")
    assert told is not None
    assert (told.team.name, told.rank, told.match.fixture_id, told.competition.name) == ("Segundo", 2, g["mine"], "Liga de Prueba")
    assert [(r.team, r.points, r.rank) for r in told.rows][:3] == [("Lider", 17, 1), ("Segundo", 15, 2), ("Tercero", 14, 3)]
    # 18: first unless the leader wins or draws (17 + 1 is level)
    assert (told.win.points, told.win.best, told.win.worst, world.wishes(told.win), told.win.level) == (18, 1, 2, {g["first"]: ["home"]}, [])
    # 16: Tercero with a win and Cuarto with a win or a draw... Cuarto draws: 14
    assert (told.draw.best, told.draw.worst, world.wishes(told.draw)) == (2, 4, {g["third"]: ["home", "draw"], g["fourth"]: ["draw", "away"]})
    assert (told.loss.best, told.loss.worst) == (2, 4)
    assert [m.fixture_id for m in told.others] == [g["first"], g["third"], g["fourth"]]
    assert told.others[0].away.name == "Lider"


def test_the_table_is_brought_up_to_date_with_the_matches_that_ended(world: World) -> None:
    world.played(6, AT - 6 * DAY)
    world.table(AT - 5 * DAY)
    g = _seventh(world)
    ended = world.match("Lider", "Sexto", AT - 3 * HOUR, "Regular Season - 8", (0, 2))  # after the table was read
    told = world.needs("Segundo")
    assert told is not None and ended not in {m.fixture_id for m in told.others}
    assert [(r.team, r.points, r.played) for r in told.rows if r.team in ("Lider", "Sexto")] == [("Lider", 17, 7), ("Sexto", 10, 7)]
    assert [r.team for r in told.rows][4:6] == ["Sexto", "Quinto"]  # it has passed the fifth: the rows are in their order of now
    assert g["first"] in world.wishes(told.win)


def test_a_table_that_cannot_be_brought_up_to_date_says_nothing(world: World) -> None:
    world.played(6, AT - 6 * DAY)
    world.table(AT - 27 * DAY, played=3)  # three matches behind
    _seventh(world)
    assert world.needs("Segundo") is None


def test_the_round_is_the_one_of_its_match(world: World) -> None:
    world.played(6, AT - 6 * DAY)
    world.table(AT - 5 * DAY)
    mine = world.match("Segundo", "Octavo", AT + 3 * HOUR, "Regular Season - 7")
    off = world.match("Quinto", "Lider", AT + 40 * DAY, "Regular Season - 7")  # put off for weeks
    caught = world.match("Tercero", "Septimo", AT + 4 * HOUR, "Regular Season - 3")  # one put off, played today
    last = world.match("Cuarto", "Sexto", AT + DAY, "Regular Season - 7")
    later = world.match("Lider", "Octavo", AT + 7 * DAY, "Regular Season - 8")
    told = world.needs("Segundo")
    assert told is not None and told.match.fixture_id == mine
    named = {m.fixture_id for m in told.others}
    assert caught in named and last in named and off not in named and later not in named


def test_two_groups_under_one_name_are_told_apart(world: World) -> None:
    """The cuadrangulares: places 1 to 4 twice in one table, and each club reads its own group."""
    a, b, label = CLUBS[:4], CLUBS[4:], "Clausura - Quadrangular - {}"
    for i, (group, day) in enumerate(((a, 0), (b, 1))):
        world.match(group[0], group[3], AT - 7 * DAY + i * HOUR, label.format(1), (1, 0))
        world.match(group[1], group[2], AT - 7 * DAY + i * HOUR, label.format(1), (1, 1))
        world.match(group[2], group[0], AT + (3 + day) * HOUR, label.format(2))
        world.match(group[3], group[1], AT + (5 + day) * HOUR, label.format(2))
    for group in (a, b):
        for i, (name, pts) in enumerate(zip(group, (3, 1, 1, 0), strict=True), start=1):
            world.conn.execute(
                'INSERT INTO core.standings (competition_season_id, team_id, snapshot_at, rank, points, played, wins, draws, losses, goals_for, '
                'goals_against, goals_diff, "group") VALUES (%s, %s, %s, %s, %s, 1, 0, 0, 0, 0, 0, 0, %s)',
                (world.cs, world.team[name], AT - 6 * DAY, i, pts, "Clausura - Quadrangular"))
    told = world.needs("Quinto")
    assert told is not None and [r.team for r in told.rows] == list(b) and told.rank == 1
    assert (told.win.points, told.win.best, told.win.worst, told.win.wishes) == (6, 1, 1, [])
    assert {m.home.name for m in told.others} <= set(b)


def test_nothing_is_said_before_it_means_something(world: World) -> None:
    world.played(3, AT - 6 * DAY)
    world.table(AT - 5 * DAY, points=(7, 6, 5, 4, 3, 2, 1, 0), played=3)
    _seventh(world)
    assert world.needs("Segundo") is None  # three matches played
    assert svc.of_team.__wrapped__(world.conn, world.team["Segundo"]).data is None  # type: ignore[attr-defined]


def test_the_next_match_with_a_table_is_the_one_told(world: World) -> None:
    world.played(6, AT - 6 * DAY)
    world.table(AT - 5 * DAY)
    cup = world.season(7_732_002, "Copa de Prueba", "cup")
    world.match("Segundo", "Cuarto", AT + HOUR, "Quarter-finals", cs=cup)
    g = _seventh(world)
    told = svc.of_team.__wrapped__(world.conn, world.team["Segundo"]).data  # type: ignore[attr-defined]
    assert told is not None and told.match.fixture_id == g["mine"]
    both = svc.of_match.__wrapped__(world.conn, g["mine"]).data  # type: ignore[attr-defined]
    assert both.home is not None and both.away is not None and both.away.team.name == "Octavo" and both.away.win.best <= 7
    none = svc.of_match.__wrapped__(world.conn, world.next_of("Cuarto")).data  # type: ignore[attr-defined]
    assert none.home is None and none.away is None  # the cup's
