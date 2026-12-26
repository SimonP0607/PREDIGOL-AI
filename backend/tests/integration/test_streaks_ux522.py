"""Rachas (UX-522) against the migrated database: who is on the page, with what, and what is not counted.

* A team with a match in the next seven days and a run; the friendlies, the matches decided off the pitch and the extra time change nothing.
* Its league is the one it plays most in, and the frequency told is that league's; a team without one is told none.
* The windows are cut in the reader's time zone; a run that ended is told for a day and a half.
* A run opened: its matches and the one before; a match: what its two teams arrived with, up to that match.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.api.problem import ApiError
from fbi.api.services import streaks as svc
from fbi.core.clock import FrozenClock, SystemClock, set_clock
from tests.integration.conftest import Seed
from tests.integration.helpers import scalar

pytestmark = pytest.mark.integration

AT = datetime(2026, 11, 7, 15, 0, tzinfo=UTC)
"""Saturday, 10:00 in Bogotá."""
BOGOTA = "America/Bogota"


class World:
    def __init__(self, conn: psycopg.Connection[Any]) -> None:
        self.conn, self.n, self.teams = conn, 0, {}  # type: ignore[var-annotated]
        self.league = self.competition(7_722_001, "Liga de Rachas", "league")
        self.cup = self.competition(7_722_002, "Copa de Rachas", "cup")
        self.friendly = self.competition(667, "Friendlies Clubs", "cup")

    def competition(self, provider: int, name: str, kind: str) -> int:
        cid = scalar(self.conn.execute(
            "INSERT INTO core.competitions (provider_league_id, name, country, type, entity_scope, competition_type, is_tracked) "
            "VALUES (%s, %s, 'Colombia', %s, 'club', %s, true) RETURNING id",
            (provider, name, kind, {"league": "domestic_league", "cup": "domestic_cup"}[kind])))
        return int(scalar(self.conn.execute("INSERT INTO core.competition_seasons (competition_id, season, is_current) VALUES (%s, 2026, true) "
                                            "RETURNING id", (cid,))))

    def team(self, name: str) -> int:
        if name not in self.teams:
            self.teams[name] = int(scalar(self.conn.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (%s, %s) RETURNING id",
                                                            (7_722_100 + len(self.teams), name))))
        return int(self.teams[name])

    def match(self, home: str, away: str, at: datetime, score: str | None = None, *, half: str | None = "0-0", season: int | None = None,
              status: str = "FT", extra: str | None = None, corners: tuple[int, int] | None = None) -> int:
        """A coming match without ``score``; with it, a finished one («2-1» at the end, extra time included)."""
        self.n += 1
        fid = int(scalar(self.conn.execute(
            "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, status_group, "
            "status_short) VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id",
            (7_722_500 + self.n, season or self.league, self.team(home), self.team(away), at, "finished" if score else "scheduled",
             status if score else "NS"))))
        if score:
            gh, ga = (int(x) for x in score.split("-"))
            hh, ha = (int(x) for x in half.split("-")) if half else (None, None)
            eh, ea = (int(x) for x in extra.split("-")) if extra else (None, None)
            self.conn.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, ht_goals_home, ht_goals_away, ft_goals_home, "
                              "ft_goals_away, et_goals_home, et_goals_away) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                              (fid, gh, ga, hh, ha, gh - (eh or 0), ga - (ea or 0), eh, ea))
        return fid

    def history(self, team: str, scores: list[str], *, last: datetime, home: bool = True) -> None:
        """Its last matches, the newest first, each a week before the next, against rivals of their own."""
        for i, score in enumerate(scores):
            rival = f"{team} rival {i}"
            pair, text = ((team, rival), score) if home else ((rival, team), "-".join(reversed(score.split("-"))))
            self.match(*pair, last - timedelta(days=7 * i), text, half=None)


@pytest.fixture()
def world(db: psycopg.Connection[Any], seed: Seed) -> Any:
    set_clock(FrozenClock(AT))
    yield World(db)
    set_clock(SystemClock())


def test_who_is_on_the_page_and_what_is_not_counted(world: World) -> None:
    last = AT - timedelta(days=5)
    world.history("Genk", ["3-1", "2-1", "4-1", "2-2", "1-2", "1-0"], last=last)
    world.match("Genk", "Nobody", last + timedelta(days=1), "0-0", season=world.friendly)  # a friendly
    world.match("Genk", "Nobody", last + timedelta(days=2), "3-0", status="AWD")  # decided off the pitch
    tonight = world.match("Genk", "Westerlo", AT + timedelta(hours=4), season=world.cup)
    world.match("Genk", "Later", AT + timedelta(days=3))
    world.history("Quiet", ["1-0", "0-1", "1-1"], last=last)
    world.match("Quiet", "Other", AT + timedelta(hours=5))
    world.history("Idle", ["3-0", "3-0", "3-0", "3-0"], last=last)  # a run, and no match ahead
    page = svc.work_out(world.conn, AT)
    assert [t.team.name for t in page.teams] == ["Genk"]
    genk = page.teams[0]
    assert (genk.next.fixture_id, genk.next.home, genk.next.rival.name) == (tonight, True, "Westerlo"), "its next match, the first of them"
    assert genk.league_id is not None and page.leagues[genk.league_id].name == "Liga de Rachas", "its league, though it plays the cup tonight"
    assert page.leagues[genk.next.competition_id].name == "Copa de Rachas"
    assert (genk.main.key, genk.main.count, genk.main.last, genk.main.league_rate) == ("btts", 5, "011111", None)
    assert {x.key: x.count for x in genk.more} == {"over_25": 5, "wins": 3}


def test_the_ninety_minutes_count_and_the_away_side_reads_the_score_its_way(world: World) -> None:
    last = AT - timedelta(days=5)
    world.history("Bravo", ["0-1", "1-3", "0-2", "2-2", "0-1"], last=last, home=False)
    world.match("Bravo", "Cup", AT - timedelta(days=2), "2-1", season=world.cup, status="AET", extra="1-0")  # 1-1 at ninety
    world.match("Rival", "Bravo", AT + timedelta(hours=3))
    [t] = svc.work_out(world.conn, AT).teams
    lines = {t.main.key: t.main.count, **{x.key: x.count for x in t.more}}
    assert lines == {"winless": 6}, "a draw at ninety minutes ended the three defeats, and the extra time won nothing"


def test_the_windows_are_the_readers_days(world: World) -> None:
    for i, hours in enumerate((2, 13.5, 20, 50)):  # 12:00 today, 23:30 today, 06:00 tomorrow and the day after, in Bogotá
        name = f"Team {i}"
        world.history(name, ["0-0", "1-0", "2-0", "1-0"], last=AT - timedelta(days=3))
        world.match(name, "Guest", AT + timedelta(hours=hours))
    svc.everything.recompute(world.conn)  # type: ignore[attr-defined]
    got = svc.board(world.conn, window="today", zone=BOGOTA).data
    assert (got.today, got.tomorrow, got.week) == (2, 1, 4) and [t.team.name for t in got.teams] == ["Team 0", "Team 1"]
    assert [t.team.name for t in svc.board(world.conn, window="tomorrow", zone=BOGOTA).data.teams] == ["Team 2"]
    madrid = svc.board(world.conn, window="today", zone="Europe/Madrid").data
    assert (madrid.today, madrid.tomorrow) == (1, 2), "23:30 in Bogotá is already tomorrow in Madrid"
    assert len(svc.board(world.conn, window="week", zone=BOGOTA).data.teams) == 4


def test_a_run_that_ended_is_told_with_the_match_that_ended_it(world: World) -> None:
    world.history("Fallen", ["0-1", "2-1", "3-1", "1-0", "2-1", "0-0"], last=AT - timedelta(hours=20))
    world.history("Older", ["0-1", "2-1", "3-1", "1-0", "2-1"], last=AT - timedelta(hours=40))
    [over] = [e for e in svc.work_out(world.conn, AT).ended if e.team.name in ("Fallen", "Older")]
    assert (over.team.name, over.key, over.count, over.scored, over.conceded) == ("Fallen", "wins", 4, 0, 1)
    assert over.rival.name == "Fallen rival 0"


def test_the_league_says_how_often_it_happens(world: World) -> None:
    for i in range(50):
        world.match(f"A{i}", f"B{i}", AT - timedelta(days=30 + i), "2-1" if i < 30 else "0-0")
    world.history("Genk", ["3-1", "2-1", "4-1", "2-2", "1-2"], last=AT - timedelta(days=5))
    world.match("Genk", "Westerlo", AT + timedelta(hours=4))
    genk = next(t for t in svc.work_out(world.conn, AT).teams if t.team.name == "Genk")
    assert genk.main.key == "wins" and genk.main.league_rate == round(34 / 110, 3), "thirty-four of the 55 matches had a winner"


def test_a_run_opened_and_the_two_teams_of_a_match(world: World) -> None:
    last = AT - timedelta(days=5)
    world.history("Genk", ["3-1", "2-1", "4-1", "2-2", "1-2", "1-0", "3-0"], last=last)
    world.history("Westerlo", ["0-1", "0-2", "0-1", "1-1"], last=last, home=False)
    tonight = world.match("Genk", "Westerlo", AT + timedelta(hours=4))
    got = svc.detail(world.conn, world.team("Genk"), "over_25").data
    assert (got.count, got.open_ended) == (5, False)
    assert [(m.scored, m.conceded, m.happened) for m in got.matches] == [(3, 1, True), (2, 1, True), (4, 1, True), (2, 2, True), (1, 2, True), (1, 0, False)]
    match = svc.of_match(world.conn, tonight).data
    assert {x.key for x in match.home.lines} >= {"over_25"} and {x.key: x.count for x in match.away.lines}["losses"] == 3
    played = scalar(world.conn.execute("SELECT id FROM core.fixtures WHERE home_team_id = %s AND kickoff_at = %s", (world.team("Genk"), last)))
    before = svc.of_match(world.conn, int(played)).data
    assert {x.key: x.count for x in before.home.lines} == {}, "up to the match before it: four with three goals or more were not a run yet"
    with pytest.raises(ApiError):
        svc.of_match(world.conn, 999_999_999)
    with pytest.raises(ApiError):
        svc.detail(world.conn, 999_999_999, "wins")


def test_the_line_of_inicio_prefers_a_team_the_reader_follows(world: World) -> None:
    user = int(scalar(world.conn.execute(
        "INSERT INTO auth.users (email, display_name, password_hash, role) VALUES ('streaks.ux522@example.org', 'R', "
        "'$argon2id$v=19$m=65536,t=3,p=4$cm9sZXM$cm9sZXM', 'USER') RETURNING id")))
    world.history("Long", ["1-0"] * 9, last=AT - timedelta(days=3))
    world.match("Long", "Guest", AT + timedelta(hours=2))
    world.history("Mine", ["1-0"] * 3, last=AT - timedelta(days=3))
    world.match("Mine", "Visitor", AT + timedelta(hours=3))
    svc.everything.recompute(world.conn)  # type: ignore[attr-defined]
    nobody = svc.highlight(world.conn, user_id=user, zone=BOGOTA).data
    assert (nobody.today, nobody.mine) == (2, False) and nobody.team is None, "of a league few follow, nobody is told"
    world.conn.execute("INSERT INTO customer.favorites (user_id, kind, ref_id, team_id) VALUES (%s, 'team', %s, %s)",
                       (user, world.team("Mine"), world.team("Mine")))
    got = svc.highlight(world.conn, user_id=user, zone=BOGOTA).data
    assert got.mine and got.team is not None and got.team.team.name == "Mine"
