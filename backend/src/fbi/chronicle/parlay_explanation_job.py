"""The explanation of a parlay, KEPT BEFORE ITS FIRST MATCH, IN SHADOW (IA-259): ``parlay-explanation-job-v1``. Born OFF.

WHY. IA-254 keeps the explanation of each pick when it is first seen; a parlay needs the same: its joint risk, its weakest selection and which checks
it met depend on the prices and on the explanations of its picks as they were BEFORE the matches. Rebuilt a day later they are not those.

SWITCH ``FBI_PARLAY_EXPLANATIONS``: ``off`` (default, and any other word) - nothing is read and nothing is written; ``shadow`` - every
``FBI_PARLAY_EXPLANATIONS_MINUTES`` (15 by default, 5 at least) the worker takes the parlays that are READY, were made in the last day, have none
of their matches started and no explanation yet (at most ``MAX_PER_RUN`` a pass, newest first), builds each one's explanation
(``fbi.chronicle.parlay_explanation_inputs.explain``: ``parlay-explanation-v1`` from the stored parlay and the explanation of each of its picks) and
keeps it in ``ai.parlay_explanations``.

WHAT IS WRITTEN: ``ai.parlay_explanations`` only, one row per parlay, append-only, built BEFORE the first match (the table refuses otherwise). A
parlay that already has its row is never rebuilt: the first copy is the original. Nothing of PrediGol Intelligence: no packet, no state, no
decision, no pick, no probability, no price. NO MODEL IS CALLED AND NOTHING IS SPENT: every sentence is a template of the explanation.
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

from fbi.chronicle import parlay_explanation as px
from fbi.chronicle import parlay_explanation_inputs as inputs

log = structlog.get_logger(__name__)

VERSION: Final = "parlay-explanation-job-v1"
JOB: Final = "parlay_explanations"
SWITCH: Final = "FBI_PARLAY_EXPLANATIONS"
MINUTES_SWITCH: Final = "FBI_PARLAY_EXPLANATIONS_MINUTES"
EVERY_MINUTES: Final = 15
MIN_MINUTES: Final = 5
MAX_PER_RUN: Final = 20
SINCE: Final = timedelta(days=1)
"""How far back a parlay's readiness is looked for: what is older was already lost or already kept."""

Mode = Literal["off", "shadow"]

