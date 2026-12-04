"""The daily report of the parlay laboratory (IA-260, ``parlay-lab-report-v1``) and the registration of its pre-registered hypotheses.

On the first pass after a product day ends (Bogota time) the report of that day is built once and kept: the figures of the laboratory as they were then
(totals, the evaluation by group of ``parlay-lab-eval-v1``, the EFFECTIVE sample, the hypotheses of ``parlay-lab-patterns-v1`` with their rung). It is
history: it is never rewritten, so what the laboratory knew on each day can be audited. Nothing reads it to decide or advise, and no reader sees it; the hypothetical
return is per nominal unit and changes nothing (D8).

The effective sample matters more than the number of combinations: the laboratory draws many combinations from few matches, so the report states how
many distinct selections, matches and independent clusters (combinations that share a selection are one cluster) stand behind its totals.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, datetime, timedelta
from typing import Any, Final

import psycopg

from fbi.parlaylab import evaluate as ev
from fbi.parlaylab import patterns as pt
from fbi.parlaylab.preregistered import PREREGISTERED
from fbi.picks import parlay_lab_store as store
from fbi.picks.daily import DAY_TZ, product_day

VERSION: Final = "parlay-lab-report-v1"


def hypotheses_from(items: Sequence[Mapping[str, Any]]) -> list[pt.Hypothesis]:
    return [pt.Hypothesis(key=i["key"], title=i["title"], statement=i["statement"], metric=i["metric"], group=i["group_filter"],
                          baseline=i["baseline_filter"], direction=i["direction"], registered_at=i["registered_at"]) for i in items]


def sample_facts(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """What stands behind the totals: distinct selections and matches, independent clusters, days with settled combinations."""
    comp = pt.clusters(rows)
    settled = [r for r in rows if r.get("result") is not None]
    return {"combinations": len(rows), "distinct_selections": len({p for r in rows for p in r["pick_ids"]}),
            "distinct_matches": len({f for r in rows for f in r["fixture_ids"]}), "clusters": len(set(comp.values())),
            "settled_combinations": len(settled), "settled_clusters": len({comp[int(r["id"])] for r in settled}),
            "days_with_settled": len({r["day"] for r in settled}),
            "status": ev.sample_status(len(settled), len({comp[int(r["id"])] for r in settled}), len({r["day"] for r in settled})),
            "minimums": ev.minimums(),
            "note": ("Las combinaciones comparten selecciones y partidos: la muestra efectiva es la de grupos independientes (clusters), "
                     "no la de combinaciones.")}


def build(rows: Sequence[Mapping[str, Any]], hypotheses: Sequence[pt.Hypothesis], *, day: date, at: datetime) -> dict[str, Any]:
    eval_rows = [{**r, "p_joint": r.get("p_joint")} for r in rows]
    won = sum(1 for r in rows if r.get("result") in ("won", "partial_void") and float(r["profit_units"]) > 0)
    lost = sum(1 for r in rows if r.get("result") == "lost")
    settled = sum(1 for r in rows if r.get("result") is not None)
    in_day = [r for r in rows if r["known_at"].astimezone(DAY_TZ).date() == day]
    settled_in_day = [r for r in rows if r.get("settled_at") is not None and r["settled_at"].astimezone(DAY_TZ).date() == day]
    return {"version": VERSION, "day": day.isoformat(), "as_of": at.isoformat(),
            "totals": {"combinations": len(rows), "eligible": sum(1 for r in rows if r["eligible"]), "settled": settled, "won": won, "lost": lost,
                       "void": settled - won - lost, "pending": len(rows) - settled},
            "that_day": {"generated": len(in_day), "eligible": sum(1 for r in in_day if r["eligible"]), "settled": len(settled_in_day)},
            "sample": sample_facts(rows), "evaluation": ev.summarize(eval_rows), "patterns": pt.evaluate_all(hypotheses, rows)}


def run(conn: psycopg.Connection[Any], *, at: datetime, code_version: str | None = None) -> dict[str, Any]:
    """Register the pre-registered hypotheses not yet registered, and build the report of the previous product day if it is missing and the
    laboratory has combinations. Idempotent; writes only ``ai.parlay_lab_hypotheses`` and ``ai.parlay_lab_reports``."""
    registered = store.register_hypotheses(conn, at=at, code_version=code_version, items=PREREGISTERED, version=pt.VERSION)
    day = product_day(at) - timedelta(days=1)
    built = False
    if not store.report_exists(conn, version=VERSION, day=day):
        rows = store.load_rows(conn)
        if rows and min(r["known_at"] for r in rows).astimezone(DAY_TZ).date() <= day:
            payload = build(rows, hypotheses_from(store.load_hypotheses(conn)), day=day, at=at)
            built = store.write_report(conn, version=VERSION, day=day, at=at, payload=payload, code_version=code_version)
    return {"hypotheses_registered": registered, "report_day": day.isoformat(), "report_built": built}


__all__ = ["VERSION", "build", "hypotheses_from", "run", "sample_facts"]
