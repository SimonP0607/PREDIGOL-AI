"""IA-639 in a real database: what a match decides reaches it on time. A result enters, the scenarios engine steps an hour later and a match
of the same league kicks off in between: the cycle of the AI reads the season's proofs again - no model, no simulation - and the packet
carries them, so its chronicle does not lose what each side plays for nor its page the table of combinations.

Pinned here: only the cycle's builder does it and only while it has seconds left; once for a season, not once a match; never for a match
that is in no table, nor when the newest reading is already the season's; a failure leaves the packet without the block, as before; the
readers of the probabilities never see such a reading; and a packet that differs from the stored one only in which reading of the engine it
took is the stored one. And that a match about to start, with few matches left of its table, has its packet built again when a result enters:
until then its table would ask for the result of a match that has ended.

The transaction is rolled back."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any, cast

import psycopg
import pytest

import fbi.ai.cycle as cy
from fbi.ai import match_stakes, match_stakes_store, stakes_facts
from fbi.ai import packet as packets
from fbi.ai.config import AiSettings
from fbi.ai.cycle import run_analysis_cycle
from fbi.ai.match_stakes_store import Budget
from fbi.ai.usage import UsageLedger, shared
from fbi.api.services import match_intelligence_v2
from fbi.api.services import reading as reading_service
from fbi.chronicle import inputs as chronicle_inputs
from fbi.chronicle import review_v2
from fbi.competitions import scenario_store as store
from tests.integration.conftest import Seed
from tests.integration.test_ai_decision_layer import Savepoints
from tests.integration.test_combinations_ia525 import KO, LEAGUE, season
from tests.integration.test_packet_settled_ia347 import WEEK, League

__all__ = ["season"]

pytestmark = pytest.mark.integration

AT = KO - timedelta(hours=3)
READ = KO - timedelta(hours=6)
Season = tuple[League, dict[int, list[int]]]


@pytest.fixture(autouse=True)
def _engine_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(store.SWITCH, "shadow")
    monkeypatch.setattr(packets, "_reused_at", {})


def step(db: psycopg.Connection[Any], at: datetime) -> int | None:
    """The engine's own step for the season, without its simulation (no model in a test)."""
    got = store.read_season(db, LEAGUE, 2026, at=at, simulate=False)
    assert got is not None
    return store.write(db, got)


def packet_of(db: psycopg.Connection[Any], fid: int, budget: Budget | None, *, at: datetime = AT) -> packets.Packet:
    got = packets.PacketBuilder(db, proofs=budget).build(fid, at=at)
    assert got is not None
    return got


def readings(db: psycopg.Connection[Any], cs: int) -> list[tuple[int, bool]]:
    """Each reading kept of the season, and whether it is one of the proofs alone."""
    return [(int(i), bool(p)) for i, p in db.execute(
        f"SELECT id, reading ? '{store.PROOFS_ONLY}' FROM {store.TABLE} WHERE competition_season_id = %s ORDER BY id", (cs,)).fetchall()]


def a_result_enters(db: psycopg.Connection[Any], fid: int, home: int, away: int) -> None:
    """The match was played the day before and its result is recorded an hour after the engine's reading."""
    db.execute("UPDATE core.fixtures SET kickoff_at = %s, status_short = 'FT', status_group = 'finished' WHERE id = %s", (KO - timedelta(days=1), fid))
    db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, settled_at) VALUES (%s, %s, %s, %s)",
               (fid, home, away, READ + timedelta(hours=1)))


def test_a_result_enters_and_the_match_still_says_what_it_decides(db: psycopg.Connection[Any], seed: Seed, season: Season) -> None:
    lg, games = season
    sixth, mine, fourth = games[5]
    first = step(db, READ)
    a_result_enters(db, sixth, 1, 0)  # 6 beats 1: 6 has 8 points, 1 stays on 7
    assert "match_stakes" not in packet_of(db, mine, None).content, "without a budget, as before: the reading is of another season"
    assert readings(db, lg.cs) == [(first, False)], "and nothing is written"

    budget = Budget()
    got = packet_of(db, mine, budget)
    block = got.content["match_stakes"]
    kept = readings(db, lg.cs)
    assert budget.made == 1 and [p for _, p in kept] == [False, True] and block["reading"] == kept[1][0]
    assert block["computed_at"] == AT.isoformat() and 0 < budget.seconds < match_stakes_store.CYCLE_SECONDS
    assert (block["home"]["team"], block["home"]["left"], block["pending"]) == (lg.team[2], 1, 2)

    # the page's table of combinations is of that very reading: a win is enough for 3 now, and with a draw only 4 is still to be seen - 6 and 1
    # have finished
    packets.store_packet(db, got, built_at=got.as_of)
    page = reading_service.match_reading(db, mine, preview=True, at=KO - timedelta(hours=1)).data
    assert page is not None and page.combinations is not None and page.combinations.away is not None
    assert [(r.state, r.points, [(x.team.id, x.points, x.left) for x in r.rivals]) for r in page.combinations.away.objectives[0].results] == [
        ("in", None, []), ("others", 7, [(lg.team[4], 6, 1)]), ("out", None, [])]

    # the other match of the round finds them made: one reading a season, not one a match
    again = packet_of(db, fourth, budget)
    assert again.content["match_stakes"]["reading"] == block["reading"] and budget.made == 1 and len(readings(db, lg.cs)) == 2


