"""UX-431: a match's picks carry the whole justification before and after kick-off, by ``FBI_PICK_WHY``; the lists only say there is one.
The text itself is Intelligence's: here ``pick_why.kept`` answers with one."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.api import cache
from fbi.api.contracts.product import PicksBoard
from fbi.api.services import pick_why
from fbi.api.services.product import picks_board, started_board
from fbi.api.services.records import daily_board
from fbi.picks.daily import build_daily_sets

from .conftest import Seed
from .test_daily_records import AT, World

KO = AT + timedelta(hours=2)
FULL = {"data_at": AT, "sentences": [{"es": "Uno.", "en": "One.", "refs": [], "side": "for"},
                                     {"es": "Dos.", "en": "Two.", "refs": [], "side": "against"}]}


@pytest.fixture
def told(monkeypatch: pytest.MonkeyPatch) -> None:
    def kept(_conn: Any, cards: Any) -> dict[int, dict[str, Any]]:
        return {int(c[0]): {"verdict": "explicable", "es": "Uno.", "en": "One.", "full": FULL} for c in cards}
    monkeypatch.setattr(pick_why, "kept", kept)


def board(db: psycopg.Connection[Any], at: datetime, fixture: int | None = None, *, preview: bool = False) -> PicksBoard:
    cache.clear()
    got = picks_board(db, include_shadow=preview, competition_id=None, market=None, min_odds=None, max_odds=None, hours=72, at=at,
                      fixture_id=fixture).data
    assert got is not None
    return got


@pytest.mark.usefixtures("told")
def test_the_match_tells_it_and_the_list_says_there_is_one(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    w = World(db, seed)
    w.review_all()
    build_daily_sets(db, at=AT)
    f1, during = w.fixtures["F1"], KO + timedelta(minutes=60)

    monkeypatch.delenv("FBI_PICK_WHY", raising=False)
    assert all(p.why is None for p in board(db, AT, f1).picks) and all(p.why is None for p in board(db, during, f1).started), "off"
    monkeypatch.setenv("FBI_PICK_WHY", "shadow")
    assert all(p.why is None for p in board(db, AT, f1).picks) and all(p.why is None for p in board(db, during, f1).started), \
        "a shadow is never shown to a reader"
    assert all(p.why is not None and p.why.full is not None for p in board(db, during, f1, preview=True).started), "the owner's preview"

    monkeypatch.setenv("FBI_PICK_WHY", "on")
    before = board(db, AT, f1).picks
    assert before and all(p.why is not None and p.why.has_full and p.why.full is not None for p in before)
    after = board(db, during, f1).started
    assert [p.pick_id for p in after] == [w.picks["F1"]]
    assert after[0].why is not None and after[0].why.full is not None and [s.es for s in after[0].why.full.sentences] == ["Uno.", "Dos."]

    listed = board(db, AT)
    assert listed.picks and all(p.why is not None and p.why.has_full and p.why.full is None for p in listed.picks)
    lists = [board(db, during).started, started_board(db, include_shadow=False, at=during).data or []]
    assert all(got and all(p.why is not None and p.why.has_full and p.why.full is None for p in got) for got in lists)
    day = daily_board(db, day=None, include_shadow=False, at=AT).data
    assert day is not None and day.set is not None and day.set.items
    assert all(i.why is not None and i.why.has_full and i.why.full is None for i in day.set.items)
