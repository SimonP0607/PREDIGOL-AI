"""Data-leakage audit - ``leak-audit-v12`` (IA-686, the owner's eighth axis: his answer to the ninth question): ``slice_known`` of v9 said again, for the matches the
provider moves EARLIER after a state of theirs was written.

WHY. ``slice_known`` stands every state of a match (``ai.match_runs``) against the packet it came from, and asks besides that its moment is before the kick-off. The
kick-off it reads is today's. In the nights of 17 to 30 Dec 2026 it flagged three states, and the three are one thing: on 17 Dec a match of 12:30 UTC was given as of
the day before at 12:30, and it was seen at 06:59, after the state had been written; on the 23rd one of 21:00 as of 17:00, seen at 21:43; on the 25th one of 12:30 as of
the day before, seen at 07:03. When each state was written the match was still to be played by everything anybody could read, and each state is, byte for byte, what
its packet of before gives. v10 already tells those apart for the last pass (``final_started_explained``); Gate B reads ``slice_known``.

WHAT. It runs every night AFTER v9, v10 and v11, over the same Bogotá day, and writes its own rows to ``intel.audit_checks`` with its own version. v9 is not changed, not
run again and its rows are never recomputed.

    slice_known              as v9's, state by state and by v9's own function. A state it refuses is asked once more with the kick-off the provider gave when the state
                             was written - the ``before`` of the first change of it observed after the writing (``core.fixture_kickoff_changes``) -: when that is later than
                             the state's moment and everything else stands, it is EXPLAINED. With no such change, or with any other fault, it is a violation as in v9.
    slice_moved_explained    ``n_checked`` is the number of states explained that way and its examples are their ids. Never a violation.

THIS RULE IS READ BY A GATE. Gate B takes the newest row of a night and rule, whatever its version (``fbi.ai.gate_b.judge_audit``): from the first night of v12 it reads
this one, and reports v9's as superseded. That is a change of what the gate counts, and no session makes one by itself: it is in the code by the word of the owner on
the ninth question of the eighth axis (``OWNERS_WORD``). Nothing else of the gate changes: not a threshold, not a window, not another rule.

THE NIGHTS OF BEFORE. The gate looks at the last ``WINDOW`` nights, and the ones of before v12 have v9's row alone. ``nights_due`` gives the night that has just ended and,
until none is left, the newest of those: ``AT_ONCE`` a run at most, for each state is derived again from its packet and the nightly job has its own time. The night that
has just ended is written the last, so that the newest row of the rule is always the one of the newest night.

Nothing here writes but ``audit_day``'s rows (the caller commits)."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from fbi.ai.calendar import day_bounds
from fbi.intel.leakage import SLICE_ROWS, _present, _slice_row_honest

VERSION: Final = "leak-audit-v12"
BASE_VERSION: Final = "leak-audit-v9"
"""The audit whose rule v12 says again (``fbi.intel.leakage.VERSION``; a test holds the two equal)."""
OWNERS_WORD: Final = "novena pregunta del eje 8"
RULE: Final = "slice_known"
EXPLAINED: Final = "slice_moved_explained"
RULE_NAMES: Final = (RULE, EXPLAINED)
WINDOW: Final = 14
"""The nights Gate B looks at (``fbi.ai.gate_b.WINDOW_DAYS``; a test holds the two equal)."""
AT_ONCE: Final = 4
"""The nights a run audits at most: the last one and three of before."""

STATED_THEN: Final = """
SELECT r.id, c.before_kickoff AS stated_then
  FROM ai.match_runs r
  JOIN LATERAL (SELECT c.before_kickoff FROM core.fixture_kickoff_changes c
                 WHERE c.fixture_id = r.fixture_id AND c.observed_at > r.created_at
                 ORDER BY c.observed_at, c.after_kickoff LIMIT 1) c ON true
 WHERE r.id = ANY(%(ids)s)
"""
"""The kick-off the provider gave when a state was written, if it changed afterwards: as ``fbi.intel.leakage_v10.FINAL_ROWS`` reads it."""

UNSAID: Final = """
SELECT DISTINCT n.day FROM intel.audit_checks n
 WHERE n.rule = %(rule)s AND n.version = %(base)s AND n.day > %(first)s AND n.day < %(last)s
   AND NOT EXISTS (SELECT 1 FROM intel.audit_checks x WHERE x.day = n.day AND x.rule = n.rule AND x.version = %(version)s)
 ORDER BY n.day DESC LIMIT %(limit)s
"""
"""The nights v9 audited that v12 has not said, the newest first."""

Told = tuple[int, int, list[int]]
"""``(checked, violations, examples)`` of a rule on a day."""


def slice_known(conn: psycopg.Connection[Any], start: datetime, end: datetime) -> tuple[Told, Told]:
    """The rule and its companion over the states written between ``start`` and ``end``."""
    if not _present(conn, "ai.match_runs", "ai.match_packets", "core.fixture_kickoff_changes"):
        return (0, 0, []), (0, 0, [])
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(SLICE_ROWS, {"start": start, "end": end})
        rows = [dict(r) for r in cur.fetchall()]
        refused = [r for r in rows if not _slice_row_honest(conn, r)]
        cur.execute(STATED_THEN, {"ids": [r["id"] for r in refused]})
        then = {r["id"]: r["stated_then"] for r in cur.fetchall()}
    explained = [int(r["id"]) for r in refused if r["id"] in then and _slice_row_honest(conn, r | {"kickoff_at": then[r["id"]]})]
    bad = [int(r["id"]) for r in refused if int(r["id"]) not in explained]
    return (len(rows), len(bad), bad[:5]), (len(explained), 0, explained[:5])


def nights_due(conn: psycopg.Connection[Any], *, last: date) -> list[date]:
    """Of the gate's window, the newest nights v12 has not said yet, the oldest first, and at the end the night ``last``."""
    with conn.cursor() as cur:
        cur.execute(UNSAID, {"rule": RULE, "base": BASE_VERSION, "version": VERSION, "first": last - timedelta(days=WINDOW), "last": last, "limit": AT_ONCE - 1})
        return [*sorted(r[0] for r in cur.fetchall()), last]


def audit_day(conn: psycopg.Connection[Any], *, day: date, at: datetime) -> dict[str, dict[str, Any]]:
    """Run the rule of v12 over the Bogotá ``day`` and write its row and its companion's (``version = 'leak-audit-v12'``). The caller commits."""
    start, end = day_bounds(day)
    out: dict[str, dict[str, Any]] = {}
    with conn.cursor() as cur:
        for name, (checked, violations, examples) in zip(RULE_NAMES, slice_known(conn, start, end), strict=True):
            out[name] = {"checked": checked, "violations": violations, "examples": examples}
            cur.execute("INSERT INTO intel.audit_checks (day, checked_at, version, rule, n_checked, n_violations, examples) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                        (day, at, VERSION, name, checked, violations, Jsonb(examples)))
    return out


__all__ = ["AT_ONCE", "BASE_VERSION", "EXPLAINED", "OWNERS_WORD", "RULE", "RULE_NAMES", "VERSION", "WINDOW", "audit_day", "nights_due", "slice_known"]
