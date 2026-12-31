"""«Últimos resultados» of Inicio (plan de Inicio, 3.1; UX-506): of the matches that ended in the last 24 hours, the six of the
competitions that come first, the most recent first - read from the match feed's results or, the moment it says so, from the fixture
feed's final, so a match the live board dropped is never in neither block. Every test runs in a transaction that is rolled back."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest
from psycopg.types.json import Jsonb

from fbi.api.services import home_board, home_lines, product, reading
from tests.integration.conftest import Seed
from tests.integration.neutral_world import World, add_fixture, make_world, one

pytestmark = pytest.mark.integration

NOW = datetime(2026, 11, 7, 20, 0, tzinfo=UTC)
TEAMS = ("Blues", "Reds", "Greens", "Yellows")


@pytest.fixture()
def world(db: psycopg.Connection[Any]) -> World:
    w = make_world(db)
    db.execute("UPDATE core.competitions SET is_tracked = true WHERE id = "
               "(SELECT competition_id FROM core.competition_seasons WHERE id = %s)", (w.league_season,))
    return w


def over(db: psycopg.Connection[Any], world: World, home: str, away: str, hours_ago: float,
         score: tuple[int, int] = (1, 0)) -> int:
    return add_fixture(db, world, world.league_season, home, away, NOW - timedelta(hours=hours_ago),
                       round_="Regular Season - 30", venue=None, score=score)



def shown(db: psycopg.Connection[Any]) -> list[int]:
    return [r.fixture_id for r in home_board.results(db, at=NOW)]


def test_the_last_24_hours_newest_first(db: psycopg.Connection[Any], world: World) -> None:
    old = over(db, world, "Blues", "Reds", 30)
    first = over(db, world, "Greens", "Yellows", 20)
    last = over(db, world, "Blues", "Greens", 3)
    middle = over(db, world, "Reds", "Yellows", 9)
    assert shown(db) == [last, middle, first]
    assert old not in shown(db)


def test_the_six_most_recent_and_then_the_next_ones(db: psycopg.Connection[Any], world: World) -> None:
    made = [over(db, world, TEAMS[i % 4], TEAMS[(i + 1) % 4], 1 + i) for i in range(20)]
    assert shown(db)[:home_board.RESULTS_MAX] == made[:6]
    assert shown(db) == made[:home_board.RESULTS_SENT]


def test_the_leagues_that_matter_come_before_the_latest_ones(db: psycopg.Connection[Any], world: World) -> None:
    """UX-506: with more than six results, a big league's of the morning is there and the latest of a league that is not is left out."""
    big = one(db, "UPDATE core.competitions SET is_tracked = true WHERE provider_league_id = 39 RETURNING id")  # the Premier League
    season = int(one(db, "INSERT INTO core.competition_seasons (competition_id, season) VALUES (%s, 2033) RETURNING id", (big,)))
    small = [over(db, world, TEAMS[i % 4], TEAMS[(i + 1) % 4], 2 + i) for i in range(7)]
    morning = add_fixture(db, world, season, "Blues", "Greens", NOW - timedelta(hours=12), round_="Regular Season - 18",
                          venue=None, score=(2, 1))
    assert shown(db) == [*small[:5], morning, *small[5:]]


def test_a_match_not_over_is_not_a_result(db: psycopg.Connection[Any], world: World) -> None:
    ahead = add_fixture(db, world, world.league_season, "Blues", "Reds", NOW + timedelta(hours=2),
                        round_="Regular Season - 30", venue=None, score=None)
    cancelled = add_fixture(db, world, world.league_season, "Greens", "Yellows", NOW - timedelta(hours=5),
                            round_="Regular Season - 30", venue=None, score=None)
    db.execute("UPDATE core.fixtures SET status_short = 'CANC', status_group = 'cancelled' WHERE id = %s", (cancelled,))
    abandoned = over(db, world, "Blues", "Greens", 4)
    db.execute("UPDATE core.fixtures SET status_short = 'ABD' WHERE id = %s", (abandoned,))
    assert shown(db) == []
    assert ahead not in shown(db)


