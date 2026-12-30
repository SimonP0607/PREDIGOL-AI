"""IA-518 in a real database: the last round of a group the provider gives no table of. The packet carries, for each side, the one other
match that decides with its own (``match_stakes``: the engine's reading, the other match's sides by name) and the side's place in the table
the engine ranks; the code tells them - «necesita ganar y que … no gane a …», «es 2.º en su grupo», «es el último partido de los dos equipos
en su grupo» - and a reading of before IA-518 tells nothing.

The transaction is rolled back."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.ai import match_stakes_store
from fbi.ai import packet as packets
from fbi.api.services import story as story_service
from fbi.competitions import rules as rl
from fbi.competitions import scenario_store as store
from fbi.competitions.rules import CompetitionRules
from fbi.narrative import job as un
from tests.integration.conftest import Seed
from tests.integration.test_next_phase_secured_ia376 import built
from tests.integration.test_packet_settled_ia347 import START, WEEK, League
from tests.unit.test_scenarios_v2_ia082 import SOURCE, coded

pytestmark = pytest.mark.integration

LEAGUE = 99918
ROUNDS = [[(1, 2), (3, 4), (5, 6), (7, 8)], [(1, 3), (4, 2), (5, 7), (8, 6)], [(2, 1), (4, 3), (6, 5), (8, 7)], [(3, 1), (2, 4), (7, 5), (6, 8)],
          [(4, 1), (3, 2), (8, 5), (7, 6)], [(2, 3), (1, 4), (6, 7), (5, 8)]]
"""Two groups of four (1 to 4, 5 to 8), twice against each other. In the first, after five rounds: 1 and 3 have 9 points (1 the better goal
difference), 2 has 8 and 4 has 1; the last round is 2 v 3 and 1 v 4, and the winner of each group plays the final."""
SCORES = {(1, 2): (1, 1), (3, 4): (1, 0), (1, 3): (1, 0), (4, 2): (0, 1), (2, 1): (1, 1), (4, 3): (0, 1), (3, 1): (0, 1), (2, 4): (1, 0),
          (4, 1): (1, 1), (3, 2): (1, 0)}
KO = START + 5 * WEEK


def rules() -> CompetitionRules:
    phase = {"key": "groups", "name": "Cuadrangulares", "format": "groups", "rounds": ["Quadrangular - *"], "schedule": "double_round_robin",
             "groups": 2, "group_size": 4, "matches_per_team": 6, "ranking": {"tiebreakers": ["goal_difference", "goals_for", "lots"]},
             "zones": [{"kind": "next_phase", "from": 1, "to": 1, "per_group": True, "target": "final"}]}
    return CompetitionRules.model_validate({
        "schema": "competition-rules/1", "league_id": 9999, "competition": "Test Cup", "country": "Testland", "version": 1,
        "seasons": [2026], "sources": [SOURCE], "tournaments": [{"key": "season", "name": "Season", "phases": [phase]}], "gaps": []})


@pytest.fixture()
def season(db: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> tuple[League, dict[int, list[int]]]:
    """The competition in the database, with a regulation of its own and NO table of the provider's."""
    lg = League(db, LEAGUE, 8)
    games = lg.rounds(lg.cs, "Quadrangular", ROUNDS, START, 5)
    db.execute("UPDATE core.fixtures SET created_at = %s WHERE competition_season_id = %s", (START - 60 * WEEK, lg.cs))
    for r, pairs in enumerate(ROUNDS[:5], 1):
        for fid, pair in zip(games[r], pairs, strict=True):
            if pair in SCORES:
                db.execute("UPDATE core.fixture_results SET goals_home = %s, goals_away = %s WHERE fixture_id = %s", (*SCORES[pair], fid))
    mine = coded(rules())
    real = rl.rules_for

    def rules_for(league_id: int, season: int, **more: Any) -> rl.Answer:
        return mine if league_id == LEAGUE else real(league_id, season, **more)

    monkeypatch.setattr(rl, "rules_for", rules_for)
    return lg, games


