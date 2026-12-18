"""IA-478: the readers' chronicle waits for its news to be rated, and keeps a call for the last hours before kick-off.

Measured in production on 17-dic-2026 (Conference League, 12 of 18 matches): the research of a pass stores its items unrated and the
next cycle rates them, so the story changed twice for one research; the chronicle written between the two was hidden half an hour later
with the day's three calls spent. From 14 to 17-dic, 30 of 172 matches with a chronicle were shown the basic one at kick-off.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import psycopg

from fbi.narrative import job as un
from tests.integration.conftest import Seed
from tests.integration.test_match_forecast import World, world  # noqa: F401  (the fixture and the data)
from tests.integration.test_user_narrative import RUN_AT, Model, answer, frozen, match, run  # noqa: F401


def rate(db: psycopg.Connection[Any], evidence_id: int, *, status: str, reason: str, changed: datetime) -> None:
    db.execute("UPDATE ai.evidence SET status = %s, status_reason = %s, status_changed_at = %s WHERE id = %s",
               (status, reason, changed, evidence_id))


def test_a_chronicle_waits_while_a_news_item_of_its_packet_is_not_rated_yet(
        db: psycopg.Connection[Any], world: World, seed: Seed, frozen: None) -> None:  # noqa: F811
    fid, _packet, ids = match(db, world, seed)
    just = RUN_AT - timedelta(minutes=8)
    rate(db, ids["rumour"], status="RUMOR", reason="not yet classified", changed=just)
    model = Model(answer(ids))
    report = run(db, model)
    assert report.counts["news_settling"] == 1 and model.asked == [], report.counts
    assert db.execute("SELECT count(*) FROM ai.user_narratives WHERE fixture_id = %s AND version = %s",
                      (fid, un.VERSION)).fetchone() == (0,), "a wait writes no row and spends no call of the day"
    rate(db, ids["rumour"], status="RUMOR", reason="only unknown sources", changed=RUN_AT - timedelta(minutes=2))
    assert run(db, model).counts["ok"] == 1 and len(model.asked) == 1, "rated with the same status: the story stands, it is written"


def test_a_chronicle_waits_while_the_packet_holds_a_rating_that_has_just_changed(
        db: psycopg.Connection[Any], world: World, seed: Seed, frozen: None) -> None:  # noqa: F811
    _fid, _packet, ids = match(db, world, seed)
    rate(db, ids["rumour"], status="PROBABLE", reason="one media source", changed=RUN_AT - timedelta(minutes=5))
    model = Model(answer(ids))
    report = run(db, model)
    assert report.counts["news_settling"] == 1 and model.asked == [], "the next packet tells another story: the call waits for it"


def test_the_wait_ends_after_ninety_minutes_so_no_match_is_left_without_a_chronicle(
        db: psycopg.Connection[Any], world: World, seed: Seed, frozen: None) -> None:  # noqa: F811
    _fid, _packet, ids = match(db, world, seed)
    old = RUN_AT - un.SETTLE_MAX - timedelta(minutes=1)
    rate(db, ids["rumour"], status="PROBABLE", reason="one media source", changed=old)
    rate(db, ids["doubt"], status="PROBABLE", reason="not yet classified", changed=old)
    model = Model(answer(ids))
    report = run(db, model)
    assert report.counts["news_settling"] == 0 and report.counts["ok"] == 1 and len(model.asked) == 1, report.counts


def test_one_more_call_is_kept_for_the_last_six_hours_before_kick_off() -> None:
    at = RUN_AT
    assert un.MAX_PER_DAY == 3 and un.LAST_EXTRA == 1
    assert un.day_calls(at + timedelta(hours=7), at) == 3
    assert un.day_calls(at + timedelta(hours=6), at) == 4 and un.day_calls(at + timedelta(minutes=10), at) == 4
    assert un.day_calls(at - timedelta(minutes=1), at) == 3, "once it has kicked off, the day's three"
    assert un.day_calls(None, at) == 3
