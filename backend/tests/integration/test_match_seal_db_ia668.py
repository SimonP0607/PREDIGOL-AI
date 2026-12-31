"""IA-668 on a real database: the seal of a match says what its page says, block by block and as of one moment; it is taken in reserve and once more at the last look; and
from the kick-off on the table itself refuses any change of it, whoever asks."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest
from psycopg.types.json import Jsonb

from fbi.api.services import market_probs
from fbi.api.services import reading as reading_service
from fbi.api.services.aftermath import seal
from fbi.chronicle import seal_job
from fbi.market import in_force
from fbi.picks.ideas import store
from tests.integration.conftest import Seed
from tests.integration.helpers import scalar
from tests.integration.test_match_forecast import AT, KO, World, world  # noqa: F401  (the fixture and the data)
from tests.integration.test_one_account_db_ia650 import SOON, told  # noqa: F401
from tests.integration.test_pick_ideas_db_ia635 import Match, match  # noqa: F401
from tests.integration.test_user_narrative import frozen  # noqa: F401

pytestmark = pytest.mark.integration


def look(db: psycopg.Connection[Any], fid: int, at: datetime) -> dict[str, Any]:
    taken = seal_job.look(db, fid, at=at, code_version="prueba")
    assert taken.complete, taken.errors
    return taken.content


def test_the_seal_says_beside_each_price_what_the_page_says(match: Match, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    match.run(AT)
    monkeypatch.setattr(market_probs, "book_in_force", match.houses.book)
    at = KO - timedelta(minutes=6)
    content = look(match.db, match.fid, at)
    quotes = in_force.unify(match.houses.book(match.db, match.fid).quotes)
    page = {(m.unit, s.selection): s for m in market_probs.build(match.db, match.fid, at=at, quotes=quotes).markets.items for s in m.selections}
    said = {(x.unit, x.selection): x for x in seal.lines(content)}
    assert set(said) == set(page) == {("1X2", "Home"), ("1X2", "Draw"), ("1X2", "Away"), ("OU", "Over"), ("OU", "Under")}
    for key, x in said.items():
        assert x.page == pytest.approx(page[key].model.value, abs=5e-5) and x.houses == pytest.approx(page[key].implied.value, abs=5e-5)  # type: ignore[union-attr]
        assert (x.houses_in, x.odds) == (3, page[key].best_odds)
    assert {s["market"]: s["p"] for s in content["stated"]}["1X2"] == {"Home": 5000, "Draw": 2600, "Away": 2400}
    assert content["expects"]["1X2"] == {"outcome": "home", "line": None, "p": 5000}
    assert content["match"]["home"]["name"] and content["match"]["competition"]["id"]
    readings = match.rows("pick_readings")
    assert [(r["id"], r["outcome"]) for r in content["reading"]] == [(r["id"], r["outcome"]) for r in readings] and len(readings) == 1
    assert {(p["idea"], p["state"], p["stands"], p["now"]["p"]) for p in content["picks"]} == {("superior:home", "publicado", True, 5000), ("abierto", "publicado", True, 6200)}
    assert content["chronicle"] == {"none": "sin_cronica"}, "there was none on its page, and that is what is kept"
    assert content["line_ups"] == {"home": {"official": None, "expected": None}, "away": {"official": None, "expected": None}}
    assert content["accounts"]["lines"]["measured_at"].startswith("20") and content["accounts"]["packet"]["id"]


def test_it_keeps_the_chronicle_of_the_page_and_whom_it_said_was_out(db: psycopg.Connection[Any], told: int, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    monkeypatch.setenv(reading_service.OUTLOOK_SWITCH, "on")
    content = look(db, told, SOON - timedelta(minutes=5))
    shown = reading_service.narrative_for(db, reading_service.reading_basis(db, told, at=SOON - timedelta(minutes=5)), preview=False)
    assert shown is not None and (content["chronicle"]["version"], content["chronicle"]["written_at"]) == (shown.version, shown.written_at.isoformat())
    assert content["chronicle"]["sentences"] == sum(len(s.sentences) for s in shown.es)
    out = {a["id"]: a for a in content["absences"]}
    assert set(out) == {9001, 9002} and out[9001]["name"] and all(a["side"] == "home" and a["from"] == ["informe"] for a in out.values())


def test_a_block_that_cannot_be_read_says_so_and_the_rest_is_kept(match: Match, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    monkeypatch.setattr(market_probs, "book_in_force", match.houses.book)
    match.run(AT)

    def broken(conn: psycopg.Connection[Any], *_: Any, **__: Any) -> None:
        conn.execute("SELECT 1 / 0")

    monkeypatch.setattr(store, "held", broken)
    taken = seal_job.look(match.db, match.fid, at=KO - timedelta(minutes=6), code_version="prueba")
    assert not taken.complete and seal.is_missing(taken.content["picks"]) and "DivisionByZero" in taken.errors[0]
    assert len(list(seal.lines(taken.content))) == 5 and taken.content["reading"] and not seal.is_missing(taken.content["chronicle"])


# ── the pass ────────────────────────────────────────────────────────────────────────────────────

def clocked(*moments: datetime) -> Callable[[], datetime]:
    left = list(moments)
    return lambda: left.pop(0) if len(left) > 1 else left[0]


def content(what: str) -> dict[str, Any]:
    return seal.whole_sheet({**{key: [] for key in seal.BLOCKS}, "match": {"dice": what}})


@pytest.fixture()
def soon(db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch) -> tuple[int, datetime]:  # noqa: F811
    """A match of today by the clock of the database, which is the one that says when a seal is closed; ``look`` says at what moment it looked."""
    fid = world.fixture()
    kickoff = datetime.now(UTC).replace(microsecond=0) + timedelta(minutes=45)
    db.execute("UPDATE core.fixtures SET kickoff_at = %s WHERE id = %s", (kickoff, fid))
    db.execute("INSERT INTO ai.match_packets (fixture_id, packet_version, as_of, built_at, packet_hash, content, missing) VALUES (%s, 'packet-v8', %s, %s, %s, %s, '{}')",
               (fid, kickoff - timedelta(hours=2), kickoff - timedelta(hours=2), "b" * 64, Jsonb({"fixture": {}})))
    monkeypatch.setattr(seal_job, "look", lambda conn, fixture_id, *, at, code_version, catalogue: seal_job.Taken(content(at.isoformat()), True))
    return fid, kickoff


def kept(db: psycopg.Connection[Any], fid: int) -> list[Any]:
    return db.execute("SELECT content->'match'->>'dice', first_sealed_at, sealed_at, looks, complete FROM intel.match_seals WHERE fixture_id = %s ORDER BY kickoff_at", (fid,)).fetchall()


def a_pass(db: psycopg.Connection[Any], at: datetime) -> seal_job.Report:
    return seal_job.run_pass(db, code_version="prueba", clock=lambda: at, commit=False)


def test_a_match_is_sealed_in_reserve_and_once_more_at_the_last_look(db: psycopg.Connection[Any], soon: tuple[int, datetime]) -> None:
    fid, kickoff = soon
    first, last = kickoff - timedelta(minutes=44), kickoff - timedelta(minutes=7)
    assert a_pass(db, kickoff - timedelta(minutes=51)).due == 0, "it is too soon"
    assert (a_pass(db, first).sealed, a_pass(db, first + timedelta(minutes=2)).due, a_pass(db, kickoff - timedelta(minutes=9)).due) == (1, 0, 0)
    assert kept(db, fid) == [(first.isoformat(), first, first, 1, True)]
    done = a_pass(db, last)
    assert (done.sealed, done.last, done.holes, done.failed) == (1, 1, 0, 0)
    assert kept(db, fid) == [(last.isoformat(), first, last, 2, True)], "the last look takes the place of the one in reserve"
    assert a_pass(db, last + timedelta(minutes=2)).due == 0 and a_pass(db, kickoff).due == 0


def test_a_match_whose_kick_off_moves_has_a_seal_of_the_new_one(db: psycopg.Connection[Any], soon: tuple[int, datetime]) -> None:
    fid, kickoff = soon
    a_pass(db, kickoff - timedelta(minutes=5))
    later = kickoff + timedelta(minutes=30)
    db.execute("UPDATE core.fixtures SET kickoff_at = %s WHERE id = %s", (later, fid))
    assert a_pass(db, later - timedelta(minutes=6)).sealed == 1
    assert [r[2] for r in kept(db, fid)] == [kickoff - timedelta(minutes=5), later - timedelta(minutes=6)], "and the one of before stays as it was"


def test_a_seal_with_a_hole_is_taken_again_and_never_takes_the_place_of_a_whole_one(db: psycopg.Connection[Any], soon: tuple[int, datetime], monkeypatch: pytest.MonkeyPatch) -> None:
    fid, kickoff = soon
    whole = {"yes": False}
    monkeypatch.setattr(seal_job, "look", lambda conn, fixture_id, *, at, code_version, catalogue: seal_job.Taken(content(at.isoformat()), whole["yes"], ("una parte no se leyó",)))
    done = a_pass(db, kickoff - timedelta(minutes=7))
    assert (done.sealed, done.holes, done.errors) == (1, 1, ["una parte no se leyó"])
    whole["yes"] = True
    assert a_pass(db, kickoff - timedelta(minutes=5)).sealed == 1 and kept(db, fid)[0][2:] == (kickoff - timedelta(minutes=5), 2, True)
    holed = seal_job.Taken(content("con un hueco"), False)
    assert seal_job.keep(db, fid, kickoff, holed, at=kickoff - timedelta(minutes=3), code_version="prueba") is None and kept(db, fid)[0][3] == 2


def test_a_pass_that_is_late_leaves_the_rest_to_the_next_one_and_says_which_it_missed(db: psycopg.Connection[Any], soon: tuple[int, datetime]) -> None:
    fid, kickoff = soon
    late = seal_job.run_pass(db, code_version="prueba", clock=clocked(kickoff - timedelta(minutes=2), kickoff), commit=False)
    assert (late.due, late.sealed, late.failed) == (1, 0, 1) and "empezó" in late.errors[0] and kept(db, fid) == []
    spent = iter([0.0, seal_job.SECONDS + 1])
    left = seal_job.run_pass(db, code_version="prueba", clock=lambda: kickoff - timedelta(minutes=2), timer=lambda: next(spent), commit=False)
    assert (left.due, left.left, left.sealed) == (1, 1, 0)


@pytest.mark.parametrize("change", ["UPDATE intel.match_seals SET content = '{\"otra\": 1}'", "UPDATE intel.match_seals SET sealed_at = sealed_at", "DELETE FROM intel.match_seals"])
def test_once_the_match_has_started_nobody_changes_its_seal(db: psycopg.Connection[Any], world: World, change: str) -> None:  # noqa: F811
    fid = world.fixture()
    assert datetime.now(UTC) > KO, "a match of these tests has started long ago by the clock of the database"
    assert seal_job.keep(db, fid, KO, seal_job.Taken(content("antes"), True), at=KO - timedelta(minutes=5), code_version="prueba")
    with pytest.raises(psycopg.errors.IntegrityConstraintViolation), db.transaction():
        db.execute(change)
    assert scalar(db.execute("SELECT content->'match'->>'dice' FROM intel.match_seals")) == "antes"


def test_a_seal_is_of_before_the_kick_off_or_it_is_not_one(db: psycopg.Connection[Any], world: World) -> None:  # noqa: F811
    with pytest.raises(psycopg.errors.CheckViolation), db.transaction():
        seal_job.keep(db, world.fixture(), KO, seal_job.Taken(content("tarde"), True), at=KO, code_version="prueba")


def test_a_match_with_no_packet_has_nothing_to_seal(db: psycopg.Connection[Any], soon: tuple[int, datetime]) -> None:
    fid, kickoff = soon
    db.execute("SET LOCAL fbi.ai_maintenance = 'on'")
    db.execute("DELETE FROM ai.match_packets WHERE fixture_id = %s", (fid,))
    assert a_pass(db, kickoff - timedelta(minutes=5)).due == 0
