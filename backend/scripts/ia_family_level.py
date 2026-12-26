"""The families with their level re-adjusted every week, read by the owner (sixth axis, IA-564, ``family-level-v1``). Read only.

    python -m scripts.ia_family_level levels                 # the level each week was stated with, as it was recorded
    python -m scripts.ia_family_level measure                # the level of this week measured now (nothing is recorded)
    python -m scripts.ia_family_level score --days 14        # the scoreboard: the family and the levelled version on the same matches
    python -m scripts.ia_family_level score --days 14 --json

``levels`` reads the record of each week (the versions of the levelled models). ``measure`` measures the level of the current week
again with what is stored now - the same measurement the worker's pass makes on the first pass of a week - and prints it beside the
recorded one: it records nothing. ``score`` grades the two versions on the rows both stored before each match that has finished
(``fbi.familylevel.board``), and says for each family whether the levelled version «gana», «no gana» or is still «sin muestra».

The connection is READ ONLY with a 95-second statement timeout; nothing is written. Exit 0 when it ran, 2 when it cannot.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime, timedelta
from typing import Any, Final

import psycopg

from fbi.core.config import settings
from fbi.families import forecast as family
from fbi.families import history
from fbi.familylevel import board, job, level

OK, CANNOT = 0, 2
READ_ONLY: Final = "-c default_transaction_read_only=on -c statement_timeout=95000 -c TimeZone=UTC"
FAMILIES: Final = {"goals_halves": "goles por mitad", "corners_ft": "córners", "cards_lines_ft": "tarjetas", "yellow_ft": "amarillas"}
MEASURES: Final = {"goals_1h": "goles de la 1.ª mitad", "goals_2h": "goles de la 2.ª mitad", "corners_ft": "córners",
                   "cards_lines_ft": "tarjetas", "yellow_ft": "amarillas"}
WHY: Final = {level.FEW.format(minimum=level.MIN_PAST): f"menos de {level.MIN_PAST} partidos en la ventana: se deja como la familia",
              level.OUT_OF_BOUNDS.format(low=level.BOUNDS[0], high=level.BOUNDS[1]): "cociente fuera de lo medido en un año: se deja como la familia",
              level.NOTHING_PREDICTED: "sin pronósticos con que comparar: se deja como la familia"}


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="ia_family_level", description=(__doc__ or "").split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("levels", "measure", "score"))
    ap.add_argument("--days", type=int, default=14, help="score: the kick-offs of the last DAYS days; levels: the weeks of the last DAYS "
                                                         "days (default 14)")
    ap.add_argument("--wait-hours", type=float, default=30.0, help="score: leave out the matches of the last hours (default 30: the "
                                                                   "statistics of the cards settle a day after a match)")
    ap.add_argument("--json", action="store_true", dest="as_json", help="print the reading as JSON")
    ap.add_argument("--dsn", help="the database (default: the worker's own)")
    return ap


def _num(x: float, places: int = 4) -> str:
    return f"{x:.{places}f}".replace(".", ",")


def _pts(x: float | None) -> str:
    return "sin dato" if x is None else f"{100 * x:.2f}".replace(".", ",")


def _day(iso: str) -> str:
    return f"{iso[8:10]}-{iso[5:7]}-{iso[:4]}"


def factor_line(measure: str, entry: Mapping[str, Any]) -> str:
    """One count of a week, in the owner's words."""
    name = MEASURES.get(measure, measure)
    if entry.get("why"):
        return f"   {name}: sin reajuste ({WHY.get(str(entry['why']), str(entry['why']))}; {entry['matches']} partidos)"
    return (f"   {name}: local por {_num(float(entry['home']))} · visitante por {_num(float(entry['away']))} "
            f"(medido en {entry['matches']} partidos de los {level.LEVEL_DAYS} días anteriores)")


def render_levels(rows: Sequence[Mapping[str, Any]]) -> str:
    lines = [f"Nivel de cada familia, semana a semana ({level.VERSION})"]
    if not rows:
        return "\n".join([*lines, "Todavía no hay ninguna semana registrada: la primera pasada con el interruptor en sombra la mide y la guarda."])
    for r in rows:
        lines.append(f"Semana del {_day(str(r['block']))} · {FAMILIES.get(str(r['family']), str(r['family']))}")
        lines += [factor_line(m, e) for m, e in r["level"].items()]
    return "\n".join(lines)


