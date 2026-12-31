"""PrediGol Intelligence's jobs and their record (``intel.runs``): what ran, when, how long, what it did, what failed.

    intel_decide   every 15 minutes (the first at 00:10 Bogotá, after the AI opens the day at 00:05): the decision
                   layer over the next 36 hours (``fbi.intel.decision.decide``); once the AI has read the day (its
                   first passes done, or 06:00 Bogotá), the PICKS DEL DÍA of daily-set-v7 and its parlays
    intel_nightly  07:50 Bogotá, after the AI's own learning (07:35): outcomes and closing-line value of the
                   decisions, post-mortems pm-v5, the longitudinal memory of yesterday (with what the days before it
                   learned late booked inside), calibration (prospective evaluation, refits, promotions by the gates),
                   the leakage audit of yesterday's decisions, the hypotheses that wait, classified by the rule the
                   owner approved (``fbi.research.triage``), the ones the calibration experiment answers, and the
                   DAILY LEARNING REPORT
    intel_weekly   Monday 04:40 Bogotá: the market catalogue, the market discovery engine, the matrix of markets and - only when
                   ``FBI_PATTERN_SEARCH`` says so - the search for patterns in the settled decisions (``fbi.research.pattern_search``)

The jobs take ``after``: steps the caller wants run right after one of the job's own (``with_extra``). The worker uses it to add the
decision, the settlement, the post-mortem and the memory of the FAMILIES (``fbi.familydecisions.decide`` / ``.outcomes`` / ``.postmortem`` /
``.memory``, in shadow, off unless ``FBI_FAMILY_DECISIONS`` says so; docs/owner/CICLO_FAMILIAS_F11.md) without this package importing them: they
sit above it, and a package below may not know the one above.

One run of each kind at a time (advisory locks); a run that dies is closed as ``interrupted`` by the next worker
(``recover_interrupted``). Every step commits on its own, so a failure part-way keeps what was done and is written in
the run's ``errors``. Zero API-Football requests and zero language-model calls: everything here reads the database.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

import psycopg
import structlog
from psycopg.rows import tuple_row
from psycopg.types.json import Jsonb

from fbi.ai.calendar import local_day
from fbi.core.decision_versions import (
    DECISION_FAMILIES,
    MEMORY_FAMILIES,
    OUTCOME_FAMILIES,
    POSTMORTEM_FAMILIES,
)
from fbi.core.version import code_version

log = structlog.get_logger(__name__)

LOCKS = {"decide": 7310076, "nightly": 7310077, "weekly": 7310078, "calibrate": 7310077, "select": 7310076,
         "backfill": 7310079, "manual": 7310079}


Step = tuple[str, Callable[[], Any]]
"""A step of a job: its name in the run's record, and what it does."""
Extra = Mapping[str, Sequence[Step]]
"""Steps another package asks a job to run: for the name of one of the job's own steps, the steps to run right after it. The caller (the
worker) builds them; this package does not import the packages they come from (``tests/unit/test_architecture.py`` holds the layering)."""


def with_extra(steps: list[Step], after: Extra | None) -> list[Step]:
    """The steps of a job with the extra ones spliced in after the step they name. A name that is not a step of the job is an error: a step that
    was asked for and never ran must not pass in silence."""
    if not after:
        return steps
    unknown = sorted(set(after) - {name for name, _ in steps})
    if unknown:
        raise ValueError(f"extra steps asked to run after {unknown}, which are not steps of this job ({[name for name, _ in steps]})")
    out: list[Step] = []
    for name, fn in steps:
        out.append((name, fn))
        out.extend(after.get(name, ()))
    return out


@dataclass
class RunReport:
    run_id: int | None = None
    status: str = "ok"
    counts: dict[str, Any] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)


