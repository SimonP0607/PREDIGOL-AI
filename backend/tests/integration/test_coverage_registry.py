"""RP-5.3 (IA-237) on a built world and the real schema: the register of research (``ai.research_coverage``, revision 0186).

The world is the one of ``test_ai_research_requests`` (six matches on 1 Aug 2032, F1..F6 two to thirteen hours from kick-off; F6 without a
candidate and asking for research) plus two matches with a market that no pass ever reaches: F8, which kicks off five minutes after the first
cycle, and F9, postponed. Three real cycles run - the first passes (no place among the day's searches), the pre passes of F5 and F6 (searched)
and the final pass of F6 - and what is held:

    off        nothing changes: no key in any pass, no row, no count of the cycle
    on         each pass keeps why it did not read the web; each pass gets its row and so does each match with a market that kicked off
               without one; the day says every match with a market has a row, how many were searched and why not the others
    safe       the writer is idempotent, the table refuses a change or a row that contradicts itself, and a failure of the register never
               stops the cycle
    the owner  the private route answers the day (403 to a reader); the report says the same

No network and no key: the model is ``FakeProvider``, the search a function. One transaction, rolled back.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import timedelta
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient
from scripts import ia_research_coverage as report_script

from fbi.ai import coverage_registry as reg
from fbi.ai import gates
from fbi.ai.calendar import local_day
from fbi.ai.evidence import EvidenceIn, store
from fbi.api.app import create_app
from fbi.api.deps import get_db
from fbi.core.clock import FrozenClock, SystemClock, set_clock
from tests.integration.helpers import scalar
from tests.integration.signed_in import SAME_SITE, signed_in

from .conftest import Seed
from .test_ai_decision_layer import Savepoints
from .test_ai_research_requests import (
    FINAL,
    PRE,
    Web,
    asker,
    config,
    cycle,
    match_without_a_candidate,
    pass_counts,
)
from .test_daily_records import AT, World

pytestmark = pytest.mark.integration
DAY = local_day(AT)
SETTINGS = {"max_web_first": 0, "max_web_pre": 2}
"""No place among the day's searches at the first pass; two at the pre pass."""


@pytest.fixture()
def world(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> Iterator[World]:
    monkeypatch.delenv(reg.SWITCH, raising=False)
    w = World(db, seed)
    season = scalar(db.execute("SELECT competition_season_id FROM core.fixtures WHERE id = %s", (w.fixtures["F1"],)))
    for n, (name, lead, status) in enumerate((("F8", timedelta(minutes=5), "scheduled"), ("F9", timedelta(hours=3), "postponed"))):
        teams = [scalar(db.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (%s, %s) RETURNING id",
                                   (974900 + 2 * n + k, f"{name}-{side}"))) for k, side in enumerate("HA")]
        w.fixtures[name] = scalar(db.execute(
            "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, status_short, "
            "status_group) VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id",
            (7349100 + n, season, teams[0], teams[1], AT + lead, "PST" if status == "postponed" else "NS", status)))
        w.price(name, "2.30", AT - timedelta(minutes=30))
    yield w
    set_clock(SystemClock())


def rows(db: psycopg.Connection[Any], fixture: int | None = None) -> list[tuple[Any, ...]]:
    return db.execute("SELECT fixture_id, pass, level, searched, reason, searches, sources_read, facts FROM ai.research_coverage "
                      "WHERE %s::bigint IS NULL OR fixture_id = %s ORDER BY at, fixture_id, id", (fixture, fixture)).fetchall()


def three_cycles(db: psycopg.Connection[Any], world: World) -> tuple[Any, Any, Any]:
    """The first passes, the pre passes of F5 and F6 and the final pass of F6, as the worker runs them."""
    conn: Any = Savepoints(db)
    f6 = match_without_a_candidate(world)
    model, web = asker(f6), Web()
    settings = config(**SETTINGS)
    reports = []
    for at in (AT, PRE, FINAL):
        set_clock(FrozenClock(at + timedelta(minutes=1)))  # as on the server: the passes of a cycle end after the cycle's own instant
        reports.append(cycle(conn, at=at, model=model, search=web, settings=settings))
    return reports[0], reports[1], reports[2]


