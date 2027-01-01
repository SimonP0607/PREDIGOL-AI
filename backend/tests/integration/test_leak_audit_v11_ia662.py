"""``leak-audit-v11`` (IA-662) on a real database: its rules of the table and of the profile catch everything v9's catch, in the same number of checks, and explain the two things v9 takes for a leak
that are not one - the place of a club among those level on points with it, and a match read again by a job that is not the post-match one when its details were in the
store by the packet's moment. v9's rows stay v9's. The transaction is rolled back."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.ai.calendar import local_day
from fbi.ai.packet import PacketBuilder, store_packet
from fbi.intel import leakage
from fbi.intel import leakage_v11 as v11
from tests.integration.conftest import Seed
from tests.integration.tactics_world import AT, KICKOFF, World
from tests.integration.test_competition_context import built, kickoff
from tests.integration.test_competition_tables_asof import championship
from tests.integration.test_competition_tables_asof import packet as table_packet
from tests.integration.test_scenarios_in_the_packet import (
    _table_cases,
    _tie_cases,
    handmade,
    tampered,
)
from tests.integration.test_tactics_in_the_packet import (  # noqa: F401  (the fixture and the cases)
    _cases,
    _rewritten_after_the_moment,
    _second_payload,
    packet,
    world,
)

pytestmark = pytest.mark.integration

TABLE, TABLE_EXPLAINED, PROFILE, PROFILE_EXPLAINED, _PROFILE_HALF_TIME, FORECAST, _FORECAST_EXPLAINED, MEETINGS, _MEETINGS_EXPLAINED = v11.RULE_NAMES


def both(db: psycopg.Connection[Any], at: datetime, run: int = 0) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    """The night of the day of ``at``: v9 and then v11, as the cycle runs them, at the same instant."""
    when = at + timedelta(hours=1, minutes=run)
    return leakage.audit_day(db, day=local_day(at), at=when), v11.audit_day(db, day=local_day(at), at=when)


def nothing(n: int) -> dict[str, Any]:
    return {"checked": n, "violations": 0, "examples": []}


# ── the table ───────────────────────────────────────────────────────────────────


def test_an_honest_table_passes_the_same_checks_as_in_v9_and_each_version_keeps_its_own_rows(db: psycopg.Connection[Any], seed: Seed) -> None:
    _s, match, ko = championship(db, 99881)
    at = ko - timedelta(hours=3)
    store_packet(db, table_packet(db, match, ko), built_at=at)
    old, new = both(db, at)
    assert old[TABLE] == new[TABLE] == nothing(3) and new[TABLE_EXPLAINED] == nothing(0)
    rows = db.execute("SELECT version, rule FROM intel.audit_checks WHERE rule = ANY(%s) ORDER BY id", (list(v11.RULE_NAMES),)).fetchall()
    assert sorted(r[1] for r in rows if r[0] == leakage.VERSION) == sorted([TABLE, PROFILE, FORECAST, MEETINGS]), "v9 wrote its four, once"
    assert [r[1] for r in rows if r[0] == v11.VERSION] == list(v11.RULE_NAMES) and rows[-1][0] == v11.VERSION, "and v11 its nine, after them"


def test_a_place_among_clubs_level_on_points_is_explained_and_one_the_points_do_not_give_is_not(db: psycopg.Connection[Any], seed: Seed) -> None:
    """The six clubs of the round have played two games each and have six points: the provider orders them one to six, and the rules of a competition may order them
    otherwise (IA-495). A side told in another of those six places has the points and the games of the snapshot; told seventh, it does not."""
    _s, match, ko = championship(db, 99882)
    at = ko - timedelta(hours=3)
    got = table_packet(db, match, ko)
    filed = int(got.content["scenarios"]["table"]["home"]["rank_now"])

    def another_of_the_six(c: dict[str, Any]) -> None:
        c["scenarios"]["table"]["home"]["rank_now"] = 6 if filed != 6 else 1

    level = handmade(db, match, tampered(got, another_of_the_six), at)
    old, new = both(db, at)
    assert old[TABLE] == {"checked": 3, "violations": 1, "examples": [level]}, "v9 asks for the provider's own place"
    assert new[TABLE] == nothing(3) and new[TABLE_EXPLAINED] == {"checked": 1, "violations": 0, "examples": [level]}

    def seventh_of_six(c: dict[str, Any]) -> None:
        c["scenarios"]["table"]["home"]["rank_now"] = 7

    beyond = handmade(db, match, tampered(got, seventh_of_six), at + timedelta(minutes=1))
    _old, new = both(db, at, run=1)
    assert new[TABLE] == {"checked": 6, "violations": 1, "examples": [beyond]} and new[TABLE_EXPLAINED]["checked"] == 1


def test_a_place_above_a_club_with_more_points_is_a_violation(db: psycopg.Connection[Any], seed: Seed) -> None:
    s, match, ko = championship(db, 99883)
    at = ko - timedelta(hours=3)
    got = table_packet(db, match, ko)
    table = got.content["scenarios"]["table"]
    side = "home" if int(table["home"]["rank_now"]) != 1 else "away"  # the place the provider files a side at is no explanation to give
    filed = int(table[side]["rank_now"])
    leader = next(t for t in s.team.values() if t not in {int(table["home"]["team_id"]), int(table["away"]["team_id"])})
    db.execute('UPDATE core.standings SET points = points + 3 WHERE competition_season_id = %s AND team_id = %s AND "group" = %s', (s.cs, leader, table["group"]))

    def told(place: int) -> Callable[[dict[str, Any]], None]:
        def change(c: dict[str, Any]) -> None:
            c["scenarios"]["table"][side]["rank_now"] = place
        return change

    above = handmade(db, match, tampered(got, told(1)), at)
    below = handmade(db, match, tampered(got, told(next(n for n in (2, 3) if n != filed))), at + timedelta(minutes=1))
    _old, new = both(db, at)
    assert new[TABLE] == {"checked": 6, "violations": 1, "examples": [above]}, "one club has more points: nobody level on six is first"
    assert new[TABLE_EXPLAINED] == {"checked": 1, "violations": 0, "examples": [below]}


@pytest.mark.parametrize("index", range(4))
def test_v11_catches_every_table_v9_catches(db: psycopg.Connection[Any], seed: Seed, index: int) -> None:
    _s, match, ko = championship(db, 99884 + index)
    at = ko - timedelta(hours=3)
    name, change = _table_cases()[index]
    pid = handmade(db, match, tampered(table_packet(db, match, ko), change), at)
    old, new = both(db, at)
    assert (new[TABLE]["checked"], new[TABLE]["violations"]) == (old[TABLE]["checked"], old[TABLE]["violations"]) and pid in new[TABLE]["examples"], name
    assert new[TABLE_EXPLAINED]["checked"] == 0, name


@pytest.mark.parametrize("index", range(len(_tie_cases())))
def test_v11_catches_every_tie_v9_catches(db: psycopg.Connection[Any], seed: Seed, index: int) -> None:
    _w, f = built(db, seed, 99890 + index)
    at = kickoff(107) - timedelta(hours=3)
    leg = PacketBuilder(db).build(f["r2"], at=at)
    assert leg is not None
    name, change = _tie_cases()[index]
    pid = handmade(db, f["r2"], tampered(leg, change), at)
    old, new = both(db, at)
    assert new[TABLE] == old[TABLE] and new[TABLE]["violations"] >= 1 and pid in new[TABLE]["examples"], name


# ── the profile of how a side plays ──────────────────────────────────────────────────────────


def body(db: psycopg.Connection[Any], seed: Seed, name: str, fixtures: list[int], at: datetime, *, status: int = 200) -> None:
    """A body of the provider's details that names these matches (``/fixtures?ids=a-b``), fetched at ``at``."""
    ids = [str(r[0]) for r in db.execute("SELECT provider_fixture_id FROM core.fixtures WHERE id = ANY(%s) ORDER BY id", (fixtures,)).fetchall()]
    db.execute("INSERT INTO raw.ingestion_payloads (hash, run_id, endpoint, params, fetched_at, http_status, file_path, bytes) "
               "VALUES (%s, %s, '/fixtures', %s::jsonb, %s, %s, 'x', 1)", (name, seed.run_id, json.dumps({"ids": "-".join(ids)}), at, status))


