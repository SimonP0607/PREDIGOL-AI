"""IA-347 and IA-348 in the packet: «settled» only on a calendar known to be whole, a postponed match still to be played, and the
side's own group in a table that holds two under one name.

Read on 11-dic-2026: the UAE's Division 1 had 16 of its 30 rounds loaded and its 15th read «settled» in December; 65 matches of sixty
days stood postponed and were not counted as left; Colombia's quadrangulars were one table of eight with every rank twice."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.ai.packet import PacketBuilder
from tests.integration.conftest import Seed
from tests.integration.helpers import scalar
from tests.integration.test_competition_phases_db import rr

pytestmark = pytest.mark.integration

START = datetime(2026, 8, 1, 20, tzinfo=UTC)
WEEK = timedelta(days=7)
TITLE = "Promotion - Champions League (Group Stage: )"
DOWN = "Relegation - Segunda"
FINAL = "Promotion - Liga (Clausura - Play Offs: Final)"


class League:
    """A competition with this season and, when asked, the one before; its sides, its matches by round and one snapshot of a table."""

    def __init__(self, db: psycopg.Connection[Any], league: int, sides: int) -> None:
        self.db, self.fx = db, league * 1000
        with db.cursor() as cur:
            cur.execute("INSERT INTO core.competitions (provider_league_id, name, type, entity_scope, competition_type) "
                        "VALUES (%s, 'Liga', 'league', 'club', 'domestic_league') RETURNING id", (league,))
            self.comp = scalar(cur)
            cur.execute("INSERT INTO core.competition_seasons (competition_id, season, is_current) VALUES (%s, 2026, true) "
                        "RETURNING id", (self.comp,))
            self.cs = scalar(cur)
            self.team: dict[int, int] = {}
            for n in range(1, sides + 1):
                cur.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (%s, %s) RETURNING id", (league * 100 + n, f"Side {league}-{n}"))
                self.team[n] = scalar(cur)

    def match(self, season: int, label: str, home: int, away: int, ko: datetime, state: str = "finished") -> int:
        self.fx += 1
        short = {"finished": "FT", "scheduled": "NS", "postponed": "PST", "cancelled": "CANC"}[state]
        with self.db.cursor() as cur:
            cur.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, "
                        "kickoff_at, round, status_short, status_group) VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
                        (self.fx, season, self.team[home], self.team[away], ko, label, short, state))
            fid = scalar(cur)
            if state == "finished":
                cur.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, settled_at) VALUES (%s, 1, 0, %s)",
                            (fid, ko + timedelta(hours=2)))
        return int(fid)

    def rounds(self, season: int, stage: str, pairs: list[list[tuple[int, int]]], start: datetime, played: int) -> dict[int, list[int]]:
        """The rounds of ``stage`` from ``start``, the first ``played`` of them played: round -> its matches."""
        return {r: [self.match(season, f"{stage} - {r}", h, a, start + (r - 1) * WEEK, "finished" if r <= played else "scheduled")
                    for h, a in games] for r, games in enumerate(pairs, 1)}

    def before(self, stage: str, pairs: list[list[tuple[int, int]]]) -> None:
        """The season before, with these rounds of ``stage``, all played."""
        with self.db.cursor() as cur:
            cur.execute("INSERT INTO core.competition_seasons (competition_id, season, is_current) VALUES (%s, 2025, false) RETURNING id",
                        (self.comp,))
            self.rounds(int(scalar(cur)), stage, pairs, START - 52 * WEEK, len(pairs))

    def table(self, at: datetime, group: str, rows: list[tuple[int, int, int, int, str | None]]) -> None:
        """One snapshot of ``group``: (side, rank, points, played, description)."""
        with self.db.cursor() as cur:
            for n, rank, points, played, words in rows:
                cur.execute('INSERT INTO core.standings (competition_season_id, team_id, snapshot_at, rank, points, played, wins, draws, '
                            'losses, goals_for, goals_against, "group", description, home_played, home_wins, home_draws, home_losses, '
                            "home_goals_for, home_goals_against) VALUES (%s, %s, %s, %s, %s, %s, 0, 0, 0, 0, 0, %s, %s, 0, 0, 0, 0, 0, 0)",
                            (self.cs, self.team[n], at, rank, points, played, group, words))


def double(sides: list[int]) -> list[list[tuple[int, int]]]:
    """Every side against every other, home and away."""
    once = rr(sides)
    return [*once, *[[(a, h) for h, a in games] for games in once]]


def stakes(db: psycopg.Connection[Any], fixture: int, ko: datetime) -> dict[str, Any]:
    got = PacketBuilder(db).build(fixture, at=ko - timedelta(hours=3))
    assert got is not None
    return dict(got.content["stakes"])


def last_round(db: psycopg.Connection[Any], league: int, *, loaded: int = 10, season_before: bool = True,
               points: tuple[int, ...] = (22, 19, 14, 12, 11, 5)) -> tuple[League, dict[int, dict[str, Any]], datetime]:
    """Six sides, ``loaded`` rounds of the ten of their season in the calendar and all but the last of them played. Returns the
    stakes of every side, by its rank, as the packets of the last loaded round read them."""
    lg = League(db, league, 6)
    pairs = double(list(lg.team))
    if season_before:
        lg.before("Regular Season", pairs)
    games = lg.rounds(lg.cs, "Regular Season", pairs[:loaded], START, loaded - 1)
    ko = START + (loaded - 1) * WEEK
    words = {1: TITLE, 6: DOWN}
    lg.table(ko - timedelta(days=2), "Regular Season", [(n, n, points[n - 1], loaded - 1, words.get(n)) for n in lg.team])
    by_rank: dict[int, dict[str, Any]] = {}
    side_of = {team: n for n, team in lg.team.items()}
    for fid in games[loaded]:
        home, away = db.execute("SELECT home_team_id, away_team_id FROM core.fixtures WHERE id = %s", (fid,)).fetchone() or (0, 0)
        got = stakes(db, fid, ko)
        by_rank[side_of[home]], by_rank[side_of[away]] = got["home"], got["away"]
    return lg, by_rank, ko


def test_on_a_whole_calendar_a_side_is_settled_only_when_nothing_can_change(db: psycopg.Connection[Any], seed: Seed) -> None:
    _lg, st, _ko = last_round(db, 99961)
    assert {rank: s["remaining"] for rank, s in st.items()} == dict.fromkeys(range(1, 7), 1)
    assert st[6]["pressure"] == "settled" and st[6]["settled"] is True, "six from safety with three to play for: down"
    assert st[1]["pressure"] == "title" and st[1]["settled"] is False, "the second, three behind, can still reach the leader's points"
    assert st[2]["settled"] is False, "three from the leader with three to play for"
    assert st[3]["pressure"] == "settled", "eight from the first place and nine above the last: nothing can change"
    assert st[5]["settled"] is True and st[5]["pressure"] == "settled", "the last cannot reach it any more"


def test_a_side_that_can_still_stay_up_plays_for_it(db: psycopg.Connection[Any], seed: Seed) -> None:
    _lg, st, _ko = last_round(db, 99962, points=(22, 19, 14, 12, 8, 6))
    assert st[6]["pressure"] == "relegation" and st[6]["settled"] is False, "two from safety with three to play for"
    assert st[5]["settled"] is False, "the last can reach its points"
    # until IA-347 the last side's «zone above» was the title, 16 points away, and it read «settled»
    assert st[6]["gap_up"] == 16


def test_nothing_is_settled_on_a_calendar_half_loaded_or_with_no_season_before(db: psycopg.Connection[Any], seed: Seed) -> None:
    _lg, half, _ko = last_round(db, 99963, loaded=6, points=(13, 10, 8, 7, 6, 0))
    assert {s["remaining"] for s in half.values()} == {1}, "the calendar the provider holds ends here: one match left, it says"
    assert all(s["settled"] is None and s["pressure"] != "settled" for s in half.values()), half
    assert half[6]["pressure"] == "relegation" and half[1]["pressure"] == "title"
    _lg, new, _ko = last_round(db, 99964, season_before=False)
    assert all(s["settled"] is None and s["pressure"] != "settled" for s in new.values()), "a stage the season before did not have"


def test_a_postponed_match_is_still_to_be_played(db: psycopg.Connection[Any], seed: Seed) -> None:
    lg = League(db, 99965, 6)
    pairs = double(list(lg.team))
    lg.before("Regular Season", pairs)
    games = lg.rounds(lg.cs, "Regular Season", pairs, START, 9)
    ko = START + 9 * WEEK
    last = next(fid for fid in games[10] if lg.team[6] in (db.execute(
        "SELECT home_team_id, away_team_id FROM core.fixtures WHERE id = %s", (fid,)).fetchone() or ()))
    # the last side's match of the fourth round was put off and has no new date: it keeps its first one, months ago
    fourth = next(fid for fid in games[4] if lg.team[6] in (db.execute(
        "SELECT home_team_id, away_team_id FROM core.fixtures WHERE id = %s", (fid,)).fetchone() or ()))
    db.execute("DELETE FROM core.fixture_results WHERE fixture_id = %s", (fourth,))
    db.execute("UPDATE core.fixtures SET status_short = 'PST', status_group = 'postponed' WHERE id = %s", (fourth,))
    lg.match(lg.cs, "Regular Season - 3", 6, 1, START + 2 * WEEK, "cancelled")  # a cancelled match is no part of the calendar
    lg.table(ko - timedelta(days=2), "Regular Season", [(1, 1, 22, 9, TITLE), (2, 2, 19, 9, None), (3, 3, 14, 9, None), (4, 4, 12, 9, None),
                                                        (5, 5, 11, 9, None), (6, 6, 5, 8, DOWN)])
    home, _away = db.execute("SELECT home_team_id, away_team_id FROM core.fixtures WHERE id = %s", (last,)).fetchone() or (0, 0)
    mine = stakes(db, last, ko)["home" if home == lg.team[6] else "away"]
    assert mine["remaining"] == 2 and mine["max_gain"] == 6, "this match and the one put off"
    assert mine["settled"] is False and mine["pressure"] == "relegation", "six from safety with six to play for"


def test_two_groups_under_one_name_are_read_as_the_sides_own_group(db: psycopg.Connection[Any], seed: Seed) -> None:
    lg = League(db, 99966, 8)
    a, b = [1, 3, 5, 7], [2, 4, 6, 8]
    pairs = [x + y for x, y in zip(double(a), double(b), strict=True)]  # six rounds, two matches of each group in every round
    lg.before("Clausura - Quadrangular", pairs)
    games = lg.rounds(lg.cs, "Clausura - Quadrangular", pairs, START, 5)
    ko = START + 5 * WEEK
    # as the provider files Colombia's quadrangulars: ONE table of eight, every rank twice
    lg.table(ko - timedelta(days=2), "Clausura - Quadrangular", [
        (1, 1, 11, 5, FINAL), (2, 1, 10, 5, FINAL), (3, 2, 9, 5, None), (4, 2, 9, 5, None),
        (5, 3, 6, 5, None), (6, 3, 4, 5, None), (7, 4, 2, 5, None), (8, 4, 1, 5, None)])
    seen: dict[int, dict[str, Any]] = {}
    for fid in games[6]:
        home, away = db.execute("SELECT home_team_id, away_team_id FROM core.fixtures WHERE id = %s", (fid,)).fetchone() or (0, 0)
        got = PacketBuilder(db).build(fid, at=ko - timedelta(hours=3))
        assert got is not None
        assert {got.content["standings"][s]["teams"] for s in ("home", "away")} == {4}, "its group of four, not the eight filed together"
        for side, team in (("home", home), ("away", away)):
            seen[next(n for n, t in lg.team.items() if t == team)] = got.content["stakes"][side]
    assert seen[4]["gap_up"] == 1 and seen[3]["gap_up"] == 2, "to its OWN group's first: 10 and 11 points, never the other group's"
    assert seen[4]["settled"] is False and seen[2]["settled"] is False, "one point between them and a match to play"
    assert seen[8]["settled"] is True and seen[8]["pressure"] == "settled", "nine from its group's first with three to play for"
    assert seen[1]["settled"] is False and seen[3]["settled"] is False and seen[5]["settled"] is True and seen[7]["settled"] is True


def test_a_table_of_two_groups_whose_matches_are_not_known_is_not_read(db: psycopg.Connection[Any], seed: Seed) -> None:
    lg = League(db, 99967, 8)
    ko = START + 5 * WEEK
    # only this match of the stage is in the calendar: who plays whom does not say which four are a group
    fid = lg.match(lg.cs, "Clausura - Quadrangular - 6", 1, 3, ko, "scheduled")
    lg.table(ko - timedelta(days=2), "Clausura - Quadrangular", [
        (1, 1, 11, 5, FINAL), (2, 1, 10, 5, FINAL), (3, 2, 9, 5, None), (4, 2, 9, 5, None),
        (5, 3, 6, 5, None), (6, 3, 4, 5, None), (7, 4, 2, 5, None), (8, 4, 1, 5, None)])
    got = PacketBuilder(db).build(fid, at=ko - timedelta(hours=3))
    assert got is not None
    assert got.content["stakes"] == {"home": None, "away": None}, "nothing is said rather than something false"
    assert got.content["standings"]["home"]["rank"] == 1 and got.content["standings"]["home"]["teams"] == 8, "the rows stay as filed"
    assert "scenarios" not in got.content, "nor what the match does to a table that is not read"