CANDIDATES_SQL: Final = """
SELECT p.id AS parlay_id FROM picks.parlays p
 WHERE p.status = 'READY' AND p.ready_at IS NOT NULL AND p.ready_at >= %(since)s
   AND NOT EXISTS (SELECT 1 FROM ai.parlay_explanations e WHERE e.parlay_id = p.id)
   AND NOT EXISTS (SELECT 1 FROM picks.parlay_legs l JOIN core.fixtures f ON f.id = l.fixture_id
                    WHERE l.parlay_id = p.id AND f.kickoff_at <= %(at)s)
   AND EXISTS (SELECT 1 FROM picks.parlay_legs l WHERE l.parlay_id = p.id)
 ORDER BY p.id DESC LIMIT %(n)s
"""
LEGS_SQL: Final = """
SELECT l.leg_no, l.pick_id, l.fixture_id, l.market_key, l.selection, l.line, l.odds, l.p_low, f.kickoff_at
  FROM picks.parlay_legs l JOIN core.fixtures f ON f.id = l.fixture_id
 WHERE l.parlay_id = %(id)s ORDER BY l.leg_no
"""
INSERT_SQL: Final = """
INSERT INTO ai.parlay_explanations (parlay_id, kind, source, ready_at, built_at, first_kickoff_at, version, verdict, n_legs, one_in, failed,
                                    unmeasured, legs, explanation, notes, code_version)
VALUES (%(parlay)s, %(kind)s, %(source)s, %(ready)s, %(built)s, %(kickoff)s, %(version)s, %(verdict)s, %(n)s, %(one_in)s, %(failed)s,
        %(unmeasured)s, %(legs)s, %(explanation)s, %(notes)s, %(code)s)
ON CONFLICT (parlay_id) DO NOTHING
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
    no_combinable: int = 0
    failed: int = 0
    errors: tuple[str, ...] = field(default=())

    def as_json(self) -> dict[str, Any]:
        return {"version": VERSION, "mode": self.mode, "seen": self.seen, "kept": self.kept, "no_combinable": self.no_combinable,
                "failed": self.failed, "errors": list(self.errors)}


def keep_one(conn: psycopg.Connection[Any], parlay_id: int, *, at: datetime, code_version: str | None = None) -> str:
    """Build and keep the explanation of one parlay as of ``at``. Returns ``kept``, ``kept_no_combinable``, ``already`` or ``missing`` (it does not
    exist, is not ready or one of its matches had started)."""
    got = inputs.explain(conn, parlay_id)
    if got is None:
        return "missing"
    explanation, loaded = got
    parlay = loaded.parlay
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(LEGS_SQL, {"id": parlay_id})
        rows = cur.fetchall()
    if not rows or parlay.ready_at is None:
        return "missing"
    first = min(r["kickoff_at"] for r in rows)
    if at >= first:
        return "missing"
    verdicts = {leg.leg_no: leg.verdict for leg in parlay.legs}
    legs = [{"leg_no": int(r["leg_no"]), "pick_id": int(r["pick_id"]), "fixture_id": int(r["fixture_id"]), "market_key": r["market_key"],
             "selection": r["selection"], "line": float(r["line"]), "odds": float(r["odds"]), "p_low": float(r["p_low"]),
             "kickoff_at": r["kickoff_at"].isoformat(), "pick_verdict": verdicts.get(int(r["leg_no"]))} for r in rows]
    with conn.cursor() as cur:
        cur.execute(INSERT_SQL, {
            "parlay": parlay_id, "kind": loaded.notes.get("kind"), "source": parlay.source, "ready": parlay.ready_at,
            "built": max(at, parlay.ready_at), "kickoff": first, "version": px.VERSION, "verdict": explanation.verdict, "n": len(rows),
            "one_in": explanation.one_in, "failed": Jsonb(list(explanation.failed())), "unmeasured": Jsonb(list(explanation.unmeasured())),
            "legs": Jsonb(legs), "explanation": Jsonb(explanation.as_json()),
            "notes": Jsonb({**loaded.notes, "job": VERSION}), "code": code_version})
        if cur.rowcount == 0:
            return "already"
    return "kept" if explanation.verdict == px.COMBINABLE else "kept_no_combinable"


def run(conn: psycopg.Connection[Any], *, at: datetime, mode_word: Mode | None = None, code_version: str | None = None) -> RunReport:
    """One pass. With the switch off nothing is read and nothing is written. Never raises on one parlay: it is counted and the pass goes on."""
    word = mode() if mode_word is None else mode_word
    if word != "shadow":
        return RunReport(word)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(CANDIDATES_SQL, {"at": at, "since": at - SINCE, "n": MAX_PER_RUN})
        ids = [int(r["parlay_id"]) for r in cur.fetchall()]
    kept = bad = failed = 0
    errors: list[str] = []
    for parlay_id in ids:
        try:
            with conn.transaction():
                outcome = keep_one(conn, parlay_id, at=at, code_version=code_version)
        except Exception as exc:
            failed += 1
            errors.append(f"{parlay_id}: {type(exc).__name__}: {exc}"[:200])
            continue
        kept += outcome.startswith("kept")
        bad += outcome == "kept_no_combinable"
    return RunReport(word, len(ids), kept, bad, failed, tuple(errors[:5]))


def run_job(conn: psycopg.Connection[Any], *, at: datetime, code_version: str | None = None) -> RunReport:
    r = run(conn, at=at, code_version=code_version)
    conn.commit()
    return r


__all__ = ["EVERY_MINUTES", "JOB", "MAX_PER_RUN", "SWITCH", "VERSION", "RunReport", "every_minutes", "keep_one", "mode", "run", "run_job"]
