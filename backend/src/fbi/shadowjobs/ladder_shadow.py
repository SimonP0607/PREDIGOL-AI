"""The worker's job of the shadow of the coherent line ladder (RP-2.2, ``LAD-P1``): read the figures of the next matches, project them, keep both.

``FBI_LADDER_SHADOW`` = ``off`` (the default; anything not understood is ``off``) or ``shadow``. Off, the worker does not even schedule the job. In the shadow, every
``FBI_LADDER_SHADOW_MINUTES`` (30 by default) one pass takes the single figures (``forecast-v2``) of every tracked match that kicks off between 3 and 4.5 hours from now
and has not been photographed yet, projects each set with both readings of ``fbi.forecasting.ladder`` and writes the stored figure, its two projections and the violations
of the battery of each set into ``intel.ladder_shadow`` and ``intel.ladder_shadow_matches`` (revision 0185). One photograph per match, append-only: the first pass that
finds a match in that window takes it, and nothing rewrites it (the window holds three passes at the default cadence, so one failed pass does not lose the match).
At most ``MAX_FIXTURES`` matches a pass, nearest kick-off first.

Reads: the numbers and prices as of now (``fbi.forecasting.market_reader``), the calibration state. Writes: only those two tables. No provider, no model, no text; nothing it
writes is read by a decision, a pick or a page.
"""

from __future__ import annotations

import os
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from fbi.forecasting import battery, battery_audit, ladder

SWITCH: Final = "FBI_LADDER_SHADOW"
JOB: Final = "ladder_shadow"
FLOOR: Final = timedelta(hours=3)
CEILING: Final = timedelta(hours=4, minutes=30)
MAX_FIXTURES: Final = 60
LOCK: Final = 0x1A218
TIMEOUT_MS: Final = 95_000


def mode(env: Mapping[str, str] | None = None) -> str:
    e = os.environ if env is None else env
    return "shadow" if e.get(SWITCH, "off").strip().lower() == "shadow" else "off"


def every_minutes(env: Mapping[str, str] | None = None) -> int:
    e = os.environ if env is None else env
    try:
        value = int(e.get("FBI_LADDER_SHADOW_MINUTES", "30").strip())
    except ValueError:
        return 30
    return value if 10 <= value <= 120 else 30


DUE_SQL: Final = """
SELECT f.id, f.kickoff_at
  FROM core.fixtures f
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
 WHERE c.is_tracked AND f.status_group = 'scheduled'
   AND f.kickoff_at > %(at)s + %(floor)s AND f.kickoff_at <= %(at)s + %(ceiling)s
   AND NOT EXISTS (SELECT 1 FROM intel.ladder_shadow_matches m WHERE m.fixture_id = f.id)
 ORDER BY f.kickoff_at, f.id
"""
FIGURE_SQL: Final = """
INSERT INTO intel.ladder_shadow (fixture_id, market, selection, line, kickoff_at, taken_at, win, push, lo, hi,
                                 half_win, half_push, half_kind, pooled_win, pooled_push, pooled_kind)
VALUES (%(fixture_id)s, %(market)s, %(selection)s, %(line)s, %(kickoff_at)s, %(taken_at)s, %(win)s, %(push)s, %(lo)s, %(hi)s,
        %(half_win)s, %(half_push)s, %(half_kind)s, %(pooled_win)s, %(pooled_push)s, %(pooled_kind)s)
ON CONFLICT DO NOTHING
"""
MATCH_SQL: Final = """
INSERT INTO intel.ladder_shadow_matches (fixture_id, kickoff_at, taken_at, version, figures, stored_violations, half_violations, pooled_violations)
VALUES (%(fixture_id)s, %(kickoff_at)s, %(taken_at)s, %(version)s, %(figures)s, %(stored)s, %(half)s, %(pooled)s)
ON CONFLICT DO NOTHING
"""

FiguresFn = Callable[[psycopg.Connection[Any], list[int], datetime], Mapping[int, Sequence[battery.Figure]]]


def violations(figures: Sequence[battery.Figure]) -> dict[str, int]:
    """The violations of the battery by test (a key per test, as text, so the JSON is stable)."""
    return {str(t): n for t, n in battery.check(figures).by_test().items()}