def versions() -> dict[str, str]:
    from fbi.intel import (
        calibration,
        day_priority,
        decision,
        discovery,
        leakage,
        leakage_v10,
        leakage_v11,
        leakage_v12,
        memory,
        outcomes,
        postmortem,
        report,
        score,
        stake,
    )

    return {"decision": decision.VERSION, "score": score.VERSION, "stake": stake.VERSION,
            "calibration": calibration.VERSION, "calib_gate": calibration.GATE_VERSION,
            "edge_gate": calibration.EDGE_GATE_VERSION, "outcome": outcomes.VERSION, "postmortem": postmortem.VERSION,
            "memory": memory.VERSION, "report": report.VERSION, "discovery": discovery.VERSION,
            "leakage": leakage.VERSION, "leakage_v10": leakage_v10.VERSION, "leakage_v11": leakage_v11.VERSION, "leakage_v12": leakage_v12.VERSION,
            "selection": decision.RULE_DAY, "day_priority": day_priority.VERSION,
            "decision_families": DECISION_FAMILIES, "outcome_families": OUTCOME_FAMILIES,
            "postmortem_families": POSTMORTEM_FAMILIES, "memory_families": MEMORY_FAMILIES}


def open_run(conn: psycopg.Connection[Any], job: str, *, at: datetime) -> int:
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute("INSERT INTO intel.runs (job, started_at, status, code_version, versions) "
                    "VALUES (%s, %s, 'running', %s, %s) RETURNING id", (job, at, code_version(), Jsonb(versions())))
        row = cur.fetchone()
    conn.commit()
    assert row is not None
    return int(row[0])


def close_run(conn: psycopg.Connection[Any], run_id: int, report: RunReport, *, started: float) -> None:
    conn.rollback()
    with conn.cursor() as cur:
        cur.execute("UPDATE intel.runs SET finished_at = clock_timestamp(), status = %s, duration_ms = %s, counts = %s, "
                    "errors = %s WHERE id = %s",
                    (report.status, int((time.monotonic() - started) * 1000), Jsonb(_jsonable(report.counts)),
                     Jsonb(report.errors[-20:]), run_id))
    conn.commit()


def _jsonable(x: Any) -> Any:
    if isinstance(x, dict):
        return {str(k): _jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, set)):
        return [_jsonable(v) for v in x]
    if isinstance(x, (int, float, str, bool)) or x is None:
        return x
    return str(x)


def recover_interrupted(conn: psycopg.Connection[Any], *, before: datetime) -> int:
    """Close the runs a previous worker left open (it died with them)."""
    try:
        with conn.cursor() as cur:
            cur.execute("UPDATE intel.runs SET status = 'interrupted', finished_at = clock_timestamp(), "
                        "errors = errors || '[\"the worker stopped during the run\"]'::jsonb "
                        "WHERE status = 'running' AND started_at < %s", (before,))
            n = max(cur.rowcount, 0)
        conn.commit()
        return n
    except psycopg.errors.UndefinedTable:
        conn.rollback()
        return 0


def _locked(conn: psycopg.Connection[Any], job: str) -> bool:
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute("SELECT pg_try_advisory_lock(%s)", (LOCKS[job],))
        row = cur.fetchone()
    conn.commit()
    return bool(row and row[0])


def _unlock(conn: psycopg.Connection[Any], job: str) -> None:
    conn.rollback()
    with conn.cursor() as cur:
        cur.execute("SELECT pg_advisory_unlock(%s)", (LOCKS[job],))
    conn.commit()


def _run(conn: psycopg.Connection[Any], job: str, at: datetime, steps: list[tuple[str, Callable[[], Any]]]) -> RunReport:
    report = RunReport()
    if not _locked(conn, job):
        report.status = "skipped"
        report.counts["busy"] = 1
        return report
    started = time.monotonic()
    try:
        report.run_id = open_run(conn, job, at=at)
        for name, fn in steps:
            t0 = time.monotonic()
            try:
                result = fn()
                conn.commit()
                report.counts[name] = result
            except Exception as exc:  # a step's failure is recorded; the others still run
                conn.rollback()
                report.status = "partial"
                report.errors.append(f"{name}: {type(exc).__name__}: {exc}"[:400])
                log.error("intel.step_failed", job=job, step=name, error=f"{type(exc).__name__}: {exc}"[:300])
            report.counts[f"{name}_ms"] = int((time.monotonic() - t0) * 1000)
        if report.errors and len(report.errors) == len(steps):
            report.status = "failed"
        close_run(conn, report.run_id, report, started=started)
    finally:
        _unlock(conn, job)
    return report


