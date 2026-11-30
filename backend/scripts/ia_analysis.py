"""What the full analysis in shadow (``analysis-v1``, IA-249, plan RP-7.3) has done, from the command line. Read-only.

    python -m scripts.ia_analysis report                 # the last 7 days: attempts, complete share, dropped sentences and why, parity, cost
    python -m scripts.ia_analysis report --days 14 --json
    python -m scripts.ia_analysis sheet --n 50           # a sheet of analyses (Spanish text) for the owner's reading, the same ones every time

``report`` counts what ``ai.analyses`` holds: the attempts by outcome, the share that came out complete (the plan asks for 98 % or more of the
analyses that were attempted; below ``SMALL`` attempts the share is printed with a note that the sample is small, never as a verdict), the sentences
dropped and the reasons, the sections that were not whole and why, whether the two languages carry the same sentences section by section (parity),
what ``analysis.check`` found, and the cost, from the ledger's own rows. It measures; it writes nothing and turns nothing on. Exit 0 when it ran.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from datetime import timedelta
from decimal import Decimal
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row

from fbi.chronicle import analysis
from fbi.core.clock import now

SMALL: Final = 30
"""Fewer attempts than this and a share is a description of those attempts, not an estimate of anything."""
TARGET: Final = Decimal("0.98")
"""The plan's own line for the share of complete analyses; the script prints it beside the figure and decides nothing with it."""

ROWS_SQL: Final = """
SELECT id, fixture_id, created_at, research_level, status, content, incomplete, dropped, metrics, calls, cost_usd, error
  FROM ai.analyses WHERE created_at >= %(since)s AND version = %(version)s ORDER BY id
"""


def parity(content: Mapping[str, Any] | None) -> bool | None:
    """Whether the Spanish and the English carry the same facts, section by section and in the same order (None: no analysis to look at)."""
    if not content or "content" not in content:
        return None
    es, en = content["content"].get("es", {}), content["content"].get("en", {})
    return set(es) == set(en) and all([s["facts"] for s in es[c]] == [s["facts"] for s in en[c]] for c in es)


def reasons_of(rows: Sequence[Mapping[str, Any]]) -> Counter[str]:
    out: Counter[str] = Counter()
    for r in rows:
        for why, n in ((r.get("metrics") or {}).get("reasons") or {}).items():
            out[str(why)] += int(n)
    return out


def summarize(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The report of a window's rows (pure)."""
    by_status = Counter(str(r["status"]) for r in rows)
    attempts = len(rows)
    complete = by_status["complete"]
    pars = [p for p in (parity(r["content"]) for r in rows) if p is not None]
    sections: Counter[str] = Counter()
    for r in rows:
        for line in r["incomplete"] or []:
            sections[str(line).split(":")[0]] += 1
    cost = sum((Decimal(str(r["cost_usd"])) for r in rows), Decimal(0))
    made = [r for r in rows if r["status"] != "failed"]
    return {
        "version": analysis.VERSION, "attempts": attempts, "matches": len({r["fixture_id"] for r in rows}),
        "by_status": dict(sorted(by_status.items())), "by_level": dict(sorted(Counter(str(r["research_level"]) for r in rows).items())),
        "complete_share": None if not attempts else round(complete / attempts, 4), "target": str(TARGET),
        "small_sample": attempts < SMALL,
        "sentences_dropped": sum(len(r["dropped"] or []) for r in rows), "dropped_reasons": dict(reasons_of(rows).most_common(12)),
        "incomplete_sections": dict(sections.most_common()),
        "parity": {"checked": len(pars), "equal": sum(pars)},
        "check_problems": sum(len((r.get("metrics") or {}).get("check") or []) for r in rows),
        "calls": sum(int(r["calls"]) for r in rows), "cost_usd": str(cost),
        "cost_per_analysis_usd": None if not made else str((cost / len(made)).quantize(Decimal("0.0001"))),
    }


def render(summary: Mapping[str, Any]) -> str:
    s = summary
    share = "-" if s["complete_share"] is None else f"{s['complete_share'] * 100:.1f} %"
    lines = [f"{s['version']}  {s['attempts']} attempts over {s['matches']} matches  {s['by_status']}  levels {s['by_level']}",
             f"  complete {share} (the plan asks {Decimal(s['target']) * 100:.0f} %)" + ("  - few attempts: a description, not an estimate"
                                                                                       if s["small_sample"] else ""),
             f"  sentences dropped {s['sentences_dropped']}  {s['dropped_reasons']}",
             f"  sections not whole {s['incomplete_sections']}",
             f"  parity of the two languages {s['parity']['equal']}/{s['parity']['checked']}  check problems {s['check_problems']}",
             f"  calls {s['calls']}  cost US$ {s['cost_usd']}  per analysis US$ {s['cost_per_analysis_usd']}"]
    return "\n".join(lines)


def pick(rows: Sequence[Mapping[str, Any]], n: int) -> list[Mapping[str, Any]]:
    """n analyses chosen by a fixed hash of their id: the same ones every time, none chosen by how they turned out."""
    made = [r for r in rows if r["content"]]
    return sorted(made, key=lambda r: hashlib.sha256(f"analysis-sheet:{r['id']}".encode()).hexdigest())[:n]


def sheet_text(r: Mapping[str, Any]) -> str:
    doc = r["content"]
    lines = [f"#{r['id']}  match {r['fixture_id']}  level {r['research_level']}  {r['status']}  {r['created_at']:%Y-%m-%d %H:%M} UTC"]
    for code in analysis.SECTIONS:
        lines.append(f"  [{code}]")
        lines += [f"    {s['text']}" for s in doc["content"]["es"].get(code, [])]
    lines += [f"  not whole: {x}" for x in r["incomplete"] or []]
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="ia_analysis", description=(__doc__ or "").split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("report", "sheet"))
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--n", type=int, default=50, help="sheet: how many analyses")
    ap.add_argument("--json", action="store_true", dest="as_json")
    ap.add_argument("--dsn", help="the database (default: the worker's own)")
    return ap


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    from fbi.core.config import settings as platform

    with psycopg.connect(args.dsn or platform.database.psycopg_url, options="-c TimeZone=UTC") as conn:
        conn.read_only = True
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(ROWS_SQL, {"since": now() - timedelta(days=args.days), "version": analysis.VERSION})
            rows = [dict(r) for r in cur.fetchall()]
        conn.rollback()
    if args.command == "report":
        summary = summarize(rows)
        sys.stdout.write((json.dumps(summary, indent=1, ensure_ascii=False) if args.as_json else render(summary)) + "\n")
    else:
        chosen = pick(rows, args.n)
        sys.stdout.write("\n\n".join(sheet_text(r) for r in chosen) + ("\n" if chosen else "no analysis in the window\n"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