def test_an_honest_profile_passes_the_same_checks_as_in_v9(world: World, db: psycopg.Connection[Any]) -> None:  # noqa: F811
    at = KICKOFF - timedelta(hours=6)
    store_packet(db, packet(db, world), built_at=at)
    old, new = both(db, at)
    assert old[PROFILE] == new[PROFILE] == nothing(14) and new[PROFILE_EXPLAINED] == nothing(0)


@pytest.mark.parametrize("index", range(10))
def test_v11_catches_every_profile_v9_catches(world: World, db: psycopg.Connection[Any], index: int) -> None:  # noqa: F811
    name, change, _exact = _cases(world)[index]
    pid = handmade(db, world.f["U"], tampered(packet(db, world), change), AT)
    old, new = both(db, AT)
    assert new[PROFILE] == old[PROFILE] and pid in new[PROFILE]["examples"], name
    assert new[PROFILE_EXPLAINED]["checked"] == 0, name


def test_a_match_read_again_by_the_post_match_job_is_honest_and_not_even_explained(world: World, db: psycopg.Connection[Any], seed: Seed) -> None:  # noqa: F811
    at = KICKOFF - timedelta(hours=6)
    store_packet(db, packet(db, world), built_at=at)
    late = _second_payload(db, seed)
    _rewritten_after_the_moment(db, world.f["A"], payload=late, asked=late)
    old, new = both(db, at)
    assert old[PROFILE] == new[PROFILE] == nothing(14) and new[PROFILE_EXPLAINED] == nothing(0)