def run_decide(conn: psycopg.Connection[Any], *, at: datetime, after: Extra | None = None) -> RunReport:
    from fbi.intel.decision import decide, select_day
    from fbi.picks.daily import day_ready

    def _decide() -> dict[str, Any]:
        r, _ = decide(conn, at=at)
        return {"candidates": r.candidates, "evaluated": r.evaluated, "written": r.written, "by_state": r.by_state,
                "by_context": r.by_context}

    def _select() -> dict[str, int]:
        try:
            ready = day_ready(conn, at=at)
        except psycopg.Error:
            conn.rollback()
            ready = False
        picks, parlays = select_day(conn, at=at, ready=ready)
        return {"ready": int(ready), "picks": picks, "parlays": parlays}

    return _run(conn, "decide", at, with_extra([("decide", _decide), ("select", _select)], after))


def memory_step(conn: psycopg.Connection[Any], *, at: datetime) -> dict[str, int]:
    """The nightly memory: yesterday's rows. What the days before it learned late (a match settled after its day was
    written, a night the worker missed) is booked inside them - the memory never writes to a day that has its row.

    memory-v4 continues its own rows and nothing else, and its first day is ``LINEAGE_START``: until ``python -m scripts.memory rebuild``
    has built the days up to yesterday, a night writes nothing (and says so), because a row written alone would give its entity a state
    that forgets every day before it - and a rebuild afterwards could not put them back (rows are never rewritten)."""
    from fbi.intel.memory import LINEAGE_START, build_memory, lineage_started

    day = local_day(at) - timedelta(days=1)
    if day > LINEAGE_START and not lineage_started(conn, day):
        return {day.isoformat(): 0, "waiting_for_rebuild": 1}
    return {day.isoformat(): build_memory(conn, day=day, at=at)}


def postmortems_step(conn: psycopg.Connection[Any], *, at: datetime) -> dict[str, int]:
    """The nightly post-mortem (plan F8): every selection that finished is studied once, then the matches as a whole. The learning
    cycle of the AI runs the same two functions earlier in the day; whichever runs first writes, the other finds it all written."""
    from fbi.intel.match_review import review_matches
    from fbi.intel.postmortem import study

    selections = study(conn, at=at)
    conn.commit()
    matches = review_matches(conn, at=at)
    return {"selections": selections.studied, "matches": matches.matches, "memory_events": selections.memory_events + matches.memory_events,
            "left": selections.left, "errors": len(selections.errors) + len(matches.errors)}


