"""RP-5.3: the daily report of the register of research (``ai.research_coverage``, ``research-coverage-v1``). Read-only.

    python -m scripts.ia_research_coverage [--day 2026-11-30] [--json]

For one day of the product (America/Bogota; yesterday by default): of the matches with a market that have kicked off, how many have a row in the
register - the plan's criterion is ALL of them -, how many were searched on the web, by level of the order of research, and why the others were not.
It says which matches lack a row, by id. It reads the register and the day's matches; it writes nothing and searches nothing. With the register off
(``FBI_RESEARCH_COVERAGE``, the default) the table is empty and the report says so. Exit 0 when it ran, 2 when it cannot.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, date, datetime, timedelta
from typing import Any, Final

import psycopg

from fbi.ai import coverage_registry as registry
from fbi.ai.calendar import local_day

OK, CANNOT = 0, 2
READ_ONLY: Final = "-c default_transaction_read_only=on -c statement_timeout=95000 -c TimeZone=UTC"


def report(d: registry.Day) -> dict[str, Any]:
    """The day as plain data: the indicator first."""
    return {
        "version": registry.VERSION, "day": d.day.isoformat(), "with_market": d.with_market, "with_row": d.with_row,
        "complete": d.complete, "missing": list(d.missing), "matches_in_register": len(d.matches), "searched": d.searched,
        "by_level": {level: {"matches": n, "searched": s} for level, (n, s) in d.by_level().items()},
        "not_searched_by_reason": d.by_reason(),
        "sources_read": sum(m.sources_read or 0 for m in d.matches),
        "sources_unknown": sum(1 for m in d.matches if m.searched and m.sources_read is None),
        "facts": _facts(d),
    }


def _facts(d: registry.Day) -> dict[str, int]:
    out: dict[str, int] = {}
    for m in d.matches:
        for kind, n in m.facts.items():
            out[kind] = out.get(kind, 0) + n
    return dict(sorted(out.items()))


def render(r: dict[str, Any]) -> str:
    share = "—" if not r["with_market"] else f"{100 * r['with_row'] / r['with_market']:.1f} %"
    lines = [f"Registro de cobertura de la investigación · {r['version']} · día {r['day']}",
             f"  Partidos con mercado ya empezados: {r['with_market']} · con fila en el registro: {r['with_row']} ({share}; el criterio es todos)"]
    if r["missing"]:
        lines.append(f"  SIN FILA ({len(r['missing'])}): {', '.join(str(i) for i in r['missing'][:40])}{' …' if len(r['missing']) > 40 else ''}")
    if not r["matches_in_register"]:
        lines.append("  El registro no tiene ninguna fila de este día (¿FBI_RESEARCH_COVERAGE apagado?).")
        return "\n".join(lines) + "\n"
    lines.append(f"  Partidos en el registro: {r['matches_in_register']} · con búsqueda en la web: {r['searched']} · páginas leídas: {r['sources_read']}"
                 + (f" (sin contar en {r['sources_unknown']} partidos)" if r["sources_unknown"] else ""))
    for level, v in r["by_level"].items():
        lines.append(f"    nivel {level}: {v['matches']} partidos, {v['searched']} con búsqueda")
    if r["not_searched_by_reason"]:
        lines.append("  Por qué no se buscó (un partido cuenta una vez, por su última fila):")
        lines += [f"    {reason}: {n}" for reason, n in r["not_searched_by_reason"].items()]
    if r["facts"]:
        lines.append("  Hechos nuevos de la web por categoría: " + ", ".join(f"{k} {n}" for k, n in r["facts"].items()))
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--day", default=None, help="the day of the product (America/Bogota), YYYY-MM-DD; yesterday by default")
    ap.add_argument("--json", action="store_true", dest="as_json")
    ap.add_argument("--dsn", default=None)
    args = ap.parse_args(argv)
    try:
        at = datetime.now(UTC)
        day = date.fromisoformat(args.day) if args.day else local_day(at) - timedelta(days=1)
        if args.dsn:
            dsn = args.dsn
        else:
            from fbi.core.config import settings

            dsn = settings.database.psycopg_url
        with psycopg.connect(dsn, options=READ_ONLY) as conn:
            out = report(registry.day_of(conn, day=day, at=at))
    except (psycopg.Error, ValueError) as exc:
        sys.stderr.write(f"cannot run: {type(exc).__name__}: {exc}\n")
        return CANNOT
    sys.stdout.write(json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True) + "\n" if args.as_json else render(out))
    return OK


if __name__ == "__main__":
    sys.exit(main())