def render_measure(found: Sequence[Mapping[str, Any]]) -> str:
    lines = [f"Nivel de esta semana medido ahora ({level.VERSION}); no se guarda nada"]
    for r in found:
        lines.append(f"Semana del {_day(str(r['block']))} · {FAMILIES.get(str(r['family']), str(r['family']))}"
                     f"{' · ya registrada' if r['recorded'] is not None else ' · sin registrar todavía'}")
        for m, e in r["level"].items():
            lines.append(factor_line(m, e))
            was = None if r["recorded"] is None else r["recorded"].get(m)
            if was is not None and (was["home"], was["away"]) != (e["home"], e["away"]):
                lines.append(f"      registrado al empezar la semana: local por {_num(float(was['home']))} · visitante por {_num(float(was['away']))} "
                             f"({was['matches']} partidos); el registrado es el que se usa toda la semana")
    return "\n".join(lines)


def render_score(report: Mapping[str, Any]) -> str:
    w = report["window"]
    lines = [f"Marcador de las dos versiones ({level.VERSION}) · partidos del {_day(w['since'])} al {_day(w['until'])} "
             f"(se esperan {w['wait_hours']:g} h los resultados)",
             f"Filas que dijeron las dos: {report['paired_rows']} · solo la familia: {report['family_only']} · solo la reajustada: "
             f"{report['level_only']} · sin calificar: {report['left_out']}"]
    if not report["families"]:
        lines.append("Todavía no hay partidos terminados con las dos versiones guardadas antes de empezar.")
    for name, f in report["families"].items():
        se = "sin dato" if f["log_loss_diff_se"] is None else _num(f["log_loss_diff_se"])
        lines.append(f"{FAMILIES.get(name, name)}: {f['matches']} partidos, {f['rows']} filas, líneas con al menos {board.MIN_ROWS} "
                     f"partidos: {f['lines_read']} · distancia media entre lo dicho y lo ocurrido: familia {_pts(f['gap_family'])} pts, "
                     f"reajustada {_pts(f['gap_level'])} pts · log loss: reajustada menos familia {_num(f['log_loss_diff'])} ± {se} "
                     f"por fila (negativo es mejor) · veredicto: {f['verdict']}")
        for m in f["markets"]:
            mse = "sin dato" if m["log_loss_diff_se"] is None else _num(m["log_loss_diff_se"])
            lines.append(f"   {m['key']:<16} {m['lines_read']:>2} de {m['lines']:>2} líneas · {m['matches']} partidos · distancia media "
                         f"{_pts(m['gap_family'])} → {_pts(m['gap_level'])} pts · peor línea {_pts(m['worst_family'])} → "
                         f"{_pts(m['worst_level'])} pts · log loss {_num(m['log_loss_diff'])} ± {mse}")
    if report.get("levels"):
        lines += ["", render_levels(report["levels"])]
    lines += ["", f"«gana»: {board.MIN_MATCHES} partidos o más, menor distancia media que la familia y un log loss que no es peor en más de "
                  "un error estándar. Es una lectura para decidir; nada la lee."]
    return "\n".join(lines)


def measure_now(conn: psycopg.Connection[Any], at: datetime) -> list[dict[str, Any]]:
    """The level of the current week of every family, measured with what is stored now, beside the recorded one. Records nothing."""
    block = level.block_start(at)
    out = []
    for spec in family.SPECS:
        loaded = {m: history.load(conn, m, since=at - timedelta(days=family.HISTORY_DAYS), cutoff=at, with_referee=bool(spec.referee_kappa))
                  for m in spec.measures}
        found = job.recorded(conn, spec, block)
        out.append({"family": spec.key, "block": block.date().isoformat(), "level": level.measure_week(spec, loaded, block=block).as_json(),
                    "recorded": None if found is None else found[1].as_json()})
    return out


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.days < 1:
        print("--days must be at least 1", file=sys.stderr)
        return CANNOT
    now = datetime.now(UTC)
    try:
        with psycopg.connect(args.dsn or settings.database.psycopg_url, options=READ_ONLY, autocommit=True) as conn:
            if args.command == "levels":
                rows = board.levels(conn, since=now - timedelta(days=args.days))
                print(json.dumps(rows, ensure_ascii=False) if args.as_json else render_levels(rows))
            elif args.command == "measure":
                found = measure_now(conn, now)
                print(json.dumps(found, ensure_ascii=False) if args.as_json else render_measure(found))
            else:
                report = board.read(conn, now=now, days=args.days, wait_hours=args.wait_hours)
                print(json.dumps(report, ensure_ascii=False) if args.as_json else render_score(report))
    except psycopg.Error as exc:
        print(f"cannot read: {type(exc).__name__}: {exc}"[:300], file=sys.stderr)
        return CANNOT
    return OK


if __name__ == "__main__":
    raise SystemExit(main())