def read(db: psycopg.Connection[Any], at: datetime) -> dict[str, Any]:
    got = store.read_season(db, LEAGUE, 2026, at=at, simulate=False)
    assert got is not None and got["status"] == "ok"
    return got


def lines(got: packets.Packet, fid: int, lang: str = "es") -> list[str]:
    home, away = (got.content["fixture"][s]["name"] for s in ("home", "away"))
    whole = story_service.story_facts(got.content, [], [])
    told = un.code_told(un.NarrativeInput(fixture_id=fid, packet_id=1, data_at=got.as_of, story_hash=whole.hash, home=home, away=away,
                                          competition="x", facts=whole.facts, news=(), caps=dict(whole.caps)))
    return [str(x["text"]) for x in told[lang]]


def test_the_last_round_of_a_group_with_no_table_of_the_providers(db: psycopg.Connection[Any], seed: Seed,
                                                                 season: tuple[League, dict[int, list[int]]]) -> None:
    lg, games = season
    fid, other = games[6][0], games[6][1]
    assert store.write(db, read(db, KO - timedelta(hours=6))) is not None
    got = built(db, fid, KO)
    assert "standings" not in got.content or not got.content["standings"], "the provider gives no table of it"
    block = got.content["match_stakes"]
    assert (block["table"], block["group"], block["pending"], block["calendar"]) == ("season.groups:1", "1", 2, "fixed")
    assert [(block[s]["team"], block[s]["place"], block[s]["place_shared"], block[s]["played"], block[s]["left"]) for s in ("home", "away")] == [
        (lg.team[2], 3, False, 5, 1), (lg.team[3], 2, False, 5, 1)]
    first = {"fixture": other, "home": lg.team[1], "away": lg.team[4]}
    assert block["home"]["aims"][0]["combo"] == {"win": {**first, "if": {"home": "fuera", "draw": "dentro", "away": "dentro"}},
                                                 "draw": None, "loss": None}
    assert block["names"] == {str(lg.team[1]): f"Side {LEAGUE}-1", str(lg.team[4]): f"Side {LEAGUE}-4"}
    home, away, one, four = (f"Side {LEAGUE}-{n}" for n in (2, 3, 1, 4))
    assert lines(got, fid) == [
        f"En su grupo, {home} es 3.º y {away} es 2.º.",  # IA-632: two positions told alone are one sentence
        "Es el último partido de los dos equipos en su grupo.",
        f"{home} necesita ganar y que {one} no gane a {four} para clasificarse para la final.",
        f"Si gana, {away} se clasifica para la final siempre que {one} no gane a {four}; si {one} gana a {four}, terminaría igualado a puntos "
        "y decidirían los criterios de desempate.",
        f"Si pierde, {away} ya no podrá clasificarse para la final."]
    assert lines(got, fid, "en")[2] == f"{home} needs a win and for {one} not to beat {four} to go through to the final."
    # the references are of the block, one a sentence and a side
    refs = {f.ref for f in story_service.story_facts(got.content, [], []).facts if f.ref.startswith("P:match_stakes.")}
    assert refs == {"P:match_stakes.home.place", "P:match_stakes.away.place", "P:match_stakes.home.left", "P:match_stakes.away.left",
                    "P:match_stakes.home.combo.1", "P:match_stakes.away.combo.1", "P:match_stakes.away.fail.1"}
    # the other match of the round, of the same group: what its own sides are told names this one
    theirs = built(db, other, KO)
    assert theirs.content["match_stakes"]["names"] == {str(lg.team[2]): home, str(lg.team[3]): away}
    assert f"Si gana, {one} se clasifica para la final siempre que {away} no gane a {home}; si {away} gana a {home}, terminaría igualado a " \
           "puntos y decidirían los criterios de desempate." in lines(theirs, other)
    # the other group plays its own last round: nothing of this group's matches is said there
    apart = built(db, games[6][2], KO)
    assert apart.content["match_stakes"]["group"] == "2" and not (set(apart.content["match_stakes"]["names"]) & {str(lg.team[n]) for n in (1, 2, 3, 4)})


