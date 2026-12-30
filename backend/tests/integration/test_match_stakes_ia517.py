"""IA-517 in a real database: the packet carries what the scenarios engine proved of each side of a match (``match_stakes``) only from a
reading made from the season as it stands - a result recorded after the reading and nothing is told until the next one -, no model is given
that block, and the code writes its sentences.

The transaction is rolled back."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.ai import match_stakes, match_stakes_store, views
from fbi.ai import packet as packets
from fbi.ai.packet import store_packet
from fbi.api.services import reading as reading_service
from fbi.api.services import story as story_service
from fbi.competitions import rules as rl
from fbi.competitions import scenario_store as store
from fbi.narrative import job as un
from tests.integration.conftest import Seed
from tests.integration.test_next_phase_secured_ia376 import built
from tests.integration.test_packet_settled_ia347 import START, WEEK, League
from tests.unit.test_scenarios_v2_ia082 import coded, make_rules

pytestmark = pytest.mark.integration

LEAGUE = 99917
ZONES = [{"kind": "next_phase", "from": 1, "to": 2}, {"kind": "eliminated", "from": 3, "to": 4}]
PAIRS = [[(1, 4), (2, 3)], [(1, 3), (4, 2)], [(1, 2), (3, 4)]]
"""Four sides, once against each other; the home side won every match of the first two rounds: 6, 3, 3 and 0 points before 1 v 2 and 3 v 4.
Two go through."""
KO = START + 2 * WEEK


def league(db: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch, *, per_team: int | None = 3) -> tuple[League, dict[int, list[int]]]:
    """The league in the database, with a regulation of its own: every other competition answers as it does."""
    lg = League(db, LEAGUE, 4)
    games = lg.rounds(lg.cs, "Regular Season", PAIRS, START, 2)
    db.execute("UPDATE core.fixtures SET created_at = %s WHERE competition_season_id = %s", (START - 60 * WEEK, lg.cs))
    lg.table(KO - timedelta(days=2), "Liga", [(1, 1, 6, 2, None), (2, 2, 3, 2, None), (4, 3, 3, 2, None), (3, 4, 0, 2, None)])
    mine = coded(make_rules(4, ZONES, schedule="single_round_robin", matches_per_team=per_team))
    real = rl.rules_for

    def rules_for(league_id: int, season: int, **more: Any) -> rl.Answer:
        return mine if league_id == LEAGUE else real(league_id, season, **more)

    monkeypatch.setattr(rl, "rules_for", rules_for)
    return lg, games


@pytest.fixture()
def season(db: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> tuple[League, dict[int, list[int]]]:
    return league(db, monkeypatch)


def read(db: psycopg.Connection[Any], at: datetime) -> int | None:
    """The engine's step for the season at ``at``: its reading, written unless the newest one had the same inputs."""
    got = store.read_season(db, LEAGUE, 2026, at=at, simulate=False)
    assert got is not None and got["status"] == "ok"
    return store.write(db, got)


def lines(got: packets.Packet, fid: int) -> list[str]:
    home, away = (got.content["fixture"][s]["name"] for s in ("home", "away"))
    whole = story_service.story_facts(got.content, [], [])
    told = un.code_told(un.NarrativeInput(fixture_id=fid, packet_id=1, data_at=got.as_of, story_hash=whole.hash, home=home, away=away,
                                          competition="x", facts=whole.facts, news=(), caps=dict(whole.caps)))
    return [str(x["text"]) for x in told["es"]]


