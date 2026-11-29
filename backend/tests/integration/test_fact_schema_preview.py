"""RP-4.1's read-only preview: it counts how the provider's facts would be written with the schema on and writes nothing."""

from __future__ import annotations

from typing import Any

import psycopg
import pytest
from scripts import ia_fact_schema_preview as preview

from fbi.ai import fact_writer

from .conftest import Seed
from .test_availability_history import DOUBT, T1, H, _answer, _ref, _world

pytestmark = pytest.mark.integration


def test_it_counts_each_fact_by_how_it_would_be_written_and_stores_nothing(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(fact_writer.SWITCH, raising=False)
    w = _world(db)
    _answer(db, seed, w, T1, [_ref(w, 9001), _ref(w, 9002, DOUBT, away=True)])
    before = db.execute("SELECT count(*) FROM ai.evidence").fetchone()
    out = preview.preview(db, [w.fixture], at=T1 + H)
    assert out["matches"] == 1 and out["facts"] == 2 and out["outcomes"] == {"new_story": 2}
    assert db.execute("SELECT count(*) FROM ai.evidence").fetchone() == before, "nothing was written"
    import os

    assert fact_writer.SWITCH not in os.environ, "the switch is restored: it was on only inside the preview"
    assert "Hechos del proveedor" in preview.render(out)


def test_a_story_already_written_is_old_in_the_preview(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(fact_writer.SWITCH, raising=False)
    from fbi.ai.collectors import collect_provider

    w = _world(db)
    _answer(db, seed, w, T1, [_ref(w, 9001)])
    collect_provider(db, w.fixture, at=T1 + H)  # written as before
    out = preview.preview(db, [w.fixture], at=T1 + 2 * H)
    assert out["outcomes"] == {"old_story": 1}


def test_it_runs_on_a_read_only_connection_even_with_items_already_stored(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    """In production the preview failed with ``cannot execute UPDATE in a read-only transaction``: re-deciding the statuses writes."""
    monkeypatch.delenv(fact_writer.SWITCH, raising=False)
    from fbi.ai.collectors import collect_provider

    w = _world(db)
    _answer(db, seed, w, T1, [_ref(w, 9001), _ref(w, 9002, DOUBT, away=True)])
    collect_provider(db, w.fixture, at=T1 + H)
    db.execute("UPDATE ai.evidence SET status = 'OUTDATED', status_reason = 'stale'")  # so that re-deciding the statuses has something to write
    before = db.execute("SELECT count(*), array_agg(status ORDER BY id) FROM ai.evidence").fetchone()
    db.execute("SET LOCAL transaction_read_only = on")
    out = preview.preview(db, [w.fixture], at=T1 + 3 * H)
    assert out["outcomes"] == {"old_story": 2}
    assert db.execute("SELECT count(*), array_agg(status ORDER BY id) FROM ai.evidence").fetchone() == before