def run_nightly(conn: psycopg.Connection[Any], *, at: datetime, after: Extra | None = None) -> RunReport:
    from fbi.intel.calibration import run_calibration
    from fbi.intel.leakage import audit_day
    from fbi.intel.leakage_v10 import audit_day as audit_day_v10
    from fbi.intel.leakage_v11 import audit_day as audit_day_v11
    from fbi.intel.leakage_v12 import audit_day as audit_day_v12
    from fbi.intel.leakage_v12 import nights_due
    from fbi.intel.outcomes import settle_decisions
    from fbi.intel.report import days_to_report, write_report
    from fbi.market import closing_consensus

    today = local_day(at)
    calib: dict[str, Any] = {}

    def _calibration() -> dict[str, Any]:
        r = run_calibration(conn, at=at)
        calib.update({"fitted": r.fitted, "promoted": r.promoted, "retired": r.retired,
                      "edge_changes": r.edge_changes, "evaluations": r.evaluations, "summary": r.summary})
        return {k: v for k, v in calib.items() if k != "summary"}

    def _audit() -> dict[str, Any]:
        out = audit_day(conn, day=today - timedelta(days=1), at=at)
        return {k: v["violations"] for k, v in out.items()} | {"checked": sum(v["checked"] for v in out.values())}

    def _audit_v10() -> dict[str, Any]:
        # IA-061: the rules v9 did not have, in their own version and their own step - a failure here never costs v9's rows, which Gate B reads
        out = audit_day_v10(conn, day=today - timedelta(days=1), at=at)
        return {k: v["violations"] for k, v in out.items()} | {"checked": sum(v["checked"] for v in out.values())}

    def _audit_v11() -> dict[str, Any]:
        # IA-662 and IA-663: four rules of v9 said again, after v9 and v10 and in their own step: the newest row of a night and rule is the one the consoles show
        out = audit_day_v11(conn, day=today - timedelta(days=1), at=at)
        return {k: v["violations"] for k, v in out.items()} | {"checked": sum(v["checked"] for v in out.values())}

    def _audit_v12() -> dict[str, Any]:
        # IA-686: ``slice_known`` said again, for the matches the provider moves earlier; the last of the four, for Gate B reads the newest row of a night and rule
        nights = {day: audit_day_v12(conn, day=day, at=at) for day in nights_due(conn, last=today - timedelta(days=1))}
        out = nights[today - timedelta(days=1)]
        return {k: v["violations"] for k, v in out.items()} | {"checked": sum(v["checked"] for v in out.values()), "nights": len(nights)}

    def _report() -> dict[str, Any]:
        return {d.isoformat(): write_report(conn, day=d, at=at) for d in days_to_report(at)}

    def _triage() -> dict[str, Any]:
        # IA-670: before the evidence of the night is added, so that what is put away does not go on growing
        from fbi.research import triage

        return triage.run(conn, at=at)

    def _hypotheses() -> int:
        return link_hypotheses(conn, at=at, calibration=calib)

    return _run(conn, "nightly", at, with_extra([
        ("outcomes", lambda: settle_decisions(conn, at=at)),
        ("real_close", lambda: closing_consensus.step(conn, at=at)),
        ("postmortems", lambda: postmortems_step(conn, at=at)),
        ("memory", lambda: memory_step(conn, at=at)),
        ("calibration", _calibration),
        ("leakage_audit", _audit),
        ("leakage_audit_v10", _audit_v10),
        ("leakage_audit_v11", _audit_v11),
        ("leakage_audit_v12", _audit_v12),
        ("triage", _triage),
        ("hypotheses", _hypotheses),
        ("report", _report),
    ], after))


def run_weekly(conn: psycopg.Connection[Any], *, at: datetime) -> RunReport:
    from fbi.intel.discovery import run_discovery

    holder: dict[str, int] = {}

    def _discovery() -> dict[str, Any]:
        with conn.cursor(row_factory=tuple_row) as cur:
            cur.execute("SELECT id FROM intel.runs WHERE job = 'weekly' AND status = 'running' ORDER BY id DESC LIMIT 1")
            row = cur.fetchone()
        holder["run"] = int(row[0]) if row else 0
        return run_discovery(conn, at=at, run_id=holder["run"])

    def _catalogue() -> dict[str, Any]:
        from fbi.market import catalogue

        return catalogue.sync(conn).as_dict()

    def _matrix() -> dict[str, Any]:
        from fbi.market import matrix

        generated = matrix.generate(conn, at=at)
        run = matrix.store(conn, generated)
        return {"run": run, "verdicts": generated["summary"]["by_verdict"], "duration_ms": generated["duration_ms"]}

    def _patterns() -> dict[str, Any]:
        from fbi.research import pattern_search

        out = pattern_search.weekly(conn, at=at)
        from fbi.research import decision_groups

        if decision_groups.mode() != "off":  # RP-8.5: the fixed groups of decisions go in the same step, so the weekly job keeps its steps and their order
            out["decision_groups"] = decision_groups.weekly(conn, at=at)
        return out

    def _learning_analyst() -> dict[str, Any]:
        from fbi.ai.agents import analyst
        from fbi.ai.config import AiSettings

        settings = AiSettings.from_env()
        if not settings.learning_analyst:
            return {"skipped": "switch_off"}
        return analyst.run(conn, settings, at=at)

    # the catalogue first (the links of the definitions are what the discovery reads), the matrix after it (it reads the registry the
    # discovery has just written), the search for patterns last (it only reads the decisions, and does nothing unless FBI_PATTERN_SEARCH
    # says so); the Learning Analyst (phase 5: it reads the week's attributions, sends them to the Batch of the LAB and writes nothing now) sits
    # before the matrix, and does nothing unless FBI_AI_LEARNING_ANALYST says so; a step that fails does not stop the others
    return _run(conn, "weekly", at, [("catalogue", _catalogue), ("discovery", _discovery), ("learning_analyst", _learning_analyst),
                                     ("matrix", _matrix), ("patterns", _patterns)])