def test_a_cycle_brings_the_seconds_and_says_how_many_seasons_it_read(db: psycopg.Connection[Any], seed: Seed, season: Season) -> None:
    lg, games = season
    sixth, mine, fourth = games[5]
    step(db, READ)
    a_result_enters(db, sixth, 1, 0)
    db.execute("UPDATE core.competitions SET is_tracked = true WHERE id = %s", (lg.comp,))
    conn: Any = Savepoints(db)
    report = run_analysis_cycle(conn, at=AT, settings=AiSettings(mode="shadow"), ledger=UsageLedger(shared(conn._conn)), only_fixtures=[mine, fourth])
    assert report.errors == [] and (report.counts["packets"], report.counts["stakes_read"]) == (2, 1)
    kept = db.execute("SELECT fixture_id, content->'match_stakes'->>'reading' FROM ai.match_packets WHERE fixture_id = ANY(%s)", ([mine, fourth],)).fetchall()
    assert {int(f) for f, _ in kept} == {mine, fourth} and {str(r) for _, r in kept} == {str(readings(db, lg.cs)[-1][0])}
    # nothing entered since: the next cycle reads no season, and does not say it did
    report = run_analysis_cycle(conn, at=AT + timedelta(minutes=70), settings=AiSettings(mode="shadow"), ledger=UsageLedger(shared(conn._conn)),
                                only_fixtures=[mine, fourth])
    assert report.counts["packets"] == 2 and "stakes_read" not in report.counts and len(readings(db, lg.cs)) == 2


def test_the_engines_next_step_reads_the_whole_season_once(db: psycopg.Connection[Any], seed: Seed, season: Season) -> None:
    lg, games = season
    step(db, READ)
    a_result_enters(db, games[5][0], 1, 0)
    packet_of(db, games[5][1], Budget())
    whole = step(db, KO - timedelta(hours=2))
    assert whole is not None and [p for _, p in readings(db, lg.cs)] == [False, True, False], "its own reading, with what the proofs alone lack"
    assert step(db, KO - timedelta(hours=2)) is None, "and once: its inputs are those of the newest one"
    budget = Budget()
    assert packet_of(db, games[5][1], budget, at=KO - timedelta(hours=1)).content["match_stakes"]["reading"] == whole and budget.made == 0


@pytest.mark.parametrize(("spent", "switch"), [(True, "shadow"), (False, "off")])
def test_without_seconds_or_with_the_engine_off_nothing_is_read(db: psycopg.Connection[Any], seed: Seed, season: Season,
                                                               monkeypatch: pytest.MonkeyPatch, spent: bool, switch: str) -> None:
    lg, games = season
    step(db, READ)
    a_result_enters(db, games[5][0], 1, 0)
    monkeypatch.setenv(store.SWITCH, switch)
    budget = Budget(seconds=0.0) if spent else Budget()
    assert "match_stakes" not in packet_of(db, games[5][1], budget).content
    assert budget.made == 0 and [p for _, p in readings(db, lg.cs)] == [False]


def test_a_match_in_no_table_and_one_the_newest_reading_says_nothing_of_ask_for_nothing(db: psycopg.Connection[Any], seed: Seed,
                                                                                       season: Season) -> None:
    lg, games = season
    final = lg.match(lg.cs, "Final", 3, 4, KO, "scheduled")
    db.execute("UPDATE core.fixtures SET created_at = %s WHERE id = %s", (KO - 60 * WEEK, final))
    budget = Budget()
    assert "match_stakes" not in packet_of(db, final, budget).content and readings(db, lg.cs) == [], "a knock-out match is in no table"
    step(db, READ)
    assert "match_stakes" not in packet_of(db, final, budget).content
    assert budget.made == 0 and len(readings(db, lg.cs)) == 1
    # a match nobody reads one by one yet: it kicks off after the days the proofs look ahead
    far = KO - store.PROOFS_AHEAD - timedelta(hours=1)
    a_result = games[4][0]
    db.execute("UPDATE core.fixture_results SET settled_at = %s WHERE fixture_id = %s", (far - timedelta(minutes=5), a_result))
    assert "match_stakes" not in packet_of(db, games[5][1], budget, at=far).content and budget.made == 0


