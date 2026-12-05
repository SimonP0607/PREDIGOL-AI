"""The explanation of a pick, KEPT WHEN THE PICK IS FIRST SEEN, IN SHADOW (IA-254): ``pick-explanation-job-v1``. Born OFF.

WHY. The first reading of IA-251 in production (1 Dec 2026) could rebuild 1 of 50 picks of parlays: the statistics documents are replaced by every
nightly pass and the prices in force are today's, so the evidence a pick was chosen with is gone a day later. What PrediGol knew about a pick
BEFORE the match is kept only if it is written then, and never rewritten afterwards.

SWITCH ``FBI_PICK_EXPLANATIONS``: ``off`` (default, and any other word) - nothing is read and nothing is written; ``shadow`` - every
``FBI_PICK_EXPLANATIONS_MINUTES`` (15 by default, 5 at least) the worker takes the picks that entered a parlay in the last day, or that are
qualified, whose match has not kicked off and that have no explanation yet (at most ``MAX_PER_RUN`` a pass, newest first), builds each one's
explanation (``fbi.chronicle.pick_explanation_inputs.explain``: the plan of six questions as of the pick's own moment) and the basic chronicle of
its match (``fbi.chronicle.basic_chronicle``, both languages) and keeps them in ``ai.pick_explanations``.

WHAT IS WRITTEN: ``ai.pick_explanations`` only, one row per pick, append-only, built BEFORE kick-off (the table refuses otherwise). A pick that
already has its row is never rebuilt: the first copy is the original. Nothing of PrediGol Intelligence: no packet, no state, no decision, no pick,
no probability, no price. NO MODEL IS CALLED AND NOTHING IS SPENT: every sentence is a template of the explanation and of the chronicle.

The picks of evaluation are thousands an hour; only those that entered a parlay or qualified are kept, which is what a reader could ever be shown.
A pick whose statistics of that moment can no longer be read is kept too, with ``rebuildable`` false: a record of what was missing is evidence as well.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Final, Literal

import psycopg
import structlog
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from fbi.chronicle import basic_chronicle as bc
from fbi.chronicle import basic_chronicle_inputs as basic_inputs
from fbi.chronicle import pick_explanation as pe
from fbi.chronicle import pick_explanation_inputs as inputs

log = structlog.get_logger(__name__)

VERSION: Final = "pick-explanation-job-v1"
JOB: Final = "pick_explanations"
SWITCH: Final = "FBI_PICK_EXPLANATIONS"
MINUTES_SWITCH: Final = "FBI_PICK_EXPLANATIONS_MINUTES"
EVERY_MINUTES: Final = 15
MIN_MINUTES: Final = 5
MAX_PER_RUN: Final = 80
SINCE: Final = timedelta(days=1)
"""How far back a parlay's entry or a qualified pick is looked for: what is older was already lost or already kept."""

Mode = Literal["off", "shadow"]

CANDIDATES_SQL: Final = """
WITH due AS (
    SELECT DISTINCT ON (p.fixture_id, p.market_key, p.selection, p.line) p.id AS pick_id, f.kickoff_at, x.first
      FROM picks.picks p
      JOIN core.fixtures f ON f.id = p.fixture_id
     CROSS JOIN LATERAL (SELECT (EXISTS (SELECT 1 FROM picks.parlay_legs l WHERE l.pick_id = p.id AND l.added_at >= %(since)s)
                                 OR (p.status = 'qualified' AND p.created_at >= %(since)s)) AS first) x
     WHERE f.kickoff_at > %(at)s
       AND (x.first OR (f.kickoff_at <= %(ahead)s AND p.created_at >= %(since)s AND p.status IN ('shadow', 'qualified', 'published')))
       AND NOT EXISTS (SELECT 1 FROM ai.pick_explanations e WHERE e.pick_id = p.id)
       AND NOT EXISTS (SELECT 1 FROM ai.pick_explanations e JOIN picks.picks q ON q.id = e.pick_id
                        WHERE q.fixture_id = p.fixture_id AND q.market_key = p.market_key AND q.selection = p.selection AND q.line = p.line
                          AND e.version = %(version)s)
     ORDER BY p.fixture_id, p.market_key, p.selection, p.line, x.first DESC, p.id DESC
)
SELECT pick_id FROM due ORDER BY first DESC, kickoff_at, pick_id DESC LIMIT %(n)s
"""
"""IA-277 (second audit, C-01): the picks that entered a parlay or qualified, as before, FIRST; then one pick of every other selection the
board may show (evaluation included) of the matches of the next ``AHEAD`` hours whose SELECTION has no explanation kept yet - the card shows
one selection, whose newest pick changes every hour, and the explanation is about the selection. Nearest kick-off first. IA-286: a selection
explained only by an older version of the rules gets the current one (on a newer pick of it; nothing kept is rewritten)."""
AHEAD: Final = timedelta(hours=36)

