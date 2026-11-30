"""RP-5.6: the count of the reports of absence a confirmed line-up denied (``denied-reports-v1``). Read-only.

    python -m scripts.ia_denied_reports [--days 14] [--until 2026-12-14T00:00:00+00:00] [--json]

For the matches that kicked off in the days before ``--until`` (now by default): how many reports that said a player was out were denied by
the line-up and NOT replaced - the plan's indicator is NONE in fourteen days -, whether a pass ever saw the line-up of each match, and how many
reports name no player id and so cannot be set against a line-up by anybody. It reads what the match review, the passes and the evidence
already stored; it writes nothing, re-decides nothing and matches no name. Exit 0 when it ran, 2 when it cannot.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from typing import Any, Final

import psycopg

from fbi.ai import denied_reports as denied

OK, CANNOT = 0, 2
READ_ONLY: Final = "-c default_transaction_read_only=on -c statement_timeout=95000 -c TimeZone=UTC"
LISTED: Final = 40
"""Matches written out by id; the count is always the whole."""


def _tally(t: denied.Tally) -> dict[str, int]:
    return {"reports": t.reports, "replaced": t.replaced, "not_replaced": t.not_replaced}


def report(w: denied.Window) -> dict[str, Any]:
    """The window as plain data: the indicator first."""
    r, s, u = w.reviewed, w.seen, w.unjudged
    return {
        "version": denied.VERSION, "since": w.since.isoformat(), "until": w.until.isoformat(),
        "criterion_met": w.criterion_met, "denied_not_replaced": r.denied.not_replaced, "denied": _tally(r.denied),
        "denied_by_origin": {k: _tally(v) for k, v in r.denied_by_origin.items()}, "doubts_resolved": _tally(r.doubts),
        "matches_reviewed": r.matches, "reports_judged": r.judged, "entries_unreadable": r.unreadable,
        "matches_with_denied": r.matches_with_denied, "matches_with_not_replaced": list(r.matches_with_not_replaced),
        "lineup": {"matches_with_pass": s.with_pass, "seen_by_a_pass": s.seen, "not_seen": s.not_seen, "share_seen": s.share,
                   "matches_without_pass": s.without_pass},
        "without_player_id": {"reports": u.reports, "negative": u.negative, "negative_standing": u.standing, "by_origin": dict(u.by_origin)},
    }


def _pct(share: float | None) -> str:
    return "sin dato" if share is None else f"{100 * share:.1f} %"


def render(r: dict[str, Any]) -> str:
    verdict = {True: "SE CUMPLE", False: "NO SE CUMPLE", None: "SIN DATO: ningún partido de la ventana tiene revisión"}[r["criterion_met"]]
    d, lu, nid = r["denied"], r["lineup"], r["without_player_id"]
    lines = [f"Reportes desmentidos por la alineación · {r['version']} · partidos de {r['since']} a {r['until']}",
             f"  Indicador (reportes desmentidos sin sustituir: 0): {verdict}",
             f"  Desmentidos (decían «fuera» y fue titular): {d['reports']} · sustituidos: {d['replaced']} · SIN SUSTITUIR: {d['not_replaced']}",
             f"  Partidos revisados: {r['matches_reviewed']} · reportes contrastados con la alineación: {r['reports_judged']} · "
             f"partidos con algún desmentido: {r['matches_with_denied']}"]
    if r["entries_unreadable"]:
        lines.append(f"  Entradas de la revisión que no se pudieron leer (no cuentan como veredicto): {r['entries_unreadable']}")
    for origin, t in r["denied_by_origin"].items():
        lines.append(f"    origen {origin}: {t['reports']} desmentidos · sin sustituir {t['not_replaced']}")
    ids = r["matches_with_not_replaced"]
    if ids:
        lines.append(f"  Partidos con un desmentido sin sustituir ({len(ids)}): {', '.join(str(i) for i in ids[:LISTED])}{' …' if len(ids) > LISTED else ''}")
    q = r["doubts_resolved"]
    lines.append(f"  Dudas sobre un jugador que fue titular (no son reportes falsos): {q['reports']} · sin actualizar: {q['not_replaced']}")
    lines.append(f"  Partidos con alineación confirmada y alguna pasada: {lu['matches_with_pass']} · una pasada vio la alineación antes del saque: "
                 f"{lu['seen_by_a_pass']} ({_pct(lu['share_seen'])}) · ninguna la vio: {lu['not_seen']}")
    if lu["matches_without_pass"]:
        lines.append(f"    (aparte: {lu['matches_without_pass']} partidos con alineación por los que la IA no pasó)")
    lines.append(f"  Reportes de ausencia sin identificador de jugador (nadie puede contrastarlos con la alineación): {nid['reports']} · "
                 f"dicen «fuera» o «duda»: {nid['negative']} · de ellos siguen en pie: {nid['negative_standing']}")
    lines += [f"    origen {origin}: {n}" for origin, n in nid["by_origin"].items()]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--days", type=int, default=denied.WINDOW_DAYS, help="days of the window (the plan's indicator is on 14)")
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
            out = report(denied.window(conn, until=until, days=args.days))
    except (psycopg.Error, ValueError) as exc:
        sys.stderr.write(f"cannot run: {type(exc).__name__}: {exc}\n")
        return CANNOT
    sys.stdout.write(json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True) + "\n" if args.as_json else render(out))
    return OK


if __name__ == "__main__":
    sys.exit(main())