def test_the_packet_carries_what_is_proved_and_no_model_is_given_it(db: psycopg.Connection[Any], seed: Seed,
                                                                    season: tuple[League, dict[int, list[int]]]) -> None:
    lg, games = season
    fid = games[3][0]
    assert "match_stakes" not in built(db, fid, KO).content, "no reading of the season: nothing is told"
    reading = read(db, KO - timedelta(hours=6))
    assert reading is not None
    got = built(db, fid, KO)
    block = got.content["match_stakes"]
    assert (block["version"], block["basis"], block["reading"], block["table"], block["pending"], block["calendar"]) == (
        match_stakes.VERSION, match_stakes.BASIS, reading, "season.league", 2, "fixed")
    # the leader, 6 points: through with a draw whatever the 4th does; the 2nd, 3 points, is level with it on 6 with a win - not proved
    # IA-518: … and even a defeat leaves it through unless the 4th wins the other match (3 v 4) and the three end level on 6
    other = {"fixture": games[3][1], "home": lg.team[3], "away": lg.team[4]}
    assert block["home"] == {"team": lg.team[1], "place": 1, "place_shared": False, "played": 2, "left": 1,
                             "zones": ["eliminated", "next_phase"], "split": False, "aims": [
        {"kind": "next_phase", "sense": "lograr", "within": 2, "target": None, "now": "abierto", "win": "conseguido", "draw": "conseguido",
         "loss": "abierto", "hands": "de_si_mismo", "points": 1, "or_out": True,
         "combo": {"win": None, "draw": None, "loss": {**other, "if": {"home": "dentro", "draw": "dentro", "away": "igualado"}}}}]}
    assert [(a["win"], a["draw"], a["loss"], a["hands"]) for a in block["away"]["aims"]] == [("abierto", "abierto", "abierto", None)]
    assert block["away"]["aims"][0]["combo"]["win"] == {**other, "if": {"home": "dentro", "draw": "dentro", "away": "igualado"}}
    assert block["group"] is None and block["names"] == {str(lg.team[3]): f"Side {LEAGUE}-3", str(lg.team[4]): f"Side {LEAGUE}-4"}
    assert {"block": "match_stakes", "table": "intel.scenario_readings", "as_of": block["computed_at"], "reading": reading,
            "version": match_stakes.VERSION} in got.sources
    name, rival = (got.content["fixture"][s]["name"] for s in ("home", "away"))
    third, fourth = f"Side {LEAGUE}-3", f"Side {LEAGUE}-4"
    level = f"si {fourth} gana a {third}, terminaría igualado a puntos y decidirían los criterios de desempate."
    assert lines(got, fid) == [
        f"En la tabla, {name} es 1.º y {rival} es 2.º.",  # IA-632: two positions told alone are one sentence
        # IA-518: the regulation says each club plays three matches: it is the last one, whatever the provider's calendar knows
        "Es el último partido de los dos equipos en la fase regular.",
        f"A {name} le basta un empate para clasificarse para la siguiente fase del torneo, pase lo que pase en el otro partido.",
        f"Aun perdiendo, {name} se clasifica para la siguiente fase del torneo si {fourth} no gana a {third}; {level}",
        f"Si gana, {rival} se clasifica para la siguiente fase del torneo siempre que {fourth} no gane a {third}; {level}"]
    # NO MODEL IS GIVEN THE BLOCK: the pick reviewer reads the packet it read, with the hash it had; the brief, the same
    bare = {k: v for k, v in got.content.items() if k != "match_stakes"}
    without = packets.Packet(got.fixture_id, got.as_of, bare, got.sources, got.missing, got.quality)
    assert "match_stakes" not in views.review_view(got.content) and views.review_view(got.content) == views.review_view(bare)
    assert views.review_hash(got, views.review_view(got.content)) == views.review_hash(without, views.review_view(bare))
    assert "match_stakes" not in views.model_view(got.content) and views.model_view(got.content) == views.model_view(bare)
    assert got.hash != without.hash
    # stored and read back as the reading reads it, it is the same block
    packet_id = store_packet(db, got, built_at=got.as_of)
    row = db.execute("SELECT content->'match_stakes' FROM ai.match_packets WHERE id = %s", (packet_id,)).fetchone()
    assert row is not None and row[0] == block and "match_stakes" in reading_service.PACKET_BLOCKS


