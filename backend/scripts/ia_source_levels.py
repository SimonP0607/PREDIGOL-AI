"""RP-5.7: the level of the sources of the web facts, and the queue for the owner's signature (``source-levels-v1``). Read-only.

    python -m scripts.ia_source_levels [--days 14] [--until 2026-12-14T00:00:00+00:00] [--top 30] [--json]

For the web facts retrieved in the days before ``--until`` (now by default): how many arrive with an unknown level - the plan's target is 30 %
or less -, where the registry of sources has the domains of the unknown ones (the directory, the exclusion list, nowhere), what the
indicator would be with the tier the directory implies, and the sources the strict policy would stop reading, by the confirmed facts they gave:
the ones to sign, or whose terms to read first. It assigns no level, changes no source and signs nothing. Exit 0 when it ran, 2 when it cannot.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from typing import Any, Final

import psycopg

from fbi.ai import source_levels as levels

OK, CANNOT = 0, 2
READ_ONLY: Final = "-c default_transaction_read_only=on -c statement_timeout=95000 -c TimeZone=UTC"
STEP_ES: Final = {"firmar": "la puedes firmar ya", "revisar_derechos": "antes hay que leer sus términos"}
PLACE_ES: Final = {"directorio": "en el directorio", "exclusion": "en la lista de exclusión", "ninguno": "en ningún registro"}


def report(w: levels.Window, *, top: int = levels.TOP) -> dict[str, Any]:
    """The window as plain data: the indicator first. ``top``: how many sources of the queue are written out; the count is always the whole."""
    v = w.levels
    return {
        "version": levels.VERSION, "since": w.since.isoformat(), "until": w.until.isoformat(), "registry": w.registry,
        "registry_origin": w.registry_origin, "target": levels.TARGET, "meets": v.meets, "facts": v.facts, "unknown": v.unknown,
        "unknown_share": v.unknown_share, "by_tier": dict(v.by_tier), "unknown_by_place": dict(v.by_place),
        "unknown_in_directory_by_state": dict(v.by_state), "unknown_in_directory_by_implied_tier": dict(v.by_implied_tier),
        "unknown_in_exclusion_by_class": dict(v.by_class),
        "if_directory_tier": {"all_sources": {"unknown": v.if_directory.unknown, "share": v.if_directory.share},
                              "verified_sources": {"unknown": v.if_verified.unknown, "share": v.if_verified.share}},
        "queue_total": len(v.queue),
        "queue_by_step": {step: sum(1 for q in v.queue if q.step == step) for step in STEP_ES},
        "queue": [{"source_id": q.source_id, "name": q.name, "domain": q.domain, "state": q.state, "step": q.step, "confirmed": q.confirmed,
                   "probable": q.probable, "facts": q.facts, "facts_unknown_level": q.unknown, "implied_tier": q.implied_tier}
                  for q in v.queue[:max(0, top)]],
        "facts_of_sources_no_model_may_read": v.reserved_facts, "facts_without_domain": v.no_domain,
        "unknown_domains_nowhere": [{"domain": d, "facts": n} for d, n in v.nowhere],
    }


def run(conn: psycopg.Connection[Any], *, until: datetime, days: int, top: int) -> dict[str, Any]:
    """What the command prints: the report of the ``days`` days that end at ``until``, with the window and the cut it was asked for."""
    return report(levels.window(conn, until=until, days=days, top=top), top=top) | {"days": days, "top": top}


def _pct(share: float | None) -> str:
    return "sin dato" if share is None else f"{100 * share:.1f} %"


def _counts(counts: dict[str, int]) -> str:
    return ", ".join(f"{k} {n}" for k, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))) or "ninguno"


def render(r: dict[str, Any]) -> str:
    verdict = {True: "SE CUMPLE", False: "NO SE CUMPLE", None: "SIN DATO: ningún hecho web en la ventana"}[r["meets"]]
    lines = [f"Niveles de fuente de los hechos web · {r['version']} · hechos recogidos de {r['since']} a {r['until']} · "
             f"registro {r['registry']} ({r['registry_origin']})",
             f"  Indicador (nivel desconocido en el {100 * r['target']:.0f} % o menos de los hechos web): {verdict}"]
    if r["meets"] is None:
        return "\n".join(lines) + "\n"
    place, both = r["unknown_by_place"], r["if_directory_tier"]
    lines += [
        f"  Hechos web: {r['facts']} · de nivel desconocido: {r['unknown']} ({_pct(r['unknown_share'])})",
        f"  Por nivel: {_counts(r['by_tier'])}",
        "  Los desconocidos, según dónde está su dominio: " + " · ".join(f"{PLACE_ES[p]} {place[p]}" for p in levels.PLACES),
    ]
    if place["directorio"]:
        lines += [f"    del directorio, por estado de la fuente: {_counts(r['unknown_in_directory_by_state'])}",
                  f"    del directorio, por el nivel que el directorio implica: {_counts(r['unknown_in_directory_by_implied_tier'])}"]
    if place["exclusion"]:
        lines.append(f"    de la lista de exclusión, por clase: {_counts(r['unknown_in_exclusion_by_class'])}")
    lines += [
        "  Si las fuentes del directorio tuvieran el nivel que el directorio implica (una cuenta sobre lo guardado, no una medición; "
        "las dos lecturas no se suman):",
        f"    todas las del directorio: desconocido {both['all_sources']['unknown']} de {r['facts']} ({_pct(both['all_sources']['share'])}) · "
        f"solo las verificadas: {both['verified_sources']['unknown']} de {r['facts']} ({_pct(both['verified_sources']['share'])})",
        f"  Cola para tu firma (D4): {r['queue_total']} fuentes que hoy se leen y que la política estricta dejaría de leer · "
        + " · ".join(f"{STEP_ES[s]}: {n}" for s, n in r["queue_by_step"].items()),
    ]
    if r["queue"]:
        lines.append(f"    Las {len(r['queue'])} primeras, por hechos confirmados:")
    for n, q in enumerate(r["queue"], start=1):
        lines.append(f"    {n}. {q['source_id']} · {q['name']} · {q['domain']} · {STEP_ES[q['step']]} · confirmados {q['confirmed']} · probables "
                     f"{q['probable']} · hechos {q['facts']} (con nivel desconocido: {q['facts_unknown_level']}) · nivel que implica el directorio: "
                     f"{q['implied_tier'] or 'sin ficha'}")
    lines.append(f"  Hechos de fuentes que ningún modelo puede leer (reservan su texto de la IA o son solo de referencia; esperado 0): "
                 f"{r['facts_of_sources_no_model_may_read']}")
    if r["facts_without_domain"]:
        lines.append(f"  Hechos web sin dominio (no esperado): {r['facts_without_domain']}")
    nowhere = r["unknown_domains_nowhere"]
    if nowhere:
        lines.append(f"  Dominios desconocidos que no están en ningún registro (los {len(nowhere)} con más hechos): "
                     + ", ".join(f"{d['domain']} {d['facts']}" for d in nowhere))
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--days", type=int, default=levels.WINDOW_DAYS, help="days of the window (the plan's closing count is on 14)")
    ap.add_argument("--until", default=None, help="end of the window, ISO 8601 with its offset; now by default")
    ap.add_argument("--top", type=int, default=levels.TOP, help="sources of the queue and unknown domains written out (default 30)")
    ap.add_argument("--json", action="store_true", dest="as_json")
    ap.add_argument("--dsn", default=None)
    args = ap.parse_args(argv)
    try:
        until = datetime.fromisoformat(args.until) if args.until else datetime.now(UTC)
        if until.tzinfo is None:
            raise ValueError("--until needs its offset (…+00:00)")
        if args.days < 1:
            raise ValueError("a window has at least one day")
        if args.top < 1:
            raise ValueError("--top is at least one")
        if args.dsn:
            dsn = args.dsn
        else:
            from fbi.core.config import settings

            dsn = settings.database.psycopg_url
        with psycopg.connect(dsn, options=READ_ONLY) as conn:
            out = run(conn, until=until, days=args.days, top=args.top)
    except (psycopg.Error, ValueError) as exc:
        sys.stderr.write(f"cannot run: {type(exc).__name__}: {exc}\n")
        return CANNOT
    sys.stdout.write(json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True) + "\n" if args.as_json else render(out))
    return OK


if __name__ == "__main__":
    sys.exit(main())
