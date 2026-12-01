"""The player markets in private evaluation (IA-130, AD-E04), measured from the command line. Read-only.

    python -m scripts.ia_player_markets measure --from 2026-11-01 --to 2026-11-17 [--competition 39] [--limit 400]
    python -m scripts.ia_player_markets calibration --from 2026-11-01 --to 2026-12-01 [--engine player-engine-v2] [--json]

Over the finished matches that kicked off in ``[--from, --to)``: the player-shot prices of the answer in force 10 minutes before
kick-off (read back from RAW), the houses behind each selection and the share of «una sola casa», the names matched to the sheet, the
settlement of each price on the statistics (``player_count_ft@v1``) and the state each would have in the private evaluation with the
families on (``fbi.playermarkets.admission``) - the sample registered for AD-K02. JSON on stdout.

``calibration`` (RP-3.6, ``player-forecast-check-v1``): the STORED forecasts of the confirmed starters of those matches, set against
what each player then did - by statistic and line and by bands of the probability said, with the sample of every cell and the ones under
200 cases marked (``fbi.playermarkets.forecast_check``). A table for a person: no verdict, no decision. Text on stdout, or JSON.

The connection refuses writes; nothing is asked of a provider or a model; nothing here is read by a decision, a pick or a page.
Exit 0 with a report, 2 when it cannot run.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from datetime import UTC, date, datetime, time
from typing import Any

import psycopg

from fbi.playermarkets import forecast_check as fc

COMMANDS = ("measure", "calibration")
OK, CANNOT = 0, 2
STAT_ES = {"goals": "goles", "assists": "asistencias", "shots": "tiros", "shots_on": "tiros a puerta", "fouls": "faltas", "cards": "tarjetas",
           "saves": "paradas"}


def _cell(c: fc.Cell) -> dict[str, Any]:
    interval = c.interval
    return {"n": c.n, "said": c.said, "happened": c.happened, "gap_points": c.gap_points, "brier": c.brier,
            "happened_interval": None if interval is None else list(interval), "enough": c.enough}


def calibration_report(check: fc.Check, *, start: datetime, end: datetime) -> dict[str, Any]:
    """The check as plain data: the plan's indicator first."""
    return {
        "version": fc.VERSION, "from": start.isoformat(), "to": end.isoformat(), "min_cell": fc.MIN_CELL,
        "stats_measured": list(check.measured), "stats_measured_count": len(check.measured), "stats_total": len(fc.STATS),
        "engine_version": check.version, "engine_versions": dict(check.versions), "judged": check.judged,
        "by_stat": {s: _cell(c) for s, c in check.by_stat.items()},
        "by_line": [{"stat": s, "line": str(line)} | _cell(c) for (s, line), c in check.by_line.items()],
        "by_band": [{"stat": s, "band": f"{b / fc.BANDS:.1f}-{(b + 1) / fc.BANDS:.1f}"} | _cell(c) for (s, b), c in check.by_band.items()],
        "unjudged": {s: {"no_stats_row": u.no_row, "count_not_reported": u.no_count} for s, u in check.unjudged.items()},
    }


def _pct(x: float | None) -> str:
    return "sin dato" if x is None else f"{100 * x:.1f} %"


def _row(label: str, c: dict[str, Any]) -> str:
    low, high = c["happened_interval"] or (None, None)
    mark = "" if c["enough"] else f"  [menos de {fc.MIN_CELL} casos: no leer]"
    return (f"    {label}: {c['n']} casos · dicho {_pct(c['said'])} · ocurrió {_pct(c['happened'])} (IC 95 %: {_pct(low)} a {_pct(high)}) · "
            f"diferencia {c['gap_points']:+.1f} puntos{mark}")