# ── off ──────────────────────────────────────────────────────────────────────────────────────────────


def test_off_by_default_the_cycle_writes_what_it_always_wrote_and_the_register_stays_empty(db: psycopg.Connection[Any], world: World) -> None:
    first, pre, final = three_cycles(db, world)
    assert first.status == pre.status == final.status == "ok", (first.errors, pre.errors, final.errors)
    assert rows(db) == []
    for report in (first, pre, final):
        assert not [k for k in report.counts if k.startswith("coverage_")]
    noted = db.execute("SELECT count(*) FROM ai.fixture_passes p, jsonb_object_keys(p.counts) k WHERE k LIKE %s", (reg.NOTE_PREFIX + "%",)).fetchone()
    assert noted == (0,), "no pass keeps a key of the register while it is off"
    day = reg.day_of(db, day=DAY, at=FINAL)
    assert day.with_market == 7 and day.with_row == 0 and len(day.missing) == 7 and not day.complete, "the indicator sees what is missing"


# ── on ───────────────────────────────────────────────────────────────────────────────────────────────


def test_on_every_pass_and_every_match_with_a_market_gets_its_row(db: psycopg.Connection[Any], world: World,
                                                                 monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(reg.SWITCH, "on")
    first, pre, final = three_cycles(db, world)
    assert first.status == pre.status == final.status == "ok", (first.errors, pre.errors, final.errors)
    f = world.fixtures

    # each pass kept its own reason, and the cycles counted what they wrote
    assert pass_counts(db, f["F1"], "first")["search_reason_sin_cupo"] == 1
    assert pass_counts(db, f["F6"], "final")["search_reason_pasada_sin_busqueda"] == 1
    assert not [k for k in pass_counts(db, f["F6"], "pre") if k.startswith(reg.NOTE_PREFIX)], "the pass that read the web keeps no reason"
    assert (first.counts["coverage_passes"], first.counts["coverage_not_searched"]) == (6, 6) and "coverage_none" not in first.counts
    assert (pre.counts["coverage_passes"], pre.counts["coverage_none"], pre.counts["coverage_searched"], pre.counts["coverage_not_searched"]) == (2, 2, 2, 2)
    assert (final.counts["coverage_passes"], final.counts["coverage_not_searched"]) == (1, 1)

    # the six first passes: no place among the day's searches
    for name in ("F1", "F2", "F3", "F4", "F5", "F6"):
        assert rows(db, f[name])[0] == (f[name], "first", "C", False, "sin_cupo", 0, 0, {}), name
    # the pre passes that read the web: F5 three levels and nothing found; F6 the two levels of what it asked for, and what was found
    assert rows(db, f["F5"])[1][:6] == (f["F5"], "pre", "C", True, None, 3) and rows(db, f["F5"])[1][7] == {}
    f6 = rows(db, f["F6"])
    assert [r[1] for r in f6] == ["first", "pre", "final"]
    assert f6[1][:6] == (f["F6"], "pre", "C", True, None, 2) and f6[1][7] == {"injury": 1}, "the absence the search found, by its category"
    assert f6[1][6] == pass_counts(db, f["F6"], "pre")["web_read"], "the pages the pass counted"
    assert f6[2] == (f["F6"], "final", "C", False, "pasada_sin_busqueda", 0, 0, {})
    # the two matches with a market that no pass reached
    assert rows(db, f["F8"]) == [(f["F8"], "none", "C", False, "sin_pasada", 0, 0, {})]
    assert rows(db, f["F9"]) == [(f["F9"], "none", "C", False, "aplazado_o_cancelado", 0, 0, {})]
    assert rows(db, f["F7"]) == [], "tomorrow's match has not kicked off and has had no pass: nothing to say yet"

    # the day: every match with a market that has kicked off has its row
    day = reg.day_of(db, day=DAY, at=FINAL)
    assert (day.with_market, day.with_row, day.missing, day.complete) == (7, 7, (), True), "F6 has not kicked off: it is not asked for yet"
    assert len(day.matches) == 8 and day.searched == 2 and day.by_level() == {"C": (8, 2)}
    assert day.by_reason() == {"aplazado_o_cancelado": 1, "sin_cupo": 4, "sin_pasada": 1}
    searched = {m.fixture_id: m for m in day.matches if m.searched}
    assert set(searched) == {f["F5"], f["F6"]} and searched[f["F6"]].facts == {"injury": 1} and searched[f["F6"]].searches == 2
    assert searched[f["F6"]].reasons == ("sin_cupo", "pasada_sin_busqueda") and searched[f["F6"]].searched_at is not None


def test_the_writer_is_idempotent_and_the_table_refuses_a_change_or_a_row_that_contradicts_itself(
        db: psycopg.Connection[Any], world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(reg.SWITCH, "on")
    three_cycles(db, world)
    before = rows(db)
    assert len(before) == 11, "six first passes, two pre, one final and the two matches without a pass"
    assert reg.record(db, at=FINAL) == {} and reg.pending(db, at=FINAL, days=(DAY - timedelta(days=1), DAY)) == []
    assert rows(db) == before
    assert scalar(db.execute("SELECT count(DISTINCT version) FROM ai.research_coverage WHERE version = %s", (reg.VERSION,))) == 1

    f1 = world.fixtures["F1"]
    for statement in ("UPDATE ai.research_coverage SET searched = true, reason = NULL WHERE fixture_id = %s",
                      "DELETE FROM ai.research_coverage WHERE fixture_id = %s"):
        with pytest.raises(psycopg.Error), db.transaction():
            db.execute(statement, (f1,))
    insert = ("INSERT INTO ai.research_coverage (fixture_id, day, pass, level, kickoff_at, at, searched, reason, searches, sources_read, facts, "
              "version, recorded_at) VALUES (%s, %s, %s, 'C', %s, %s, %s, %s, %s, 0, '{}', 'x', %s)")
    f7 = world.fixtures["F7"]
    for kind, was_searched, reason, searches in (("pre", True, "sin_cupo", 1), ("pre", False, None, 0), ("none", True, None, 0),
                                                 ("pre", False, "sin_cupo", 2), ("pre", False, "Texto de un error", 0), ("extra", False, "sin_cupo", 0)):
        with pytest.raises(psycopg.Error), db.transaction():
            db.execute(insert, (f7, DAY, kind, AT, AT, was_searched, reason, searches, AT))
    with pytest.raises(psycopg.errors.UniqueViolation), db.transaction():
        db.execute(insert, (f1, DAY, "first", AT, AT, False, "sin_cupo", 0, AT))
    again = reg.of_no_pass({"id": world.fixtures["F8"], "kickoff_at": AT, "status_group": "finished", "tier": None, "provider_league_id": None},
                           day=DAY)
    assert db.execute(reg.INSERT_SQL, again.as_tuple(recorded_at=FINAL)).rowcount == 0, "a row that is there is left as it is, never an error"
    assert rows(db) == before


def test_a_search_that_fails_is_the_reason_the_pass_keeps(db: psycopg.Connection[Any], world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    """The web was chosen for the pass and the search did not answer: the pass says so in a closed word, and so does its row."""
    monkeypatch.setenv(reg.SWITCH, "on")
    conn: Any = Savepoints(db)
    f6 = match_without_a_candidate(world)
    model = asker(f6)

    def down(query: str, at: Any) -> list[Any]:
        raise RuntimeError("the search is down: 203.0.113.9 refused")

    set_clock(FrozenClock(AT + timedelta(minutes=1)))
    cycle(conn, at=AT, model=model, search=Web(), settings=config(**SETTINGS))
    set_clock(FrozenClock(PRE + timedelta(minutes=1)))
    pre = cycle(conn, at=PRE, model=model, search=down, settings=config(**SETTINGS))  # type: ignore[arg-type]
    assert pre.status == "ok", pre.errors
    for name in ("F5", "F6"):
        fid = world.fixtures[name]
        counts = pass_counts(db, fid, "pre")
        assert counts["search_reason_busqueda_fallida"] == 1 and counts["web_asked"] == 0, (name, counts)
        assert rows(db, fid)[1] == (fid, "pre", "C", False, "busqueda_fallida", 0, 0, {}), name
    assert "203.0.113.9" not in str(db.execute("SELECT string_agg(counts::text, ' ') FROM ai.fixture_passes").fetchone())


def test_a_failure_of_the_register_never_stops_the_cycle(db: psycopg.Connection[Any], world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(reg.SWITCH, "on")

    def broken(conn: Any, *, at: Any, days: Any = None) -> dict[str, int]:
        raise RuntimeError("the register is broken")

    monkeypatch.setattr(reg, "record", broken)
    first, _, _ = three_cycles(db, world)
    assert first.status == "partial" and any(e.startswith("research_coverage: RuntimeError") for e in first.errors)
    assert scalar(db.execute("SELECT count(*) FROM ai.fixture_passes WHERE day = %s AND pass = 'first'", (DAY,))) == 6, "the passes are kept"
    assert scalar(db.execute("SELECT count(*) FROM ai.cycles WHERE kind = 'analysis' AND finished_at IS NOT NULL AND status = 'partial'")) >= 1
    assert rows(db) == []


def test_a_day_the_register_missed_is_caught_up_the_next_day_and_no_further_back(db: psycopg.Connection[Any], world: World,
                                                                                monkeypatch: pytest.MonkeyPatch) -> None:
    three_cycles(db, world)  # the register off: nine passes and no row
    assert rows(db) == []
    tomorrow = AT + timedelta(days=1)
    written = reg.record(db, at=tomorrow)
    assert written == {"passes": 9, "none": 2, "searched": 2, "not_searched": 9}, "yesterday's passes and its two matches without one"
    assert rows(db, world.fixtures["F7"]) == [], "F7 kicks off in six hours: it may still have its pass"
    assert reg.record(db, at=AT + timedelta(days=2)) == {"none": 1, "not_searched": 1}, "F7 kicked off without a pass"
    assert rows(db, world.fixtures["F7"]) == [(world.fixtures["F7"], "none", "C", False, "sin_pasada", 0, 0, {})]
    late = AT + timedelta(days=9)
    stray = scalar(db.execute(
        "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at) "
        "SELECT 7349500, competition_season_id, home_team_id, away_team_id, %s FROM core.fixtures WHERE id = %s RETURNING id",
        (AT + timedelta(days=5), world.fixtures["F1"])))
    world.fixtures["OLD"] = stray
    world.price("OLD", "2.30", AT + timedelta(days=5) - timedelta(hours=2))
    assert reg.record(db, at=late) == {}, "four days back is not today's or yesterday's: the default looks no further"
    assert reg.record(db, at=late, days=(local_day(AT + timedelta(days=5)),)) == {"none": 1, "not_searched": 1}, "a day asked for by name is written"


def test_who_counts_as_a_match_with_a_market(db: psycopg.Connection[Any], world: World) -> None:
    """A match that had a pass counts even when no price is left inside the look-back of its kick-off; a match of a competition that is not
    followed does not, whatever its prices; neither does a match that has not kicked off."""
    f = world.fixtures
    season = scalar(db.execute("SELECT competition_season_id FROM core.fixtures WHERE id = %s", (f["F1"],)))
    comp = scalar(db.execute("INSERT INTO core.competitions (provider_league_id, name, type, entity_scope, competition_type, is_tracked) "
                             "VALUES (97499, 'Not followed', 'league', 'club', 'domestic_league', false) RETURNING id"))
    other = scalar(db.execute("INSERT INTO core.competition_seasons (competition_id, season) VALUES (%s, 2032) RETURNING id", (comp,)))
    made = {}
    for n, (name, in_season) in enumerate((("PASSED", season), ("UNFOLLOWED", other))):
        made[name] = f[name] = scalar(db.execute(
            "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at) "
            "SELECT %s, %s, home_team_id, away_team_id, %s FROM core.fixtures WHERE id = %s RETURNING id",
            (7349700 + n, in_season, AT + timedelta(hours=3), f["F1"])))
    world.price("UNFOLLOWED", "2.30", AT - timedelta(minutes=30))
    world.price("PASSED", "2.30", AT + timedelta(hours=3) - timedelta(hours=40))  # older than the look-back of its kick-off
    db.execute("INSERT INTO ai.fixture_passes (fixture_id, day, pass, started_at, finished_at, kickoff_at, status, escalated, reasons, counts, cost_usd) "
               "VALUES (%s, %s, 'first', %s, %s, %s, 'ok', false, '{}', %s, 0)",
               (made["PASSED"], DAY, AT, AT, AT + timedelta(hours=3), '{"web_asked": 1, "web_read": 2}'))
    at = AT + timedelta(hours=4)  # F1 (+2 h), F8 (+5 min), F9 (+3 h), PASSED and UNFOLLOWED (+3 h) have kicked off; F2 (+4 h) just has
    before = reg.day_of(db, day=DAY, at=at)
    assert made["PASSED"] in before.missing and made["UNFOLLOWED"] not in before.missing
    assert before.with_market == 5 and before.with_row == 0, "F1, F2, F8, F9 and the one that had a pass"
    written = reg.record(db, at=at)
    assert written == {"passes": 1, "none": 4, "searched": 1, "not_searched": 4}, "no row for the match of the competition that is not followed"
    assert rows(db, made["UNFOLLOWED"]) == [] and rows(db, made["PASSED"]) == [(made["PASSED"], "first", "C", True, None, 1, 2, {})]
    after = reg.day_of(db, day=DAY, at=at)
    assert (after.with_market, after.with_row, after.complete) == (5, 5, True)


def test_what_research_v2_writes_in_shadow_is_not_what_a_pass_found(db: psycopg.Connection[Any], world: World,
                                                                    monkeypatch: pytest.MonkeyPatch) -> None:
    """The claims of research v2 are web rows of the same table (its extractor writes them with ``origin = 'web'``). While it runs in shadow they
    are nobody's findings, and the register does not count them among what a pass found; only ``on`` with its gate passed does - the one question
    every reader of ``ai.evidence`` asks (``gates.typed_visible``; the statement is held by ``tests/unit/test_typed_evidence_guard.py``)."""
    three_cycles(db, world)  # the register is off: the passes exist and none has its row yet
    f6 = world.fixtures["F6"]
    window = db.execute("SELECT started_at, finished_at FROM ai.fixture_passes WHERE fixture_id = %s AND pass = 'pre'", (f6,)).fetchone()
    assert window is not None
    team = scalar(db.execute("SELECT home_team_id FROM core.fixtures WHERE id = %s", (f6,)))
    _, created = store(db, EvidenceIn(
        fixture_id=f6, team_id=team, provider_player_id=601, kind="lineup", claim="El entrenador alineará de titular al delantero 601.",
        origin="web", source_name="marca", retrieved_at=window[1], story_key="web-v2-F6-601",
        source_url="https://www.marca.com/futbol/f6-v2-601.html", published_at=window[0] - timedelta(hours=1), assertion="starts",
        claim_type="STARTER", subject_type="PLAYER", subject_id=601, fresh_until=window[1] + timedelta(hours=20)), at=window[1])
    assert created

    def found(typed: bool | None = None) -> dict[str, int]:
        lacking = reg.pending(db, at=FINAL + timedelta(minutes=2), days=[DAY], typed=typed)
        return next(dict(r.facts) for r in lacking if (r.fixture_id, r.pass_kind) == (f6, "pre"))

    def says(word: str | None) -> None:
        monkeypatch.setattr("fbi.ai.config.environment", lambda: {"FBI_AI_MODE": "shadow"} | ({} if word is None else {"FBI_AI_RESEARCH_V2": word}))

    v1, both = {"injury": 1}, {"injury": 1, "lineup": 1}
    assert found(typed=False) == v1 and found(typed=True) == both, "the claim is in the window of the pass: only the question keeps it out"
    for word in (None, "off", "shadow", "on"):
        says(word)
        assert found() == v1, f"research v2 {word}: without the evidence of its gate its claims are not what the pass found"
    gates.record_gate(db, gate="research_v2", passed=True, at=AT, evidence={"gate": "research-v2-gate", "days": 7})
    for word in (None, "off", "shadow"):
        says(word)
        assert found() == v1, f"research v2 {word}: the passed gate alone shows nothing"
    says("on")
    assert found() == both, "on, with its gate passed: what research v2 wrote is part of what the system knows, and of what the pass found"

    # and what the writer keeps is what it was asked at that moment
    says("shadow")
    monkeypatch.setenv(reg.SWITCH, "on")
    reg.record(db, at=FINAL + timedelta(minutes=2))
    assert rows(db, f6)[1][7] == v1


# ── the owner ────────────────────────────────────────────────────────────────────────────────────────────


def test_the_owners_route_answers_the_day_and_a_reader_does_not_reach_it(db: psycopg.Connection[Any], world: World,
                                                                        monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(reg.SWITCH, "on")
    three_cycles(db, world)
    set_clock(FrozenClock(FINAL))

    def client(role: str) -> TestClient:
        app = signed_in(create_app(), role)
        app.dependency_overrides[get_db] = lambda: db
        return TestClient(app, headers=SAME_SITE)

    url = "/api/v1/admin/intelligence/research-coverage"
    assert client("USER").get(url, params={"day": DAY.isoformat()}).status_code == 403
    r = client("SUPER_ADMIN").get(url, params={"day": DAY.isoformat()})
    assert r.status_code == 200, r.text[:300]
    data = r.json()["data"]
    assert (data["version"], data["day"], data["register_on"]) == (reg.VERSION, DAY.isoformat(), True)
    assert (data["with_market"], data["with_row"], data["complete"], data["missing"], data["searched"]) == (7, 7, True, [], 2)
    assert data["by_level"] == [{"level": "C", "matches": 8, "searched": 2}]
    assert data["not_searched_by_reason"] == {"aplazado_o_cancelado": 1, "sin_cupo": 4, "sin_pasada": 1}
    f6 = next(m for m in data["matches"] if m["fixture_id"] == world.fixtures["F6"])
    assert (f6["searched"], f6["searches"], f6["facts"], f6["passes"]) == (True, 2, {"injury": 1}, ["first", "pre", "final"])
    assert f6["reasons"] == ["sin_cupo", "pasada_sin_busqueda"]
    empty = client("SUPER_ADMIN").get(url).json()["data"]
    assert empty["day"] == (DAY - timedelta(days=1)).isoformat() and empty["with_market"] == 0 and empty["matches"] == [] and empty["complete"]
    assert client("SUPER_ADMIN").get(url, params={"day": "ayer"}).status_code == 422


def test_the_report_says_the_indicator_first_and_says_when_the_register_is_empty(db: psycopg.Connection[Any], world: World,
                                                                                monkeypatch: pytest.MonkeyPatch) -> None:
    empty = report_script.report(reg.day_of(db, day=DAY, at=FINAL))
    assert (empty["with_market"], empty["with_row"], empty["complete"]) == (7, 0, False), "before any cycle: seven kicked off with a market, no row"
    assert "FBI_RESEARCH_COVERAGE" in report_script.render(empty) and "SIN FILA (7)" in report_script.render(empty)
    monkeypatch.setenv(reg.SWITCH, "on")
    three_cycles(db, world)
    out = report_script.report(reg.day_of(db, day=DAY, at=FINAL))
    assert (out["with_market"], out["with_row"], out["complete"], out["missing"], out["searched"]) == (7, 7, True, [], 2)
    assert out["by_level"] == {"C": {"matches": 8, "searched": 2}} and out["facts"] == {"injury": 1} and out["sources_unknown"] == 0
    text = report_script.render(out)
    assert "con fila en el registro: 7 (100.0 %" in text and "sin_cupo: 4" in text and "SIN FILA" not in text and "injury 1" in text
