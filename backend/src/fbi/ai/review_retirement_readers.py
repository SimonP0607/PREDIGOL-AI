"""The window of AD-D11 and its pairs, read from the database: what ``fbi.ai.review_retirement.compare`` judges (IA-398). READ ONLY.

The protocol (``review_retirement.PROTOCOL``, ``review-retire-v1``), signed by the owner (decision DM-10 of 19-nov-2026; the row of
``ai.protocol_signatures`` of 20-nov-2026, 08:53 UTC), word by word:

* population: the selections review-v2 reviewed with the model (``ai.pick_reviews``, engine ``llm``, status ``ok``) that decision-v2
  decided in shadow before the kick-off, with their evaluation ``eval-sel-v1`` and a closing price (``clv-v1``);
* reference: review-v2 keeps a selection when the most recent combined review before the kick-off is APPROVE;
* new path: decision-v2 keeps it when it took it (``taken`` of ``eval-sel-v1``);
* window: the four weeks after the signature; nothing before the signature counts - neither a match nor a review.

The day of a pair is the Bogotá day of its kick-off: the interval resamples whole days.

``report`` is what the command prints. While the window is open it says only how many pairs and days there are - the verdict is read
ONCE, after the window closes: a criterion read while its sample grows, and acted on at the first favourable reading, is not the
criterion that was signed. The window comes from the signature IN FORCE (the fingerprint the code has); without one there is no window.
A verdict switches nothing: the step of ``FBI_REVIEW_V2`` is the owner's.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row

from fbi.ai import review_retirement as rr
from fbi.protosign import store

READER_VERSION: Final = "review-retire-pairs-v1"
WINDOW: Final = timedelta(weeks=4)
"""«las 4 semanas siguientes a la firma»."""
EVALUATION: Final = "eval-sel-v1"
LAYER: Final = "decision-v2"
TZ: Final = "America/Bogota"

PAIRS_SQL: Final = """
SELECT ev.fixture_id, ev.market_key, ev.selection, ev.line, ev.kickoff_at, (ev.kickoff_at AT TIME ZONE %(tz)s)::date AS day,
       ev.taken, ev.clv, c.decision AS combined
  FROM intel.selection_evaluations ev
  JOIN LATERAL (SELECT r.decision FROM ai.pick_reviews r
                 WHERE r.fixture_id = ev.fixture_id AND r.market_key = ev.market_key AND r.selection = ev.selection AND r.line = ev.line
                   AND r.engine = 'combined' AND r.reviewed_at >= %(start)s AND r.reviewed_at < ev.kickoff_at
                 ORDER BY r.reviewed_at DESC, r.id DESC LIMIT 1) c ON true
 WHERE ev.version = %(evaluation)s AND ev.layer = %(layer)s AND ev.clv IS NOT NULL
   AND ev.kickoff_at >= %(start)s AND ev.kickoff_at < %(end)s
   AND EXISTS (SELECT 1 FROM ai.pick_reviews r
                WHERE r.fixture_id = ev.fixture_id AND r.market_key = ev.market_key AND r.selection = ev.selection AND r.line = ev.line
                  AND r.engine = 'llm' AND r.status = 'ok' AND r.reviewed_at >= %(start)s AND r.reviewed_at < ev.kickoff_at)
 ORDER BY ev.kickoff_at, ev.fixture_id, ev.market_key, ev.selection, ev.line
"""
"""One row per selection of the population: its Bogotá day, the value against the close, the latest combined review after the signature
and before the kick-off, and whether decision-v2 took it."""


@dataclass(frozen=True, slots=True)
class Window:
    start: datetime
    end: datetime
    signature_id: int


def window(conn: psycopg.Connection[Any]) -> Window | None:
    """The window of the signature in force of AD-D11, or None (not signed, or signed in a fingerprint the code no longer has)."""
    row = store.in_force(conn, rr.KEY)
    if row is None:
        return None
    start: datetime = row["signed_at"]
    return Window(start, start + WINDOW, int(row["id"]))


def pairs(conn: psycopg.Connection[Any], w: Window) -> list[rr.Pair]:
    """The pairs of the window, as ``compare`` reads them."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(PAIRS_SQL, {"tz": TZ, "start": w.start, "end": w.end, "evaluation": EVALUATION, "layer": LAYER})
        rows = cur.fetchall()
    out: list[rr.Pair] = []
    for r in rows:
        day: date = r["day"]
        out.append(rr.Pair(day, float(r["clv"]), str(r["combined"]) == "APPROVE", bool(r["taken"])))
    return out


def report(conn: psycopg.Connection[Any], *, at: datetime) -> dict[str, Any]:
    """The protocol's reading at ``at``: the size of the sample while the window is open; the comparison once it has closed."""
    w = window(conn)
    head: dict[str, Any] = {"key": rr.KEY, "version": rr.VERSION, "reader": READER_VERSION, "decides": False}
    if w is None:
        return {**head, "status": "sin_firma", "verdict": None,
                "note": "no signature of AD-D11 in force: the protocol has no window (python -m scripts.ia_protocols show --key AD-D11)"}
    head |= {"signature_id": w.signature_id, "window": {"start": w.start.isoformat(), "end": w.end.isoformat()}}
    items = pairs(conn, w)
    if at < w.end:
        return {**head, "status": "ventana_abierta", "verdict": None, "pairs_so_far": len(items), "days_so_far": len({p.day for p in items}),
                "note": "the verdict is read once, after the window closes"}
    return {**head, "status": "ventana_cerrada", **rr.compare(items)}


__all__ = ["EVALUATION", "LAYER", "PAIRS_SQL", "READER_VERSION", "TZ", "WINDOW", "Window", "pairs", "report", "window"]