# ── the hypotheses the calibration experiment answers ────────────────────────────────────────────────────────────

HYPOTHESIS_PATTERN = r"(sobreconfi|sobreestim|inflad|calibr|contraer p_model|por detr[aá]s del cierre|overconfid)"


def link_hypotheses(conn: psycopg.Connection[Any], *, at: datetime, calibration: dict[str, Any]) -> int:
    """The hypotheses about the model's overconfidence get the calibration experiment's evidence: an ACCEPTED or
    RUNNING one moves to SHADOW (the calibrators are measured prospectively) with the walk-forward outcome; a PROPOSED
    or INVESTIGATING one keeps its status (the owner decides) and gets the evidence appended to its history. Once per
    day per hypothesis."""
    from fbi.research.evolution import DecisionError, advance

    summary = calibration.get("summary") or {}
    if not summary:
        return 0
    evidence = {k: v.get("fits") for k, v in summary.items() if v.get("fits")}
    if not evidence:
        return 0
    outcome = {"experiment": "cal-logit2-v1 walk-forward", "at": at.isoformat(), "by_market_model": evidence,
               "gate_passed": False, "note": "calibration corrects the overconfidence; no market has validated edge"}
    n = 0
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute("SELECT id, status, stage_history FROM analytics.research_hypotheses "
                    "WHERE (title ~* %(p)s OR hypothesis ~* %(p)s) AND status IN ('PROPOSED', 'INVESTIGATING', "
                    "'ACCEPTED', 'RUNNING', 'SHADOW')", {"p": HYPOTHESIS_PATTERN})
        rows = cur.fetchall()
    day = local_day(at).isoformat()
    for hid, status, history in rows:
        if any((h or {}).get("experiment") == "cal-logit2-v1" and str((h or {}).get("at", ""))[:10] == day
               for h in (history or [])):
            continue
        note = ("Experimento de calibración por mercado (cal-logit2-v1, walk-forward diario): ver outcome. "
                "La sobreconfianza se corrige; ningún mercado muestra edge validado contra el cierre.")
        if status in ("ACCEPTED", "RUNNING"):
            try:
                advance(conn, int(hid), stage="SHADOW", at=at, outcome=outcome, note=note)
                n += 1
                continue
            except DecisionError:
                conn.rollback()
        with conn.cursor() as cur:
            cur.execute("UPDATE analytics.research_hypotheses SET stage_history = stage_history || "
                        "jsonb_build_array(jsonb_build_object('at', %s::timestamptz, 'by', 'system', "
                        "'experiment', 'cal-logit2-v1', 'note', %s::text, 'evidence', %s::jsonb)) WHERE id = %s",
                        (at, note, Jsonb(evidence), int(hid)))
            n += max(cur.rowcount, 0)
    return n