def test_a_result_after_the_reading_and_nothing_is_told_until_the_next_one(db: psycopg.Connection[Any], seed: Seed,
                                                                         season: tuple[League, dict[int, list[int]]]) -> None:
    lg, games = season
    fid, other = games[3]
    assert read(db, KO - timedelta(hours=6)) is not None
    assert "match_stakes" in built(db, fid, KO).content
    # the other match of the round was played the day before and its result is recorded an hour after the reading: 3 v 4, 0-1
    db.execute("UPDATE core.fixtures SET kickoff_at = %s, status_short = 'FT', status_group = 'finished' WHERE id = %s",
               (KO - timedelta(days=1), other))
    db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, settled_at) VALUES (%s, 0, 1, %s)",
               (other, KO - timedelta(hours=5)))
    got = built(db, fid, KO)
    assert "match_stakes" not in got.content and not any(s["block"] == "match_stakes" for s in got.sources), \
        "the reading was made from another season: nothing it proved is told"
    assert match_stakes_store.block(db, fid, lg.team[1], lg.team[2], league=LEAGUE, season=2026, competition_season_id=lg.cs,
                                    at=KO - timedelta(hours=5, minutes=30)) is not None, "before the result, the reading is the season's"
    # the engine's next step reads the season again: the 4th has 6 points and a draw still leaves the leader above it
    assert read(db, KO - timedelta(hours=4)) is not None and read(db, KO - timedelta(hours=4)) is None
    got = built(db, fid, KO)
    block = got.content["match_stakes"]
    assert block["pending"] == 1 and [(a["win"], a["draw"], a["loss"]) for a in block["home"]["aims"]] == [("conseguido", "conseguido", "abierto")]
    # … and the 2nd, 3 points, can no longer afford anything but a win: the 4th is three points above it
    assert [(a["win"], a["draw"], a["loss"]) for a in block["away"]["aims"]] == [("abierto", "descartado", "descartado")]
    name, rival = (got.content["fixture"][s]["name"] for s in ("home", "away"))
    assert lines(got, fid)[-2:] == [f"A {name} le basta un empate para clasificarse para la siguiente fase del torneo.",
                                    f"{rival} necesita ganar: con un empate o una derrota queda eliminado."]


def test_a_reading_that_does_not_say_what_it_was_made_from_or_a_competition_without_a_regulation_tells_nothing(
        db: psycopg.Connection[Any], seed: Seed, season: tuple[League, dict[int, list[int]]], monkeypatch: pytest.MonkeyPatch) -> None:
    lg, games = season
    fid = games[3][0]
    at = KO - timedelta(hours=6)
    old = store.read_season(db, LEAGUE, 2026, at=at, simulate=False)
    assert old is not None
    del old["certified_from"]  # a reading written before IA-517
    assert store.write(db, old) is not None
    args: dict[str, Any] = {"league": LEAGUE, "season": 2026, "competition_season_id": lg.cs, "at": KO - timedelta(hours=3)}
    assert match_stakes_store.block(db, fid, lg.team[1], lg.team[2], **args) is None
    made = store.read_season(db, LEAGUE, 2026, at=at, simulate=False)
    assert made is not None
    assert store.write(db, {**made, "certified_from": "0" * 64, "input_hash": "1" * 64}) is not None
    assert match_stakes_store.block(db, fid, lg.team[1], lg.team[2], **args) is None, "made from something else"
    assert store.write(db, {**made, "input_hash": "2" * 64}) is not None
    assert match_stakes_store.block(db, fid, lg.team[1], lg.team[2], **args) is not None
    no_league: dict[str, Any] = {**args, "league": None}
    assert match_stakes_store.block(db, fid, lg.team[1], lg.team[2], **no_league) is None
    monkeypatch.undo()  # no regulation for the league: the engine asserts nothing of it, whatever a reading says
    assert match_stakes_store.block(db, fid, lg.team[1], lg.team[2], **args) is None


def test_a_calendar_nobody_can_vouch_for_tells_nothing(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    """A regulation that does not say how many matches each club plays: the engine reads the calendar as it is listed, and the chronicle
    is told nothing of it - unless a person read the organiser's schedule whole."""
    _lg, games = league(db, monkeypatch, per_team=None)
    fid = games[3][0]
    assert read(db, KO - timedelta(hours=6)) is not None
    got = built(db, fid, KO)
    assert got.content["match_stakes"]["calendar"] == "listed" and got.content["match_stakes"]["home"]["aims"][0]["draw"] == "conseguido"
    assert story_service.stakes_facts(got.content) == [] and not any("empate" in line for line in lines(got, fid))
    monkeypatch.setitem(match_stakes.WHOLE_BY_SCHEDULE, (LEAGUE, 2026, "season.league"), "the organiser's schedule, read for this test")
    got = built(db, fid, KO)
    assert got.content["match_stakes"]["calendar"] == "schedule"
    assert any(line.endswith("le basta un empate para clasificarse para la siguiente fase del torneo, pase lo que pase en el otro partido.")
               for line in lines(got, fid))