def calibration_text(r: dict[str, Any]) -> str:
    lines = [f"Pronósticos guardados de jugadores frente a lo ocurrido · {r['version']} · partidos de {r['from']} a {r['to']}",
             f"  Estadísticas con calibración medida (alguna línea con {r['min_cell']} casos o más): {r['stats_measured_count']} de {r['stats_total']}"
             + (f" ({', '.join(STAT_ES[s] for s in r['stats_measured'])})" if r["stats_measured"] else "")]
    if r["engine_version"] is None:
        lines.append("  No hay pronósticos guardados de titulares confirmados en la ventana: nada que medir.")
        return "\n".join(lines) + "\n"
    others = {v: n for v, n in r["engine_versions"].items() if v != r["engine_version"]}
    lines.append(f"  Versión juzgada: {r['engine_version']} · pronósticos contrastados: {r['judged']}"
                 + (f" · otras versiones en la ventana, sin juzgar: {', '.join(f'{v} ({n})' for v, n in others.items())}" if others else ""))
    lines.append("  Solo titulares confirmados por la planilla oficial, última evaluación antes del partido. «Dicho» es la probabilidad media que dio "
                 "el motor; «ocurrió», la parte de casos en que el jugador superó la línea.")
    lines.append("  Los casos de un mismo partido no son independientes: los intervalos salen más estrechos de lo que deberían.")
    for stat, total in r["by_stat"].items():
        lines.append(f"  {STAT_ES.get(stat, stat)}:")
        lines.append(_row("todas las líneas", total))
        lines += [_row(f"línea {c['line']}", c) for c in r["by_line"] if c["stat"] == stat]
        lines += [_row(f"dicho entre {c['band']}", c) for c in r["by_band"] if c["stat"] == stat]
    for stat, u in r["unjudged"].items():
        lines.append(f"  Sin contrastar en {STAT_ES.get(stat, stat)}: {u['no_stats_row']} sin fila de estadísticas del jugador · "
                     f"{u['count_not_reported']} con el dato sin informar por el proveedor")
    return "\n".join(lines) + "\n"


def parse_day(text: str) -> datetime:
    return datetime.combine(date.fromisoformat(text), time(0), tzinfo=UTC)


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="ia_player_markets", description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("command", choices=COMMANDS)
    ap.add_argument("--from", dest="start", required=True, help="first kick-off day, YYYY-MM-DD (UTC)")
    ap.add_argument("--to", dest="end", required=True, help="the day after the last, YYYY-MM-DD (UTC)")
    ap.add_argument("--competition", type=int, action="append", default=[], help="only these competitions (repeatable)")
    ap.add_argument("--limit", type=int, default=400, help="at most this many matches (default 400)")
    ap.add_argument("--engine", default=None, help="calibration: the engine's version to judge (default: the newest in the window)")
    ap.add_argument("--json", action="store_true", dest="as_json", help="calibration: JSON instead of text")
    ap.add_argument("--dsn", help="the database (default: the worker's own)")
    args = ap.parse_args(argv)
    try:
        start, end = parse_day(args.start), parse_day(args.end)
    except ValueError as exc:
        ap.error(str(exc))
    if end <= start:
        sys.stderr.write("--to must be after --from\n")
        return CANNOT
    from fbi.core.config import settings as platform

    if args.command == "calibration":
        try:
            with psycopg.connect(args.dsn or platform.database.psycopg_url,
                                 options="-c TimeZone=UTC -c default_transaction_read_only=on -c statement_timeout=95000") as conn:
                out = calibration_report(fc.check(conn, start=start, end=end, version=args.engine), start=start, end=end)
        except psycopg.Error as exc:
            sys.stderr.write(f"cannot run: {type(exc).__name__}: {exc}\n")
            return CANNOT
        sys.stdout.write(json.dumps(out, indent=1, ensure_ascii=False) + "\n" if args.as_json else calibration_text(out))
        return OK
    from fbi.playermarkets import lab
    from fbi.storage.payload_store import PayloadStore

    store = PayloadStore(platform.runtime.raw_store_dir)
    with psycopg.connect(args.dsn or platform.database.psycopg_url,
                         options="-c TimeZone=UTC -c default_transaction_read_only=on -c statement_timeout=95000") as conn:
        doc = lab.measure(conn, store, start=start, end=end, at=datetime.now(UTC), competitions=args.competition,
                          limit=max(1, min(args.limit, 2000)))
    sys.stdout.write(json.dumps(doc, indent=1, default=str, ensure_ascii=False) + "\n")
    return OK


if __name__ == "__main__":
    raise SystemExit(main())