def test_the_fixture_feeds_final_is_a_result_before_the_match_feed_has_it(
        db: psycopg.Connection[Any], world: World, seed: Seed) -> None:
    fid = add_fixture(db, world, world.league_season, "Blues", "Reds", NOW - timedelta(minutes=110),
                      round_="Regular Season - 30", venue=None, score=None)
    db.execute("INSERT INTO core.fixture_live_states (fixture_id, observed_at, status_short, elapsed, goals_home, "
               "goals_away, payload_hash) VALUES (%s, %s, 'FT', 90, 2, 1, %s)",
               (fid, NOW - timedelta(minutes=1), seed.payload_hash))
    [r] = home_board.results(db, at=NOW)
    assert (r.fixture_id, r.status, r.goals_home, r.goals_away) == (fid, "FT", 2, 1)


def test_a_match_still_in_play_for_the_fixture_feed_is_not_a_result(
        db: psycopg.Connection[Any], world: World, seed: Seed) -> None:
    fid = add_fixture(db, world, world.league_season, "Blues", "Reds", NOW - timedelta(minutes=70),
                      round_="Regular Season - 30", venue=None, score=None)
    db.execute("INSERT INTO core.fixture_live_states (fixture_id, observed_at, status_short, elapsed, goals_home, "
               "goals_away, payload_hash) VALUES (%s, %s, '2H', 70, 1, 0, %s)",
               (fid, NOW - timedelta(minutes=1), seed.payload_hash))
    assert shown(db) == []


def test_extra_time_and_a_shootout_say_how_it_ended(db: psycopg.Connection[Any], world: World) -> None:
    aet = over(db, world, "Blues", "Reds", 6, (2, 2))
    pen = over(db, world, "Greens", "Yellows", 4, (1, 1))
    db.execute("UPDATE core.fixtures SET status_short = 'AET' WHERE id = %s", (aet,))
    db.execute("UPDATE core.fixtures SET status_short = 'PEN' WHERE id = %s", (pen,))
    db.execute("UPDATE core.fixture_results SET pen_home = 4, pen_away = 3 WHERE fixture_id = %s", (pen,))
    by = {r.fixture_id: r for r in home_board.results(db, at=NOW)}
    assert by[aet].status == "AET" and by[aet].pens_home is None
    assert (by[pen].status, by[pen].pens_home, by[pen].pens_away) == ("PEN", 4, 3)


def test_a_competition_nobody_follows_has_no_results_here(db: psycopg.Connection[Any], world: World) -> None:
    over(db, world, "Blues", "Reds", 3)
    db.execute("UPDATE core.competitions SET is_tracked = false")
    assert shown(db) == []


def test_home_carries_the_results_and_says_when_there_are_none(db: psycopg.Connection[Any], world: World) -> None:
    empty = product.home(db, include_shadow=False, at=NOW).data
    assert empty is not None and empty.results.data == []
    assert empty.results.reason == "no_recent_results"
    fid = over(db, world, "Blues", "Reds", 3, (3, 1))
    full = product.home(db, include_shadow=False, at=NOW + timedelta(seconds=45)).data
    assert full is not None
    assert [(r.fixture_id, r.goals_home, r.goals_away) for r in full.results.data] == [(fid, 3, 1)]