def test_a_season_with_no_reading_at_all_is_read_too(db: psycopg.Connection[Any], seed: Seed, season: Season) -> None:
    lg, games = season
    budget = Budget()
    block = packet_of(db, games[5][1], budget).content["match_stakes"]
    assert budget.made == 1 and readings(db, lg.cs) == [(block["reading"], True)]


def test_what_fails_leaves_the_packet_without_the_block_and_the_transaction_alive(db: psycopg.Connection[Any], seed: Seed, season: Season,
                                                                                 monkeypatch: pytest.MonkeyPatch) -> None:
    lg, games = season
    step(db, READ)
    a_result_enters(db, games[5][0], 1, 0)

    def broken(_: object) -> dict[str, Any]:
        db.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (990639, 'Half done')")
        raise RecursionError("too deep")

    monkeypatch.setattr(store, "compute", broken)
    budget = Budget()
    got = packet_of(db, games[5][1], budget)
    assert "match_stakes" not in got.content and "fixture" in got.content and budget.made == 0
    assert db.execute("SELECT count(*) FROM core.teams WHERE provider_team_id = 990639").fetchone() == (0,), "undone, and the packet goes on"
    assert [p for _, p in readings(db, lg.cs)] == [False]


def _stakes(db: psycopg.Connection[Any], cs: int) -> Any:
    return stakes_facts.READING_SQL, {"cs": cs, "at": KO, "since": KO - timedelta(days=3)}


def _private(db: psycopg.Connection[Any], cs: int) -> Any:
    return match_intelligence_v2.SCENARIOS_SQL, {"cs": cs, "at": KO, "since": KO - timedelta(days=3)}


def _chronicle(db: psycopg.Connection[Any], cs: int) -> Any:
    return chronicle_inputs.SCENARIOS_SQL, {"cs": cs, "at": KO, "since": KO - timedelta(days=3)}


def _review(db: psycopg.Connection[Any], cs: int) -> Any:
    return review_v2.AFTER_SQL, {"cs": cs, "at": KO, "after": READ + timedelta(minutes=30)}


@pytest.mark.parametrize("reader", [_stakes, _private, _chronicle, _review])
def test_whoever_reads_the_probabilities_never_takes_the_proofs_alone(db: psycopg.Connection[Any], seed: Seed, season: Season,
                                                                     reader: Callable[[psycopg.Connection[Any], int], Any]) -> None:
    lg, games = season
    step(db, READ)
    a_result_enters(db, games[5][0], 1, 0)
    packet_of(db, games[5][1], Budget())
    assert [p for _, p in readings(db, lg.cs)] == [False, True]
    sql, params = reader(db, lg.cs)
    row = db.execute(sql, params).fetchone()
    if reader is _review:  # the first of the engine's own after the match: there is none yet
        assert row is None
        whole = step(db, KO - timedelta(hours=1))
        assert whole is not None
        row = db.execute(sql, params).fetchone()
        assert row is not None and row[0]["at"] == (KO - timedelta(hours=1)).isoformat()
    assert row is not None and store.PROOFS_ONLY not in row[0]


def test_a_packet_that_only_changed_its_reading_is_the_stored_one(db: psycopg.Connection[Any], seed: Seed, season: Season,
                                                                 monkeypatch: pytest.MonkeyPatch) -> None:
    """The engine writes a reading whenever a match of the season kicks off or its model learns a result, with the same things proved. With
    ``FBI_PACKET_STORE_STABLE`` on (production's), that is no new packet of every match of the league."""
    _lg, games = season
    fid = games[5][1]
    monkeypatch.setenv(packets.STABLE_STORE_SWITCH, "on")
    one = step(db, READ)
    kept = packets.store_packet(db, packet_of(db, fid, None), built_at=AT)
    db.execute("UPDATE core.fixtures SET kickoff_at = %s WHERE id = %s", (KO + timedelta(days=9), games[5][2]))  # out of the matches read one by one
    two = step(db, KO - timedelta(hours=5))
    assert two is not None and two != one
    later = packet_of(db, fid, None, at=AT + timedelta(minutes=30))
    assert later.content["match_stakes"]["reading"] == two
    assert packets.store_packet(db, later, built_at=later.as_of) == kept, "the same proofs: nothing new to keep"
    # a result that changes nothing this match says of itself changes the proofs, and the page's table is read from them: it is a new packet
    db.execute("UPDATE core.fixture_results SET goals_home = 4 WHERE fixture_id = %s", (games[1][0],))
    assert step(db, KO - timedelta(hours=4)) is not None
    other = packet_of(db, fid, None, at=AT + timedelta(minutes=45))
    assert other.content["match_stakes"]["proofs"] != later.content["match_stakes"]["proofs"]
    assert packets.store_packet(db, other, built_at=other.as_of) != kept


