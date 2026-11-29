"""RP-4.1 on a real database: the provider's reports under ``context-fact-v1`` (``fbi.ai.fact_writer``, switch ``FBI_CONTEXT_FACT_SCHEMA``). Complete or as before; a story is written
in one way; the row stays on the path of v1 (no ``subject_type``), so the status rules and the packet do not change; nothing stored is touched."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import psycopg
import pytest

from fbi.ai import evidence, fact_writer
from fbi.ai.collectors import collect_provider
from fbi.ai.packet import PacketBuilder

from .conftest import Seed
from .test_availability_history import DOUBT, T1, T2, H, _answer, _ref, _world

pytestmark = pytest.mark.integration


def story_rows(db: psycopg.Connection[Any], fixture: int) -> list[tuple[str, str | None, str | None, int]]:
    return [(str(r[0]), r[1], r[2], int(r[3])) for r in db.execute(
        "SELECT story_key, fact_schema, side, id FROM ai.evidence WHERE fixture_id = %s ORDER BY id", (fixture,)).fetchall()]


def test_off_writes_exactly_what_it_always_wrote(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(fact_writer.SWITCH, raising=False)
    w = _world(db)
    _answer(db, seed, w, T1, [_ref(w, 9001), _ref(w, 9002, DOUBT, away=True)])
    out = collect_provider(db, w.fixture, at=T1 + H)
    assert out.created == 2 and out.fact_schema == {"off": 2}
    assert all(schema is None and side is None for _, schema, side, _ in story_rows(db, w.fixture)), "no attribute of the schema is written"
    assert db.execute("SELECT count(*) FROM ai.evidence WHERE fixture_id = %s AND (fresh_until IS NOT NULL OR source_class IS NOT NULL)", (w.fixture,)).fetchone() == (0,)


def test_on_writes_a_new_story_under_the_schema_and_keeps_it_on_the_path_of_v1(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(fact_writer.SWITCH, "on")
    w = _world(db)
    _answer(db, seed, w, T1, [_ref(w, 9001), _ref(w, 9002, DOUBT, away=True)])
    out = collect_provider(db, w.fixture, at=T1 + H)
    assert out.created == 2 and out.fact_schema == {"new_story": 2}
    rows = {s: (schema, side) for s, schema, side, _ in story_rows(db, w.fixture)}
    assert rows == {f"absence:{w.fixture}:9001": ("context-fact-v1", "home"), f"absence:{w.fixture}:9002": ("context-fact-v1", "away")}
    one = db.execute("SELECT subject_type, claim_type, fresh_until, published_at, retrieved_at, status FROM ai.evidence WHERE story_key = %s", (f"absence:{w.fixture}:9001",)).fetchone()
    assert one is not None and one[0] is None and one[1] is None, "no subject_type: it is a fact of v1's path"
    assert one[2] is not None and one[3] == one[4] == T1, "valid until the kick-off, dated by the provider's answer"
    assert one[5] == "PROBABLE"
    loaded = db.execute(evidence.LOAD_SQL, {"fixture": w.fixture, "at": T1 + 2 * H}).fetchall()
    typed = db.execute("SELECT count(*) FROM ai.evidence WHERE fixture_id = %s AND subject_type IS NOT NULL", (w.fixture,)).fetchone()
    assert len(loaded) == 2 and typed == (0,), "LOAD_SQL (v1) reads both, TYPED_SQL (research v2) none"
    packet = PacketBuilder(db).build(w.fixture, at=T1 + 2 * H)
    assert packet is not None and len(packet.content["evidence"]) == 2, "the packet shows each report once"


def test_an_unchanged_answer_writes_nothing_more_under_the_schema(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(fact_writer.SWITCH, "on")
    w = _world(db)
    _answer(db, seed, w, T1, [_ref(w, 9001)])
    collect_provider(db, w.fixture, at=T1 + H)
    first = story_rows(db, w.fixture)
    _answer(db, seed, w, T2, [_ref(w, 9001)], key="unchanged")
    again = collect_provider(db, w.fixture, at=T2 + H)
    assert again.created == 0 and story_rows(db, w.fixture) == first, "the same report, the same hash: no second row"


def test_a_story_written_before_stays_as_it_was_and_is_never_shown_twice(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(fact_writer.SWITCH, raising=False)
    w = _world(db)
    _answer(db, seed, w, T1, [_ref(w, 9001)])
    collect_provider(db, w.fixture, at=T1 + H)  # written before the schema existed
    monkeypatch.setenv(fact_writer.SWITCH, "on")
    _answer(db, seed, w, T2, [_ref(w, 9001), _ref(w, 9002, DOUBT)], key="second")
    out = collect_provider(db, w.fixture, at=T2 + H)
    assert out.fact_schema == {"old_story": 1, "new_story": 1}
    rows = {s: schema for s, schema, _, _ in story_rows(db, w.fixture)}
    assert rows == {f"absence:{w.fixture}:9001": None, f"absence:{w.fixture}:9002": "context-fact-v1"}, "one row for the old story, the new one under the schema"
    packet = PacketBuilder(db).build(w.fixture, at=T2 + 2 * H)
    assert packet is not None and len(packet.content["evidence"]) == 2


def test_a_fact_the_schema_cannot_complete_is_written_as_before_not_lost(db: psycopg.Connection[Any], seed: Seed) -> None:
    w = _world(db)
    _answer(db, seed, w, T1, [_ref(w, 9001)])
    item = evidence.EvidenceIn(fixture_id=None, team_id=None, kind="injury", claim="Player 9001: out", origin="provider", source_name="API-Football /injuries",
                               retrieved_at=T1, story_key="absence:x", provider_player_id=None)
    kept, how = fact_writer.apply(db, item, side="home", fresh_until=T1 + timedelta(days=1), enabled=True)
    assert how == "incomplete" and kept is item, "no entity: the item goes through unchanged"
    assert fact_writer.apply(db, item, side="home", fresh_until=None, enabled=False)[1] == "off"


def test_the_switch_reads_only_on() -> None:
    assert fact_writer.mode({}) == "off" and fact_writer.mode({fact_writer.SWITCH: "yes"}) == "off" and fact_writer.mode({fact_writer.SWITCH: " ON "}) == "on"
