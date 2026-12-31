"""``leak-audit-v12`` against PostgreSQL (IA-686): a state of a match the provider moved earlier after it was written is explained, and nothing else is. The states and
their packets are the ones of ``test_slice_leak_audit.py``, which holds the rule of v9."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime, timedelta
from typing import Any

import psycopg
import pytest
from psycopg.rows import dict_row

from fbi.ai.calendar import local_day
from fbi.api.services import intelligence
from fbi.api.services.intelligence_console import AUDIT_SQL
from fbi.intel import leakage
from fbi.intel import leakage_v12 as v12
from tests.integration.conftest import Seed
from tests.integration.test_availability_history import KICKOFF, H
from tests.integration.test_slice_leak_audit import (
    AT,
    RAN,
    WRITTEN,
    Scene,
    digest,
    honest,
    scene,
    write,
)

pytestmark = pytest.mark.integration
MINUTE = timedelta(minutes=1)


def moved(db: psycopg.Connection[Any], s: Scene, to: datetime, *, seen: datetime, before: datetime = KICKOFF) -> None:
    """The provider gives another kick-off for the match, and PrediGol sees it at ``seen``: what the sync of the fixtures writes."""
    db.execute("INSERT INTO core.fixture_kickoff_changes (fixture_id, observed_at, before_kickoff, after_kickoff, payload_hash) VALUES (%s, %s, %s, %s, 'h686')",
               (s.w.fixture, seen, before, to))
    db.execute("UPDATE core.fixtures SET kickoff_at = %s WHERE id = %s", (to, s.w.fixture))


def audited(db: psycopg.Connection[Any]) -> dict[str, dict[str, Any]]:
    return v12.audit_day(db, day=local_day(WRITTEN), at=RAN)


def test_a_state_written_before_the_match_was_moved_earlier_is_explained(db: psycopg.Connection[Any], seed: Seed) -> None:
    s = scene(db, seed)
    state = write(db, honest(db, s.packet))
    moved(db, s, AT - H, seen=WRITTEN + H)
    assert leakage.audit_day(db, day=local_day(WRITTEN), at=RAN)[v12.RULE] == {"checked": 1, "violations": 1, "examples": [state]}, "v9 takes it for a leak"
    assert audited(db) == {"slice_known": {"checked": 1, "violations": 0, "examples": []}, "slice_moved_explained": {"checked": 1, "violations": 0, "examples": [state]}}
    rows = db.execute("SELECT version, rule, n_checked, n_violations FROM intel.audit_checks WHERE rule = ANY(%s) ORDER BY id", (list(v12.RULE_NAMES),)).fetchall()
    assert rows == [("leak-audit-v9", "slice_known", 1, 1), ("leak-audit-v12", "slice_known", 1, 0), ("leak-audit-v12", "slice_moved_explained", 1, 0)], \
        "v9's row stays, and the newest one is the one a gate reads"


def test_an_honest_state_passes_as_in_v9_and_nothing_is_explained(db: psycopg.Connection[Any], seed: Seed) -> None:
    s = scene(db, seed)
    write(db, honest(db, s.packet))
    assert audited(db) == {"slice_known": {"checked": 1, "violations": 0, "examples": []}, "slice_moved_explained": {"checked": 0, "violations": 0, "examples": []}}


def test_a_match_moved_earlier_that_the_state_could_have_known_stays_a_violation(db: psycopg.Connection[Any], seed: Seed) -> None:
    """Seen BEFORE the state was written: whoever wrote it could read that the match had begun."""
    s = scene(db, seed)
    state = write(db, honest(db, s.packet))
    moved(db, s, AT - H, seen=WRITTEN - MINUTE)
    assert audited(db)["slice_known"] == {"checked": 1, "violations": 1, "examples": [state]}


def test_the_kick_off_it_had_then_must_be_later_than_its_moment(db: psycopg.Connection[Any], seed: Seed) -> None:
    """Moved twice: what counts is what the provider said when the state was written, the ``before`` of the first change after it."""
    s = scene(db, seed)
    state = write(db, honest(db, s.packet))
    moved(db, s, AT - 2 * H, seen=WRITTEN + 2 * H, before=AT - H)
    assert audited(db)["slice_known"]["examples"] == [state], "it had begun by what was said then, whatever came later"


def wrong_hash(r: dict[str, Any], s: Scene) -> None:
    r["package_hash"] = digest("another package")


def another_match(r: dict[str, Any], s: Scene) -> None:
    r["packet_id"] = s.other


def before_its_packet(r: dict[str, Any], s: Scene) -> None:
    r["created_at"] = AT + MINUTE / 2


@pytest.mark.parametrize("tamper", [wrong_hash, another_match, before_its_packet])
def test_a_moved_kick_off_explains_no_other_fault(db: psycopg.Connection[Any], seed: Seed, tamper: Callable[[dict[str, Any], Scene], None]) -> None:
    s = scene(db, seed)
    good, bad = honest(db, s.packet), honest(db, s.packet, pass_kind="final")
    tamper(bad, s)
    fine, wrong = write(db, good), write(db, bad)
    moved(db, s, AT - H, seen=WRITTEN + H)
    assert audited(db) == {"slice_known": {"checked": 2, "violations": 1, "examples": [wrong]}, "slice_moved_explained": {"checked": 1, "violations": 0, "examples": [fine]}}


def test_the_nights_of_before_are_said_again_a_few_at_a_time_and_only_the_ones_of_the_gates_window(db: psycopg.Connection[Any], seed: Seed) -> None:
    last = local_day(WRITTEN)
    for back in range(1, 17):
        db.execute("INSERT INTO intel.audit_checks (day, checked_at, version, rule, n_checked, n_violations, examples) VALUES (%s, %s, 'leak-audit-v9', 'slice_known', 3, 0, '[]')",
                   (last - timedelta(days=back), RAN))
    seen: list[date] = []
    for night in range(8):
        due = v12.nights_due(db, last=last)
        assert due[-1] == last and due == sorted(due) and len(due) <= v12.AT_ONCE
        seen.extend(reversed(due[:-1]))
        for day in due[:-1]:
            v12.audit_day(db, day=day, at=RAN + timedelta(days=night))
    assert seen == [last - timedelta(days=back) for back in range(1, v12.WINDOW)], "the newest first, each once, and none the gate no longer looks at"


def test_the_console_goes_on_showing_the_night_that_has_just_ended(db: psycopg.Connection[Any], seed: Seed) -> None:
    """The nights of before are written in the same run and with the same hour as the last one."""
    last = local_day(WRITTEN)
    for back in (3, 2, 1, 0):
        db.execute("INSERT INTO intel.audit_checks (day, checked_at, version, rule, n_checked, n_violations, examples) VALUES (%s, %s, 'leak-audit-v9', 'slice_known', 3, 0, '[]')",
                   (last - timedelta(days=back), RAN - timedelta(days=back)))
    for day in v12.nights_due(db, last=last):
        v12.audit_day(db, day=day, at=RAN)
    v12.audit_day(db, day=last - timedelta(days=5), at=RAN + H)
    shown = {r["rule"]: r for r in db.cursor(row_factory=dict_row).execute(AUDIT_SQL).fetchall()}
    assert (shown["slice_known"]["day"], shown["slice_known"]["version"]) == (last, v12.VERSION)
    runs = {r["rule"]: r for r in intelligence.runs(db, limit=1).data["leakage_audit"]}
    assert (str(runs["slice_known"]["day"]), runs["slice_known"]["version"]) == (last.isoformat(), v12.VERSION), "whatever night was audited the last"