def test_a_reading_of_before_says_nothing(db: psycopg.Connection[Any], seed: Seed, season: tuple[League, dict[int, list[int]]]) -> None:
    lg, games = season
    fid = games[6][0]
    args: dict[str, Any] = {"league": LEAGUE, "season": 2026, "competition_season_id": lg.cs, "at": KO - timedelta(hours=3)}
    old = read(db, KO - timedelta(hours=6))
    for table in old["tables"]:
        del table["zones"]  # a reading written before IA-518 does not say every line of its tables
    assert store.write(db, old) is not None
    assert match_stakes_store.block(db, fid, lg.team[2], lg.team[3], **args) is None, "whether the table splits is not known"
    assert "match_stakes" not in built(db, fid, KO).content
    new = read(db, KO - timedelta(hours=5))
    assert store.write(db, {**new, "input_hash": "3" * 64}) is not None
    assert match_stakes_store.block(db, fid, lg.team[2], lg.team[3], **args) is not None


def test_the_score_of_a_match_that_was_abandoned_is_no_result(db: psycopg.Connection[Any], seed: Seed,
                                                             season: tuple[League, dict[int, list[int]]]) -> None:
    """A match abandoned or interrupted keeps the score it had when it stopped: the provider's table does not count it, the table the
    web computes does not, and the engine's proofs cannot rest on it (Northern Premier League, 28-nov-2026: abandoned at 2-3)."""
    lg, games = season
    fid = games[5][1]  # 3 v 2, 1-0
    at = KO - timedelta(hours=6)

    def match() -> Any:
        inputs = store.season_inputs(db, LEAGUE, 2026, at)
        assert inputs is not None
        return next(f for f in inputs.fixtures if f.id == fid)

    def third() -> tuple[int, int, int]:
        table = next(t for t in read(db, at)["tables"] if t["key"] == "season.groups:1")
        row = next(r for r in table["teams"] if r["team"] == lg.team[3])
        return row["puntos"], row["jugados"], row["partidos_restantes"]

    assert match().played and third() == (9, 5, 1)
    for status, group in (("ABD", "cancelled"), ("INT", "live"), ("SUSP", "live"), ("PST", "postponed")):
        db.execute("UPDATE core.fixtures SET status_short = %s, status_group = %s WHERE id = %s", (status, group, fid))
        assert not match().played, status
        assert third() == (6, 4, 2), "a match still to be played, and the points of the ones that counted"
    for status in ("AWD", "WO", "AET", "PEN", "FT"):  # decided off the pitch, or played to the end
        db.execute("UPDATE core.fixtures SET status_short = %s, status_group = 'finished' WHERE id = %s", (status, fid))
        assert match().played and third() == (9, 5, 1), status


def test_the_providers_tables_are_the_ones_of_its_newest_snapshot(db: psycopg.Connection[Any], seed: Seed,
                                                                 season: tuple[League, dict[int, list[int]]]) -> None:
    """The provider answered the groups without their names for two days and then gave them back (AFC Champions League Two, 25 and
    26-nov-2026): read by name, the nameless tables stayed for ever beside the newest ones, with the same clubs."""
    lg, _games = season
    at = KO - timedelta(hours=6)
    lg.table(at - timedelta(days=20), "#1", [(1, 1, 3, 1, None), (2, 2, 1, 1, None), (3, 3, 1, 1, None), (4, 4, 0, 1, None)])
    lg.table(at - timedelta(days=1), "Group A", [(1, 1, 9, 5, None), (3, 2, 9, 5, None), (2, 3, 8, 5, None), (4, 4, 1, 5, None)])
    inputs = store.season_inputs(db, LEAGUE, 2026, at)
    assert inputs is not None and set(inputs.provider) == {"Group A"}, "the table of twenty days ago, under another name, is not the provider's table"
    assert {(r.team, r.points, r.played) for r in inputs.provider["Group A"]} == {
        (lg.team[1], 9, 5), (lg.team[3], 9, 5), (lg.team[2], 8, 5), (lg.team[4], 1, 5)}
    # … and before the newest one was taken, the one of then
    then = store.season_inputs(db, LEAGUE, 2026, at - timedelta(days=10))
    assert then is not None and set(then.provider) == {"#1"}