class _Builder:
    """Counts the builds the cycle asks for; builds nothing (``_free`` stops there)."""

    def __init__(self) -> None:
        self.calls: list[datetime] = []

    def build(self, fixture_id: int, *, at: datetime, extra_keys: Any = None) -> None:
        self.calls.append(at)


def _turn(db: psycopg.Connection[Any], fid: int, builder: _Builder, *, at: datetime, built: datetime, kickoff: datetime = KO) -> cy.CycleReport:
    """One cycle's look at the match, whose newest packet was built at ``built``."""
    report = cy.CycleReport()
    settled = cy.results_read(db, [(fid, kickoff)], at=at).get(fid)
    cy._free(db, cast(Any, None), report, fid, kickoff, [], cast(Any, builder), {fid: built}, at=at, settled=settled)
    return report


def test_a_match_about_to_start_is_built_again_when_a_result_of_its_league_enters(db: psycopg.Connection[Any], seed: Seed, season: Season) -> None:
    _lg, games = season
    sixth, mine, _fourth = games[5]
    step(db, READ)
    built = KO - timedelta(hours=2, minutes=30)
    packets.store_packet(db, packet_of(db, mine, None, at=built), built_at=built)
    builder = _Builder()
    first = built + timedelta(minutes=15)
    assert _turn(db, mine, builder, at=first, built=built).counts["packets_not_due"] == 1 and builder.calls == [], "nothing entered: its hour"

    db.execute("UPDATE core.fixtures SET kickoff_at = %s, status_short = 'FT', status_group = 'finished' WHERE id = %s", (KO - timedelta(hours=5), sixth))
    db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, settled_at) VALUES (%s, 1, 0, %s)",
               (sixth, built + timedelta(minutes=20)))
    assert _turn(db, mine, builder, at=first, built=built).counts["packets_not_due"] == 1, "a result recorded after the cycle's moment is not known"
    second = built + timedelta(minutes=30)
    report = _turn(db, mine, builder, at=second, built=built)
    assert report.counts["packets_result_entered"] == 1 and builder.calls == [second], "half an hour into its hour, and it is built again"
    assert _turn(db, mine, builder, at=second + timedelta(minutes=15), built=second).counts["packets_not_due"] == 1, "once for a result"
    # past its hour it is built as before, and not counted as a result's
    report = _turn(db, mine, builder, at=built + timedelta(minutes=61), built=built)
    assert report.counts["packets_result_entered"] == 0 and len(builder.calls) == 2


def test_a_match_that_is_not_near_or_says_nothing_of_what_it_decides_keeps_its_cadence(db: psycopg.Connection[Any], seed: Seed, season: Season,
                                                                                       monkeypatch: pytest.MonkeyPatch) -> None:
    _lg, games = season
    mine = games[5][1]
    built = KO - timedelta(hours=2, minutes=30)
    at = built + timedelta(minutes=30)
    db.execute("UPDATE core.fixture_results SET settled_at = %s WHERE fixture_id = %s", (built + timedelta(minutes=5), games[4][0]))
    packets.store_packet(db, packet_of(db, mine, None, at=built), built_at=built)
    assert cy.results_read(db, [(mine, KO)], at=at) == {}, "no reading: the packet says nothing a result could change"
    step(db, built)
    packets.store_packet(db, packet_of(db, mine, None, at=built + timedelta(minutes=1)), built_at=built + timedelta(minutes=1))
    assert cy.results_read(db, [(mine, KO)], at=at) == {mine: built + timedelta(minutes=5)}
    assert cy.results_read(db, [(mine, at + cy.STAKES_NEAR + timedelta(minutes=1))], at=at) == {}, "hours away, its table will bring it"
    monkeypatch.setattr(match_stakes, "RUN_IN", 0)
    assert cy.results_read(db, [(mine, KO)], at=at) == {}, "with many matches left, a result decides nothing of it yet"
    monkeypatch.setattr(cy, "RESULTS_SQL", "SELECT no_such_column FROM ai.match_packets")
    assert cy.results_read(db, [(mine, KO)], at=at) == {}, "a failed read leaves every match on its cadence"
    assert db.execute("SELECT count(*) FROM ai.match_packets WHERE fixture_id = %s", (mine,)).fetchone() == (2,), "and undoes nothing"
