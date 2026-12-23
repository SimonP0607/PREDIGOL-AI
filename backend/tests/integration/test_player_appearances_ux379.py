"""UX-379 against a real database: a man of a league without the provider's sheets has his season - his page, his matches, his club's squad -
from the line-ups and the events, with the goals of the competition's list of scorers."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.api.cache import clear as clear_cache
from fbi.api.services import center
from fbi.api.services import player_matches as pm

from .conftest import Seed

pytestmark = pytest.mark.integration
AT = datetime(2034, 6, 1, 12, tzinfo=UTC)
SCORER, MATE, SUB, IDLE, RIVAL = 979401, 979402, 979403, 979404, 979411


class World:
    """Second division 2034, without sheets: the club's four matches. And the scorer's year before, elsewhere, with one sheet."""

    def __init__(self, db: psycopg.Connection[Any], h: str) -> None:
        self.db, self.h, self.n = db, h, 979500
        self.second = self.season("Segunda EA", 979101, 2034)
        self.first = self.season("Primera EA", 979102, 2033)
        self.club, self.rival, self.old = (self.team(979201 + i, name) for i, name in enumerate(("Club EA Sur", "Club EA Norte", "Club EA Viejo")))
        self.ids = {pid: self.player(pid, name) for pid, name in ((SCORER, "F. Goleador"), (MATE, "M. Compañero"), (SUB, "S. Suplente"),
                                                                 (IDLE, "I. Banquillo"), (RIVAL, "R. Rival"))}

    def one(self, sql: str, args: Sequence[Any]) -> int:
        row = self.db.execute(sql, args).fetchone()
        assert row is not None
        return int(row[0])

    def season(self, name: str, provider: int, year: int) -> int:
        competition = self.one("INSERT INTO core.competitions (provider_league_id, name, country, type, entity_scope, competition_type, is_tracked) "
                               "VALUES (%s, %s, 'Colombia', 'league', 'club', 'domestic_league', true) RETURNING id", (provider, name))
        return self.one("INSERT INTO core.competition_seasons (competition_id, season) VALUES (%s, %s) RETURNING id", (competition, year))

    def team(self, provider: int, name: str) -> int:
        return self.one("INSERT INTO core.teams (provider_team_id, name) VALUES (%s, %s) RETURNING id", (provider, name))

    def player(self, provider: int, name: str) -> int:
        return self.one("INSERT INTO core.players (provider_player_id, name, position) VALUES (%s, %s, 'Attacker') RETURNING id", (provider, name))

    def match(self, season: int, home: int, away: int, days: int, score: tuple[int, int], status: str = "FT") -> int:
        self.n += 1
        fixture = self.one("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, status_short, "
                           "status_group) VALUES (%s, %s, %s, %s, %s, %s, 'finished') RETURNING id",
                           (self.n, season, home, away, AT - timedelta(days=days), status))
        self.db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away) VALUES (%s, %s, %s)", (fixture, *score))
        return fixture

    def lineup(self, fixture: int, side: str, eleven: Sequence[int], bench: Sequence[int] = ()) -> None:
        self.db.execute("INSERT INTO core.fixture_lineups (fixture_id, team_side, source, payload_hash, fetched_at) VALUES (%s, %s, 'api-football', %s, %s)",
                        (fixture, side, self.h, AT))
        for pid in (*eleven, *bench):
            self.db.execute("INSERT INTO core.fixture_lineup_players (fixture_id, team_side, source, provider_player_id, player_name, position, is_starter) "
                            "VALUES (%s, %s, 'api-football', %s, 'x', 'F', %s)", (fixture, side, pid, pid in eleven))

    def events(self, fixture: int, *lines: tuple[int, str, str, str, int, int | None]) -> None:
        """(minute, side, type, detail, player, assist)"""
        for seq, (minute, side, kind, detail, player, assist) in enumerate(lines):
            self.db.execute("INSERT INTO core.fixture_events (fixture_id, source, seq, minute, team_side, event_type, detail, provider_player_id, player_name, "
                            "provider_assist_id, assist_name, payload_hash, fetched_at) VALUES (%s, 'api-football', %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                            (fixture, seq, minute, side, kind, detail, player, f"J{player}", assist, f"J{assist}" if assist else None, self.h, AT))


@pytest.fixture()
def world(db: psycopg.Connection[Any], seed: Seed) -> World:
    clear_cache()
    w = World(db, seed.payload_hash)
    goal, card, sub = ("Goal", "Normal Goal"), ("Card", "Yellow Card"), ("subst", "Substitution 1")
    one = w.match(w.second, w.club, w.rival, 28, (2, 1))
    w.lineup(one, "home", [SCORER, MATE], [SUB, IDLE])
    w.lineup(one, "away", [RIVAL])
    w.events(one, (10, "home", *goal, SCORER, MATE), (30, "away", *goal, RIVAL, None), (50, "home", *goal, SCORER, None), (70, "home", *sub, SCORER, SUB),
             (80, "home", *card, MATE, None))
    two = w.match(w.second, w.rival, w.club, 21, (0, 1), "AET")
    w.lineup(two, "home", [RIVAL])
    w.lineup(two, "away", [MATE], [SCORER, SUB])
    w.events(two, (61, "away", *sub, MATE, SCORER), (100, "away", "Goal", "Penalty", SCORER, None), (101, "home", *card, RIVAL, None))
    three = w.match(w.second, w.club, w.rival, 14, (0, 0))  # its substitutions were not written: nobody knows how long anyone played
    w.lineup(three, "home", [SCORER, MATE], [SUB])
    w.events(three, (20, "home", *card, SCORER, None))
    old = w.match(w.first, w.old, w.rival, 300, (1, 0))
    db.execute("INSERT INTO core.fixture_player_stats (fixture_id, source, provider_player_id, team_side, player_name, minutes, is_substitute, shots_total, "
               "passes_total, goals, rating, payload_hash, fetched_at) VALUES (%s, 'api-football', %s, 'home', 'x', 88, false, 4, 20, 1, 7.4, %s, %s)",
               (old, SCORER, w.h, AT))
    return w


def test_his_page_has_the_season_of_a_league_without_sheets(db: psycopg.Connection[Any], world: World) -> None:
    detail = center.player(db, world.ids[SCORER], at=AT).data
    assert detail is not None
    now, before = detail.seasons.data
    assert (now.competition, now.season, now.team, now.apps, now.starts, now.minutes, now.avg_rating) == ("Segunda EA", 2034, "Club EA Sur", 3, 2, 129, None)
    assert (now.goals, now.yellow_cards) == (3, 1), "the goals of the list of scorers"
    assert (before.competition, before.goals, before.minutes, str(before.avg_rating)) == ("Primera EA", 1, 88, "7.40")
    assert [(m.competition, m.minutes, m.goals, m.substitute) for m in detail.matches.data] == [
        ("Segunda EA", None, 0, False), ("Segunda EA", 59, 1, True), ("Segunda EA", 70, 2, False), ("Primera EA", 88, 1, False)], (
        "he was in the eleven of the match without substitutions, and nobody knows how long")
    assert (detail.player.apps, detail.player.goals) == (4, 4)
    assert center.player(db, world.ids[IDLE], at=AT).data.seasons.data == [], "he did not leave the bench"  # type: ignore[union-attr]


def test_his_matches_open_with_what_is_known(db: psycopg.Connection[Any], world: World) -> None:
    got = pm.build(db, world.ids[SCORER], at=AT)
    assert got.competition is not None and (got.competition.name, got.season) == ("Segunda EA", 2034), "the latest season, with its sheets or without"
    assert [(c.competition.name, c.matches, c.minutes) for c in got.choices] == [("Segunda EA", 3, 129), ("Primera EA", 1, 88)]
    untimed, latest = got.matches[0], got.matches[1]
    assert (untimed.minutes, untimed.started, untimed.figures.goals) == (None, True, 0)
    assert (latest.minutes, latest.started, latest.venue, latest.goals_for, latest.detailed, latest.rating) == (59, False, "away", 1, False, None)
    assert (latest.figures.goals, latest.figures.penalties_scored, latest.figures.shots_total, latest.figures.passes_total) == (1, 1, None, None)
    season = next(s for s in got.splits if s.key == "season")
    goals, shots = (next(f for f in season.figures if f.key == k) for k in ("goals", "shots_total"))
    assert (goals.total, goals.per_match, goals.per90, goals.short_sample, shots.total) == (3, 1.0, 2.093, True, None), "3 * 90 / 129"
    every = pm.build(db, world.ids[SCORER], at=AT, scope="all").matches
    assert [(m.competition.name if m.competition else None, m.figures.shots_total) for m in every] == [("Segunda EA", None)] * 3 + [("Primera EA", 4)]


def test_the_squad_and_the_list_of_scorers_say_the_same(db: psycopg.Connection[Any], world: World) -> None:
    squad = {p.provider_player_id: p for p in center.players(db, q=None, team_id=world.club, limit=50, offset=0, at=AT).data}
    assert set(squad) == {SCORER, MATE, SUB}, "who played: not who stayed on the bench"
    assert [(squad[p].apps, squad[p].minutes, squad[p].goals) for p in (SCORER, MATE, SUB)] == [(3, 129, 3), (3, 151, 0), (1, 20, 0)]
    page = center.competition_reference(db, world.one("SELECT competition_id FROM core.competition_seasons WHERE id = %s", (world.second,))).data
    assert page is not None
    scorers = next(x for x in page.leaders.data if x.kind == "topscorers")
    assert [(r.player_id, r.goals) for r in scorers.rows] == [(world.ids[SCORER], 3), (world.ids[RIVAL], 1)]
