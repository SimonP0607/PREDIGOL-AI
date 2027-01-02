"""The evolution loop's daily monitor (``apps/worker/scheduler.py``): the E0 audit of the shadow picks and the prospective evaluation, read from the
database in seconds, turned into memory and proposals (``fbi.research.evolution``). It changes no threshold, model or pick rule.

The weekly research V2 - every model family walked forward against the market on the historical seasons - was retired in January 2027 (IA-684): since 4 Oct
2026 it refused to run, for no season is proven enough to learn from, and what the owner approved in its place is measured forward, on matches nobody has
seen (``fbi.research.protocol``), and told each Monday (``fbi.api.services.aftermath.learning``). What its last run stored stays where it was
(``latest_v2``).
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

import psycopg
from psycopg.rows import dict_row

from fbi.ingestion.ledger import RunCounters, RunLedger
from fbi.research.evolution import learn_from_audit, learn_from_prospective
from fbi.research.pick_audit import audit_picks
from fbi.research.prospective import evaluate_prospective

FREEZE_FILE = Path(__file__).resolve().parents[3] / "data" / "research.frozen"
"""While this file exists (its text says why), no research run trains or stores a model: the experiments' launcher skips
and ``fbi.datasets.versions`` refuses. Set during a data-truth audit - no new models until the data they would learn from is
proven."""


def frozen() -> str | None:
    """Why research is frozen right now, or None."""
    env = os.environ.get("FBI_RESEARCH_FROZEN", "").strip()
    if env and env.lower() not in ("0", "false", "no", "off"):
        return f"FBI_RESEARCH_FROZEN={env}"
    if FREEZE_FILE.exists():
        return FREEZE_FILE.read_text().strip() or str(FREEZE_FILE)
    return None


@dataclass
class MonitorResult:
    settled_picks: int
    prospective_played: int
    prospective_priced: int
    memory: list[int] = field(default_factory=list)
    proposals: list[int] = field(default_factory=list)


def run_monitor(conn: psycopg.Connection[Any], *, at: datetime) -> MonitorResult:
    """Audit + prospective -> memory and proposals, committed together."""
    ledger = RunLedger(conn)
    run_id = ledger.open("research_monitor", params={"at": at.isoformat()})
    counters = RunCounters()
    try:
        audit = audit_picks(conn, at=at)
        prospective = evaluate_prospective(conn, until=at)
        a = learn_from_audit(conn, audit, at=at)
        p = learn_from_prospective(conn, prospective, at=at)
        result = MonitorResult(int(audit.overall.get("n") or 0), prospective.played, prospective.priced,
                               a.memory + p.memory, a.proposals + p.proposals)
        counters.rows_inserted = len(result.memory) + len(result.proposals)
        conn.commit()
    except BaseException:
        conn.rollback()  # nothing half-learned: the ledger close below commits
        raise
    finally:
        ledger.close(run_id, counters, notes="audit + prospective -> memory and proposals, 0 requests")
    return result


def latest_v2(conn: psycopg.Connection[Any]) -> dict[str, Any] | None:
    """The newest stored research-V2 run: its name, commit, model code and dataset version (both null for a run
    stored before 5 Oct 2026, which recorded neither) and when it finished."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SELECT name, code_version, environment->>'model_code' AS model_code, "
                    "environment->>'dataset_version' AS dataset_version, finished_at FROM analytics.experiments "
                    "WHERE run_label = 'RESEARCH_V2' AND kind = 'backtest' AND status = 'completed' "
                    "ORDER BY id DESC LIMIT 1")
        row = cur.fetchone()
    return None if row is None else dict(row)