def rows_of(fixture_id: int, kickoff_at: datetime, at: datetime, stored: Sequence[battery.Figure]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """The rows of one match: its figures, each with its projection under both readings, and the row of the match. Pure."""
    half = ladder.project(stored, mode="half")
    pooled = ladder.project(stored, mode="pooled")
    kinds = {mode_: {m.key: m.kind for m in p.moves} for mode_, p in (("half", half), ("pooled", pooled))}
    by_half = {f.key: f for f in half.figures}
    by_pooled = {f.key: f for f in pooled.figures}
    rows = []
    for f in sorted(stored, key=lambda x: x.key):
        h, p = by_half[f.key], by_pooled[f.key]
        rows.append({"fixture_id": fixture_id, "market": f.market, "selection": f.selection, "line": f.line, "kickoff_at": kickoff_at, "taken_at": at,
                     "win": f.win, "push": f.push, "lo": f.lo, "hi": f.hi, "half_win": h.win, "half_push": h.push, "half_kind": kinds["half"].get(f.key, "none"),
                     "pooled_win": p.win, "pooled_push": p.push, "pooled_kind": kinds["pooled"].get(f.key, "none")})
    match = {"fixture_id": fixture_id, "kickoff_at": kickoff_at, "taken_at": at, "version": ladder.VERSION, "figures": len(rows),
             "stored": violations(stored), "half": violations(half.figures), "pooled": violations(pooled.figures)}
    return rows, match


@dataclass
class PassReport:
    due: int = 0
    fixtures: int = 0
    figures: int = 0
    refused_stored: int = 0
    refused_half: int = 0
    refused_pooled: int = 0
    errors: list[str] = field(default_factory=list)
    kinds: Counter[str] = field(default_factory=Counter)

    def as_json(self) -> dict[str, Any]:
        return {"due": self.due, "fixtures": self.fixtures, "figures": self.figures, "refused_stored": self.refused_stored, "refused_half": self.refused_half,
                "refused_pooled": self.refused_pooled, "errors": self.errors[:20]}


def default_figures(conn: psycopg.Connection[Any], ids: list[int], at: datetime) -> Mapping[int, Sequence[battery.Figure]]:
    from fbi.forecasting.market_reader import figures_at
    from fbi.intel.calibration import calibration_state

    sets = figures_at(conn, ids, at=at, cal=calibration_state(conn, at=at))
    return {fid: battery_audit.figures_of(fs) for fid, fs in sets.items()}


def run_pass(conn: psycopg.Connection[Any], *, now: datetime, figures_fn: FiguresFn = default_figures, commit: bool = True, limit: int = MAX_FIXTURES) -> PassReport:
    """One pass. Each match is its own transaction (a savepoint without ``commit``): one that fails is counted and the pass goes on."""
    rep = PassReport()
    got = conn.execute("SELECT pg_try_advisory_lock(%s)", (LOCK,)).fetchone()
    if not got or not got[0]:
        rep.errors.append("another pass holds the lock")
        return rep
    try:
        if commit:
            conn.execute(f"SET statement_timeout = {TIMEOUT_MS}")
        with conn.cursor(row_factory=dict_row) as cur:
            due = [(int(r["id"]), r["kickoff_at"]) for r in cur.execute(DUE_SQL, {"at": now, "floor": FLOOR, "ceiling": CEILING}).fetchall()][:limit]
        rep.due = len(due)
        if commit:
            conn.commit()
        sets = figures_fn(conn, [f for f, _ in due], now) if due else {}
        for fid, kickoff in due:
            figs = list(sets.get(fid, ()))
            if not figs:
                continue
            try:
                rows, match = rows_of(fid, kickoff, now, figs)
                with conn.transaction():
                    for r in rows:
                        conn.execute(FIGURE_SQL, r)
                    conn.execute(MATCH_SQL, {**match, "stored": Jsonb(match["stored"]), "half": Jsonb(match["half"]), "pooled": Jsonb(match["pooled"])})
                rep.fixtures += 1
                rep.figures += len(rows)
                rep.refused_stored += any(match["stored"].values())
                rep.refused_half += any(match["half"].values())
                rep.refused_pooled += any(match["pooled"].values())
                rep.kinds.update(r["pooled_kind"] for r in rows)
            except (psycopg.Error, ValueError, KeyError) as exc:
                rep.errors.append(f"{fid}: {type(exc).__name__}: {exc}"[:300])
        if commit:
            conn.commit()
    finally:
        if commit:
            conn.rollback()
        conn.execute("SELECT pg_advisory_unlock(%s)", (LOCK,))
        if commit:
            conn.commit()
    return rep