def test_ia280_the_highlight_comes_with_the_switch(db: psycopg.Connection[Any], world: World, seed: Seed,
                                                    monkeypatch: pytest.MonkeyPatch) -> None:
    """IA-280 (C-06): one line per result by rules; ``FBI_HOME_LINES`` off - none; shadow - the owner's preview only; on - readers."""
    upset = over(db, world, "Blues", "Reds", 3, (0, 2))
    for sel, p in (("Home", "0.70"), ("Draw", "0.18"), ("Away", "0.12")):
        db.execute("INSERT INTO market.near_close_consensus (fixture_id, market_key, selection, line, devig_method, p_fair, n_bookmakers, "
                   "minutes_to_ko, newest_minutes_to_ko, version, computed_at) VALUES (%s, '1X2', %s, 0, 'shin', %s, 5, 40, 20, 'test', now())",
                   (upset, sel, p))
    reds = over(db, world, "Greens", "Yellows", 4, (1, 0))
    for seq, minute in enumerate((30, 75)):
        db.execute("INSERT INTO core.fixture_events (fixture_id, source, seq, minute, team_side, event_type, detail, payload_hash, fetched_at) "
                   "VALUES (%s, 'api-football', %s, %s, 'home', 'Card', 'Red Card', %s, now())", (reds, seq, minute, seed.payload_hash))
    plain = over(db, world, "Blues", "Greens", 5, (1, 0))
    monkeypatch.delenv("FBI_HOME_LINES", raising=False)
    assert all(r.highlight is None for r in product.home(db, include_shadow=True, at=NOW).data.results.data)
    monkeypatch.setenv("FBI_HOME_LINES", "shadow")
    assert all(r.highlight is None for r in product.home(db, include_shadow=False, at=NOW).data.results.data)
    by = {r.fixture_id: r for r in product.home(db, include_shadow=True, at=NOW).data.results.data}
    assert by[upset].highlight == "Sorpresa: ganó Reds, al que el mercado daba un 12 % antes del partido."
    assert by[reds].highlight == "Partido con 2 expulsiones." and by[reds].highlight_en == "A match with 2 red cards."
    assert by[plain].highlight is None
    monkeypatch.setenv("FBI_HOME_LINES", "on")
    assert {r.fixture_id: r.highlight for r in product.home(db, include_shadow=False, at=NOW).data.results.data}[upset]


def told(db: psycopg.Connection[Any], fid: int, kickoff: datetime, written: datetime, es: str, n: int) -> None:
    content = {"es": [{"key": "summary", "sentences": [{"text": es, "refs": ["P:fixture"]}, {"text": "Otra.", "refs": ["P:fixture"]}]}],
               "en": [{"key": "summary", "sentences": [{"text": "EN " + es, "refs": ["P:fixture"]}]}], "sources": []}
    db.execute("INSERT INTO ai.user_narratives (fixture_id, created_at, version, packet_id, data_at, reading_hash, input_hash, status, content) "
               "VALUES (%s, %s, 'user-narrative-v3', 1, %s, %s, %s, 'ok', %s)",
               (fid, written, min(written, kickoff), "a" * 64, f"{n:x}" * 64, Jsonb(content)))


def test_ia280_the_analysis_quotes_what_was_written_before_kickoff(db: psycopg.Connection[Any], world: World) -> None:
    """IA-280 (C-05): the first sentence of the newest chronicle written before kick-off, never one written after."""
    kickoff = NOW - timedelta(minutes=50)
    fid = add_fixture(db, world, world.league_season, "Blues", "Reds", kickoff, round_="Regular Season - 30", venue=None, score=None)
    told(db, fid, kickoff, kickoff - timedelta(hours=3), "Blues llega líder.", 1)
    told(db, fid, kickoff, kickoff - timedelta(hours=1), "Blues llega líder y sin bajas.", 2)
    told(db, fid, kickoff, kickoff + timedelta(minutes=10), "Escrita en juego.", 3)
    other = add_fixture(db, world, world.league_season, "Greens", "Yellows", kickoff, round_="Regular Season - 30", venue=None, score=None)
    assert reading.first_summary_before_kickoff(db, [fid, other]) == {fid: ("Blues llega líder y sin bajas.", "EN Blues llega líder y sin bajas.")}
    line = home_lines.analysis(home="Blues", away="Reds", goals=(0, 0), minute=50,
                               before=reading.first_summary_before_kickoff(db, [fid]).get(fid))
    assert line is not None and line[0].endswith("PrediGol escribió: Blues llega líder y sin bajas.")