def test_a_match_read_again_by_another_job_is_explained_when_its_details_were_in_the_store_by_the_moment(
        world: World, db: psycopg.Connection[Any], seed: Seed) -> None:  # noqa: F811
    """27 Dec 2026: the loading of new leagues read the details of a past match, the packet cited it, and the same loading read the match again in a larger bundle."""
    at = KICKOFF - timedelta(hours=6)
    pid = store_packet(db, packet(db, world), built_at=at)
    body(db, seed, "first-bundle", [world.f["A"], world.f["B"]], at - timedelta(minutes=3))
    _rewritten_after_the_moment(db, world.f["A"], payload=_second_payload(db, seed), asked=None)
    old, new = both(db, at)
    assert old[PROFILE] == {"checked": 14, "violations": 1, "examples": [pid]}, "v9 knows the re-read of one job"
    assert new[PROFILE] == nothing(14) and new[PROFILE_EXPLAINED] == {"checked": 1, "violations": 0, "examples": [pid]}


def _no_body(db: psycopg.Connection[Any], seed: Seed, w: World, at: datetime) -> None:
    pass


def _a_body_of_after_the_moment(db: psycopg.Connection[Any], seed: Seed, w: World, at: datetime) -> None:
    body(db, seed, "later", [w.f["A"]], at + timedelta(minutes=2))


def _a_body_of_before_the_match(db: psycopg.Connection[Any], seed: Seed, w: World, at: datetime) -> None:
    body(db, seed, "sooner", [w.f["A"]], w.kickoff_of("A") - timedelta(hours=1))


def _a_body_of_other_matches(db: psycopg.Connection[Any], seed: Seed, w: World, at: datetime) -> None:
    body(db, seed, "others", [w.f["B"], w.f["C"]], at - timedelta(minutes=3))


def _a_body_that_failed(db: psycopg.Connection[Any], seed: Seed, w: World, at: datetime) -> None:
    body(db, seed, "failed", [w.f["A"]], at - timedelta(minutes=3), status=500)


def _a_body_of_a_longer_number(db: psycopg.Connection[Any], seed: Seed, w: World, at: datetime) -> None:
    mine = db.execute("SELECT provider_fixture_id FROM core.fixtures WHERE id = %s", (w.f["A"],)).fetchone()
    assert mine is not None
    db.execute("INSERT INTO raw.ingestion_payloads (hash, run_id, endpoint, params, fetched_at, http_status, file_path, bytes) "
               "VALUES ('longer', %s, '/fixtures', %s::jsonb, %s, 200, 'x', 1)", (seed.run_id, json.dumps({"ids": f"{mine[0]}7-1{mine[0]}"}), at - timedelta(minutes=3)))


UNEXPLAINED: list[tuple[str, Callable[[psycopg.Connection[Any], Seed, World, datetime], None]]] = [
    ("no body of the match was ever fetched", _no_body),
    ("the only body is of after the moment", _a_body_of_after_the_moment),
    ("the only body is of before the match was played", _a_body_of_before_the_match),
    ("the body names other matches", _a_body_of_other_matches),
    ("the body was not answered", _a_body_that_failed),
    ("the body names matches whose number contains this one's", _a_body_of_a_longer_number),
]


@pytest.mark.parametrize("index", range(len(UNEXPLAINED)))
def test_events_written_after_the_moment_stay_a_violation_without_a_body_of_before_it(world: World, db: psycopg.Connection[Any], seed: Seed, index: int) -> None:  # noqa: F811
    at = KICKOFF - timedelta(hours=6)
    pid = store_packet(db, packet(db, world), built_at=at)
    name, arrange = UNEXPLAINED[index]
    arrange(db, seed, world, at)
    _rewritten_after_the_moment(db, world.f["A"], payload=_second_payload(db, seed), asked=None)
    _old, new = both(db, at)
    assert new[PROFILE] == {"checked": 14, "violations": 1, "examples": [pid]} and new[PROFILE_EXPLAINED] == nothing(0), name


def test_a_sheet_alone_is_explained_by_when_it_was_first_seen_and_not_when_that_was_after_the_moment(world: World, db: psycopg.Connection[Any], seed: Seed) -> None:  # noqa: F811
    at = KICKOFF - timedelta(hours=6)
    pid = store_packet(db, packet(db, world), built_at=at)
    later = at + timedelta(hours=1)
    db.execute("UPDATE core.fixture_lineups SET fetched_at = %s, payload_hash = %s WHERE fixture_id = %s", (later, _second_payload(db, seed), world.f["A"]))
    _old, new = both(db, at)
    assert new[PROFILE] == nothing(14) and new[PROFILE_EXPLAINED] == {"checked": 1, "violations": 0, "examples": [pid]}, "it was first seen before the match"
    db.execute("ALTER TABLE core.fixture_lineups DISABLE TRIGGER USER")
    db.execute("UPDATE core.fixture_lineups SET first_seen_at = %s WHERE fixture_id = %s", (later, world.f["A"]))
    db.execute("ALTER TABLE core.fixture_lineups ENABLE TRIGGER USER")
    _old, new = both(db, at, run=1)
    assert new[PROFILE] == {"checked": 14, "violations": 1, "examples": [pid]} and new[PROFILE_EXPLAINED] == nothing(0), "a sheet nobody had seen by the moment"
