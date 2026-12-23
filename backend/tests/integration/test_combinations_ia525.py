"""IA-525 in a real database: the last round of a league of six where two OTHER matches decide with a side's own. The engine counts it into
its reading, the packet's block names that reading, and the reader's reading of the match carries the table: for each result of the side,
how many of which rivals have to end behind it and where each result of theirs leaves them. With one match more to play, with no reading of
the engine's or with a reading of before, there is no table.

The transaction is rolled back."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import psycopg
import pytest

from fbi.ai import packet as packets
from fbi.api.contracts.reading import MatchReading
from fbi.api.services import combinations
from fbi.api.services import reading as reading_service
from fbi.competitions import rules as rl
from fbi.competitions import scenario_store as store
from fbi.competitions.rules import CompetitionRules
from tests.integration.conftest import Seed
from tests.integration.test_next_phase_secured_ia376 import built
from tests.integration.test_packet_settled_ia347 import START, WEEK, League
from tests.unit.test_scenarios_v2_ia082 import SOURCE, coded

pytestmark = pytest.mark.integration

LEAGUE = 99925
ROUNDS = [[(1, 2), (3, 4), (5, 6)], [(1, 3), (5, 2), (6, 4)], [(4, 1), (2, 6), (3, 5)], [(1, 5), (6, 3), (4, 2)], [(6, 1), (2, 3), (4, 5)]]
DRAWN = {(5, 6), (1, 3), (5, 2), (3, 5), (6, 3)}
"""Every other match of the first four rounds is 1-0. After them 1 has 7 points, 3 and 4 have 6 (3 the better goal difference), 6 has 5, 2 has
4 and 5 has 3; the last round is 6 v 1, 2 v 3 and 4 v 5, and the first two play the final."""
KO = START + 4 * WEEK


def rules() -> CompetitionRules:
    phase = {"key": "table", "name": "Table", "format": "league", "rounds": ["Regular Season - *"], "schedule": "single_round_robin", "teams": 6,
             "matches_per_team": 5, "ranking": {"tiebreakers": ["goal_difference", "goals_for", "lots"], "tiebreakers_if_two": ["h2h_points", "lots"]},
             "zones": [{"kind": "next_phase", "from": 1, "to": 2, "target": "final"}]}
    return CompetitionRules.model_validate({
        "schema": "competition-rules/1", "league_id": 9999, "competition": "Test Cup", "country": "Testland", "version": 1,
        "seasons": [2026], "sources": [SOURCE], "tournaments": [{"key": "season", "name": "Season", "phases": [phase]}], "gaps": []})


@pytest.fixture()
def season(db: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> tuple[League, dict[int, list[int]]]:
    lg = League(db, LEAGUE, 6)
    games = lg.rounds(lg.cs, "Regular Season", ROUNDS, START, 4)
    db.execute("UPDATE core.fixtures SET created_at = %s WHERE competition_season_id = %s", (START - 60 * WEEK, lg.cs))
    for r, pairs in enumerate(ROUNDS[:4], 1):
        for fid, pair in zip(games[r], pairs, strict=True):
            db.execute("UPDATE core.fixture_results SET goals_home = %s, goals_away = %s WHERE fixture_id = %s", (1, int(pair in DRAWN), fid))
    mine, real = coded(rules()), rl.rules_for

    def rules_for(league_id: int, season: int, **more: Any) -> rl.Answer:
        return mine if league_id == LEAGUE else real(league_id, season, **more)

    monkeypatch.setattr(rl, "rules_for", rules_for)
    return lg, games


def stored(db: psycopg.Connection[Any], fid: int) -> packets.Packet:
    got = built(db, fid, KO)
    packets.store_packet(db, got, built_at=got.as_of)
    return got


def reading_of(db: psycopg.Connection[Any], fid: int) -> MatchReading:
    got = reading_service.match_reading(db, fid, preview=True, at=KO - timedelta(hours=1)).data
    assert got is not None
    return got


def test_the_reading_carries_the_table_of_a_last_match_that_two_others_decide_with(
        db: psycopg.Connection[Any], seed: Seed, season: tuple[League, dict[int, list[int]]]) -> None:
    lg, games = season
    sixth, mine, fourth = games[5]
    read = store.read_season(db, LEAGUE, 2026, at=KO - timedelta(hours=6), simulate=False)
    assert read is not None and store.write(db, read) is not None
    packet = stored(db, mine)
    block = packet.content["match_stakes"]
    assert (block["home"]["team"], block["home"]["place"], block["home"]["left"]) == (lg.team[2], 5, 1)
    assert "con_los_demas" not in str(block) and "needs" not in block["home"]["aims"][0], "the packet does not carry the table: only where it is"
    got = reading_of(db, mine).combinations
    assert got is not None and got.home is not None and got.away is not None
    assert (got.ties, got.ties_of_two) == (["goal_difference", "goals_for", "lots"], ["h2h_points", "lots"])
    home, objective = got.home, got.home.objectives[0]
    assert (home.team.id, home.team.name, home.place, home.place_shared, home.points) == (lg.team[2], f"Side {LEAGUE}-2", 5, False, 4)
    assert home.team.provider_team_id == LEAGUE * 100 + 2
    assert (objective.code, objective.phase, objective.within, objective.es, objective.en) == (
        "advance", "final", 2, "clasificarse para la final", "go through to the final")
    win, draw, loss = objective.results
    assert [(r.result, r.state) for r in (win, draw, loss)] == [("win", "others"), ("draw", "out"), ("loss", "out")]
    assert draw.rivals == [] and draw.behind is None
    assert (win.points, win.behind, win.not_above, win.certain) == (7, 2, 2, True), "two of these three have to end behind it"
    assert [(r.team.id, r.points, r.left, r.if_wins, r.if_draws, r.if_loses, r.level_with, r.above_with) for r in win.rivals] == [
        (lg.team[1], 7, 1, "above", "above", "level", 0, 1), (lg.team[4], 6, 1, "above", "level", "behind", 1, 3),
        (lg.team[6], 5, 1, "above", "behind", "behind", None, 3)]
    first = win.rivals[0].match
    assert first is not None and (first.fixture_id, first.home.id, first.away.id, first.kickoff_at) == (sixth, lg.team[6], lg.team[1], KO)
    assert win.rivals[1].match is not None and win.rivals[1].match.fixture_id == fourth
    away = got.away.objectives[0]
    assert [(r.state, r.points, r.behind, len(r.rivals)) for r in away.results] == [("others", 9, 1, 2), ("others", 7, 2, 3), ("out", None, None, 0)]
    # what the reader is sent is what the contract says, and no probability is in it
    sent = got.model_dump(mode="json")
    assert "probab" not in str(sent) and set(sent) == {"computed_at", "ties", "ties_of_two", "home", "away"}


def test_there_is_no_table_before_the_last_match_nor_from_a_reading_of_before(
        db: psycopg.Connection[Any], seed: Seed, season: tuple[League, dict[int, list[int]]]) -> None:
    lg, games = season
    fid = games[5][1]
    stored(db, fid)
    assert reading_of(db, fid).combinations is None, "the engine has no reading of the season"
    old = store.read_season(db, LEAGUE, 2026, at=KO - timedelta(hours=6), simulate=False)
    assert old is not None
    for table in old["tables"]:
        for match in table["matches"].values():
            for side in match.values():
                for o in side["objetivos"]:
                    o.pop("con_los_demas", None)
    assert store.write(db, old) is not None
    stored(db, fid)
    assert reading_of(db, fid).combinations is None, "a reading of before IA-525 did not count it"
    # a match of the fourth round moved to after the fifth: the side has two matches left in the table
    db.execute("UPDATE core.fixtures SET status_short = 'NS', status_group = 'scheduled', kickoff_at = %s WHERE id = %s", (KO + WEEK, games[4][2]))
    db.execute("DELETE FROM core.fixture_results WHERE fixture_id = %s", (games[4][2],))
    new = store.read_season(db, LEAGUE, 2026, at=KO - timedelta(hours=5), simulate=False)
    assert new is not None and store.write(db, new) is not None
    got = stored(db, fid)
    assert got.content["match_stakes"]["home"]["left"] == 2 and not combinations.open_aims(got.content, "home")
    table = reading_of(db, fid).combinations
    assert table is not None and table.home is None and table.away is not None, "the other side does play its last"
    four = next(r for r in table.away.objectives[0].results[0].rivals if r.team.id == lg.team[4])
    assert (four.left, four.match, four.if_wins, four.if_draws, four.if_loses) == (2, None, None, None, None)
    assert (four.points, four.level_with, four.above_with) == (3, 6, None), "with two matches left it is told by the points it needs"