INSERT_SQL: Final = """
INSERT INTO ai.pick_explanations (pick_id, fixture_id, decided_at, built_at, kickoff_at, version, basic_version, plan_hash, verdict, conflicts,
                                  rebuildable, explanation, basic, notes, code_version)
VALUES (%(pick)s, %(fixture)s, %(decided)s, %(built)s, %(kickoff)s, %(version)s, %(basic_version)s, %(plan_hash)s, %(verdict)s, %(conflicts)s,
        %(rebuildable)s, %(explanation)s, %(basic)s, %(notes)s, %(code)s)
ON CONFLICT (pick_id) DO NOTHING
"""


def mode(env: Mapping[str, str] | None = None) -> Mode:
    raw = (os.environ if env is None else env).get(SWITCH, "")
    return "shadow" if raw.strip().lower() == "shadow" else "off"


def every_minutes(env: Mapping[str, str] | None = None) -> int:
    raw = (os.environ if env is None else env).get(MINUTES_SWITCH, "")
    try:
        return max(MIN_MINUTES, int(raw))
    except ValueError:
        return EVERY_MINUTES


@dataclass(frozen=True, slots=True)
class RunReport:
    mode: str
    seen: int = 0
    kept: int = 0
    not_rebuildable: int = 0
    failed: int = 0
    errors: tuple[str, ...] = field(default=())

    def as_json(self) -> dict[str, Any]:
        return {"version": VERSION, "mode": self.mode, "seen": self.seen, "kept": self.kept, "not_rebuildable": self.not_rebuildable,
                "failed": self.failed, "errors": list(self.errors)}


def _basic(conn: psycopg.Connection[Any], fixture_id: int, at: datetime) -> tuple[dict[str, Any] | None, list[str]]:
    """The basic chronicle of the match in both languages, and what its own check found (an empty list: it passes)."""
    got = basic_inputs.load(conn, fixture_id, at=at)
    if got is None:
        return None, ["partido_inexistente"]
    both = bc.both(got)
    problems = [f"{lang}: {p}" for lang, c in both.items() for p in bc.check(c)]
    return {lang: c.as_json() for lang, c in both.items()} | {"hash": {lang: c.hash() for lang, c in both.items()}}, problems


def keep_one(conn: psycopg.Connection[Any], pick_id: int, *, at: datetime, code_version: str | None = None) -> str:
    """Build and keep the explanation of one pick as of ``at`` (which is before its kick-off). Returns ``kept``, ``kept_not_rebuildable``,
    ``already`` or ``missing``."""
    got = inputs.explain(conn, pick_id)
    if got is None:
        return "missing"
    explanation, loaded = got
    if at >= loaded.kickoff:
        return "missing"
    documents = loaded.notes.get("documents") or {}
    rebuildable = any(isinstance(d, dict) and d.get("status") == "ok" for d in documents.values())
    basic, problems = _basic(conn, loaded.pick.fixture_id, at)
    notes = {**loaded.notes, "basic_check": problems, "job": VERSION}
    with conn.cursor() as cur:
        cur.execute(INSERT_SQL, {
            "pick": pick_id, "fixture": loaded.pick.fixture_id, "decided": loaded.pick.decided_at, "built": max(at, loaded.pick.decided_at),
            "kickoff": loaded.kickoff, "version": pe.VERSION, "basic_version": None if basic is None else bc.VERSION,
            "plan_hash": explanation.plan_hash, "verdict": explanation.verdict, "conflicts": Jsonb(list(explanation.conflicts)),
            "rebuildable": rebuildable, "explanation": Jsonb(explanation.as_json()), "basic": None if basic is None else Jsonb(basic),
            "notes": Jsonb(notes), "code": code_version})
        if cur.rowcount == 0:
            return "already"
    return "kept" if rebuildable else "kept_not_rebuildable"


def run(conn: psycopg.Connection[Any], *, at: datetime, mode_word: Mode | None = None, code_version: str | None = None) -> RunReport:
    """One pass. With the switch off nothing is read and nothing is written. Never raises on one pick: it is counted and the pass goes on."""
    word = mode() if mode_word is None else mode_word
    if word != "shadow":
        return RunReport(word)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(CANDIDATES_SQL, {"at": at, "since": at - SINCE, "ahead": at + AHEAD, "n": MAX_PER_RUN, "version": pe.VERSION})
        ids = [int(r["pick_id"]) for r in cur.fetchall()]
    kept = lost = failed = 0
    errors: list[str] = []
    for pick_id in ids:
        try:
            with conn.transaction():
                outcome = keep_one(conn, pick_id, at=at, code_version=code_version)
        except Exception as exc:
            failed += 1
            errors.append(f"{pick_id}: {type(exc).__name__}: {exc}"[:200])
            continue
        kept += outcome.startswith("kept")
        lost += outcome == "kept_not_rebuildable"
    return RunReport(word, len(ids), kept, lost, failed, tuple(errors[:5]))


def run_job(conn: psycopg.Connection[Any], *, at: datetime, code_version: str | None = None) -> RunReport:
    r = run(conn, at=at, code_version=code_version)
    conn.commit()
    return r


__all__ = ["EVERY_MINUTES", "JOB", "MAX_PER_RUN", "SWITCH", "VERSION", "RunReport", "every_minutes", "keep_one", "mode", "run", "run_job"]
