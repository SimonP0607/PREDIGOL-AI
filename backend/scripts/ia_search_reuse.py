"""RP-5.5: the weekly report of the reuse of searches (``search-reuse-v1``). Read-only.

    python -m scripts.ia_search_reuse [--days 7] [--until 2026-12-07T00:00:00+00:00] [--json]

For the days that end at ``--until`` (now by default): how many searches were paid twice inside the validity of their own answer - the plan's
criterion is NONE in seven days -, what they cost, and the reuse rate of the passes (of what they asked of the web, how much the cache answered).
The pairs the ledger cannot settle are listed apart for a person to check: they are neither repeats nor clean. It reads the ledger, the passes
and the counts of the cache; it writes nothing and searches nothing. Exit 0 when it ran, 2 when it cannot.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, Final

import psycopg

from fbi.ai import search_reuse as reuse

OK, CANNOT = 0, 2
READ_ONLY: Final = "-c default_transaction_read_only=on -c statement_timeout=95000 -c TimeZone=UTC"
LISTED: Final = 20
"""Pairs written out, the newest first; the count is always the whole."""
WORDS: Final = {
    "repetida": "repetida dentro de la vigencia",
    "por_comprobar_v2": "por comprobar: v2 volvió a pagar a las cuatro horas o más (permitido solo si un equipo tenía un partido más cercano)",
    "saque_cambiado": "por comprobar: el partido cambió de hora",
    "sin_partido": "por comprobar: el libro ya no conoce el partido",
}


def _usd(value: Decimal | int) -> str:
    """Dollars as the ledger holds them, without the zeros it pads with: never rounded."""
    return format(Decimal(value).normalize(), "f")


def _asked(a: reuse.Asked) -> dict[str, Any]:
    return {"passes": a.passes, "asked": a.asked, "paid": a.paid, "reused": a.reused, "rate": a.rate, "uncounted_passes": a.uncounted,
            "v2_demand": a.v2_demand, "v2_paid": a.v2_paid, "v2_reused": a.v2_reused, "v2_rate": a.v2_rate, "v2_not_asked": a.v2_not_asked}


def _pair(x: reuse.Pair) -> dict[str, Any]:
    return {"kind": x.kind, "key": x.first.key, "first_at": x.first.at.isoformat(), "again_at": x.again.at.isoformat(),
            "gap_minutes": int(x.gap.total_seconds() // 60), "first_path": x.first.path, "again_path": x.again.path,
            "fixture_id": x.again.fixture_id, "cost_usd": _usd(x.again.cost_usd)}


def report(w: reuse.Window) -> dict[str, Any]:
    """The window as plain data: the criterion first."""
    by_kind = {kind: len(w.of(kind)) for kind in reuse.KINDS}
    return {
        "version": reuse.VERSION, "since": w.since.isoformat(), "until": w.until.isoformat(),
        "criterion_met": w.criterion_met, "repeats": len(w.repeats), "repeats_cost_usd": _usd(sum((x.again.cost_usd for x in w.repeats), start=Decimal(0))),
        "unresolved": len(w.unresolved), "pairs_by_kind": by_kind, "paid_searches": len(w.paid),
        "paid_cost_usd": _usd(sum((p.cost_usd for p in w.paid), start=Decimal(0))),
        "paid_by_path": {path: sum(1 for p in w.paid if p.path == path) for path in ("v1", "v2")},
        "passes": _asked(w.total), "by_pass": {k: _asked(v) for k, v in w.by_pass.items()}, "by_day": {k: _asked(v) for k, v in w.by_day.items()},
        "pairs": [_pair(x) for x in sorted(w.pairs, key=lambda x: (x.again.at, x.again.id), reverse=True)][:LISTED],
        "cache_now": [{"scope": c["scope"], "rows": int(c["rows"]), "alive": int(c["alive"]), "hits": int(c["hits"]), "rows_hit": int(c["rows_hit"])}
                      for c in w.cache],
    }


def _pct(rate: float | None) -> str:
    return "sin dato" if rate is None else f"{100 * rate:.1f} %"


def _line(name: str, a: dict[str, Any]) -> str:
    text = f"    {name}: {a['passes']} pasadas · preguntadas {a['asked']} · pagadas {a['paid']} · respondidas por la caché {a['reused']} ({_pct(a['rate'])})"
    if a["uncounted_passes"]:
        text += f" · {a['uncounted_passes']} pasadas pagaron sin contar lo que preguntaron (fuera de la tasa)"
    if a["v2_demand"] or a["v2_not_asked"]:
        text += (f" · v2: pedidas {a['v2_demand']}, pagadas {a['v2_paid']}, de la caché {a['v2_reused']} ({_pct(a['v2_rate'])}), "
                 f"ni preguntadas por respuesta vigente {a['v2_not_asked']}")
    return text


def render(r: dict[str, Any]) -> str:
    verdict = {True: "SE CUMPLE", False: "NO SE CUMPLE", None: "SIN VEREDICTO: hay pares por comprobar"}[r["criterion_met"]]
    lines = [f"Reutilización de búsquedas · {r['version']} · de {r['since']} a {r['until']}",
             f"  Criterio (cero búsquedas idénticas pagadas dentro de la vigencia): {verdict}",
             f"  Repetidas dentro de la vigencia: {r['repeats']} · coste {r['repeats_cost_usd']} USD · por comprobar: {r['unresolved']}",
             f"  Búsquedas pagadas en la ventana: {r['paid_searches']} ({r['paid_cost_usd']} USD) · v1 {r['paid_by_path']['v1']} · v2 {r['paid_by_path']['v2']}"]
    if not r["paid_searches"] and not r["passes"]["passes"]:
        lines.append("  No hay búsquedas pagadas ni pasadas en la ventana: nada que medir.")
        return "\n".join(lines) + "\n"
    lines.append("  Tasa de reutilización de las pasadas (de lo que preguntaron a la web, cuánto respondió la caché):")
    lines.append(_line("total", r["passes"]))
    lines += [_line(f"pasada {name}", a) for name, a in r["by_pass"].items()]
    lines += [_line(f"día {day}", a) for day, a in r["by_day"].items()]
    if r["pairs"]:
        lines.append(f"  Pares, del más reciente al más antiguo ({len(r['pairs'])} de {sum(r['pairs_by_kind'].values())}):")
        lines += [f"    [{WORDS[x['kind']]}] partido {x['fixture_id']} · {x['first_at']} ({x['first_path']}) → {x['again_at']} ({x['again_path']}) · "
                  f"{x['gap_minutes']} min · {x['cost_usd']} USD · clave {x['key'][:12]}…" for x in r["pairs"]]
    if r["cache_now"]:
        lines.append("  Caché de investigación AHORA (no es de la ventana: una fila se sobrescribe al refrescarse):")
        lines += [f"    {c['scope']}: {c['rows']} filas ({c['alive']} vigentes) · {c['hits']} lecturas reutilizadas en {c['rows_hit']} filas" for c in r["cache_now"]]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--days", type=int, default=reuse.WINDOW_DAYS, help="days of the window (the plan's criterion is on 7)")
    ap.add_argument("--until", default=None, help="end of the window, ISO 8601 with its offset; now by default")
    ap.add_argument("--json", action="store_true", dest="as_json")
    ap.add_argument("--dsn", default=None)
    args = ap.parse_args(argv)
    try:
        until = datetime.fromisoformat(args.until) if args.until else datetime.now(UTC)
        if until.tzinfo is None:
            raise ValueError("--until needs its offset (…+00:00)")
        if args.days < 1:
            raise ValueError("a window has at least one day")
        if args.dsn:
            dsn = args.dsn
        else:
            from fbi.core.config import settings

            dsn = settings.database.psycopg_url
        with psycopg.connect(dsn, options=READ_ONLY) as conn:
            out = report(reuse.window(conn, until=until, days=args.days))
    except (psycopg.Error, ValueError) as exc:
        sys.stderr.write(f"cannot run: {type(exc).__name__}: {exc}\n")
        return CANNOT
    sys.stdout.write(json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True) + "\n" if args.as_json else render(out))
    return OK


if __name__ == "__main__":
    sys.exit(main())
