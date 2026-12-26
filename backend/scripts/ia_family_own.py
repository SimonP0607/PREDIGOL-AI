"""The shots, the shots on target and the fouls of a match, read by the owner (sixth axis, IA-567 and IA-568, ``family-own-v1``). Read only.

    python -m scripts.ia_family_own levels                       # the level each week was stated with, as it was recorded
    python -m scripts.ia_family_own measure                      # the level of this week and the dispersion measured now
    python -m scripts.ia_family_own measure --fixture 7890       # and what would be said of that match (nothing is stored)
    python -m scripts.ia_family_own score --days 14              # what was said against what happened, line by line
    python -m scripts.ia_family_own score --days 14 --json

``levels`` reads the record of each week (the versions of the models). ``measure`` measures again, with what is stored now, what
the first pass of a week measures - the level of the week and the dispersion left with the level of each week (the recorded ones are
the ones in use, and are printed beside when they differ) - and, with ``--fixture``, states the lines of those matches without storing
them. ``score`` grades the last row stored before each match that has finished against its count
(``fbi.familylevel.own.scoreboard``): no house of ours prices these lines in three, so it reads calibration, never a market.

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
from fbi.familylevel import board, job, level, own

OK, CANNOT = 0, 2
READ_ONLY: Final = "-c default_transaction_read_only=on -c statement_timeout=95000 -c TimeZone=UTC"
COUNTS: Final = {"shots_ft": "tiros", "shots_on_target_ft": "tiros a puerta", "fouls_ft": "faltas"}
MARKETS: Final = {"SHOTS_OU": "tiros del partido", "SHOTS_OU_HOME": "tiros del local", "SHOTS_OU_AWAY": "tiros del visitante",
                  "SHOTS_1X2": "quién tira más", "SOT_OU": "tiros a puerta del partido", "SOT_OU_HOME": "tiros a puerta del local",
                  "SOT_OU_AWAY": "tiros a puerta del visitante", "SOT_1X2": "quién tira más a puerta", "FOULS_OU": "faltas del partido",
                  "FOULS_OU_HOME": "faltas del local", "FOULS_OU_AWAY": "faltas del visitante", "FOULS_1X2": "quién comete más faltas"}
SELECTIONS: Final = {"Over": "más de", "Under": "menos de", "Home": "el local", "Draw": "los mismos", "Away": "el visitante"}
MIN_ROWS: Final = board.MIN_ROWS


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="ia_family_own", description=(__doc__ or "").split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("levels", "measure", "score"))
    ap.add_argument("--days", type=int, default=14, help="score: the kick-offs of the last DAYS days; levels: the weeks of the last DAYS "
                                                         "days (default 14)")
    ap.add_argument("--wait-hours", type=float, default=30.0, help="score: leave out the matches of the last hours (default 30)")
    ap.add_argument("--fixture", type=int, action="append", default=[], help="measure: a match to state now (repeat for several)")
    ap.add_argument("--json", action="store_true", dest="as_json", help="print the reading as JSON")
    ap.add_argument("--dsn", help="the database (default: the worker's own)")
    return ap


def _num(x: float, places: int = 4) -> str:
    return f"{x:.{places}f}".replace(".", ",")


def _pct(x: float) -> str:
    return f"{100 * x:.1f}".replace(".", ",")


def _day(iso: str) -> str:
    return f"{iso[8:10]}-{iso[5:7]}-{iso[:4]}"


def factor_line(measure: str, entry: Mapping[str, Any]) -> str:
    """One count of a week, in the owner's words."""
    name = COUNTS.get(measure, measure)
    if entry.get("why"):
        return f"   {name}: sin reajuste ({entry['why']}; {entry['matches']} partidos)"
    return (f"   {name}: local por {_num(float(entry['home']))} · visitante por {_num(float(entry['away']))} "
            f"(medido en {entry['matches']} partidos de los {level.LEVEL_DAYS} días anteriores)")


def render_levels(rows: Sequence[Mapping[str, Any]]) -> str:
    lines = [f"Nivel de los tiros y de los tiros a puerta, semana a semana ({own.VERSION})"]
    if not rows:
        return "\n".join([*lines, "Todavía no hay ninguna semana registrada: la primera pasada con el interruptor en sombra la mide y la guarda."])
    for r in rows:
        lines.append(f"Semana del {_day(str(r['block']))} · {COUNTS.get(str(r['family']), str(r['family']))}")
        lines += [factor_line(m, e) for m, e in r["level"].items()]
    return "\n".join(lines)


def selection_text(key: str, line: float, selection: str) -> str:
    word = SELECTIONS.get(selection, selection)
    return f"{word} {str(line).replace('.', ',')}" if selection in ("Over", "Under") else word


def dispersion_line(d: Mapping[str, Any]) -> str:
    """The dispersion of a week, in the owner's words."""
    if d.get("home") is None:
        return (f"   dispersión: sin medir (solo {d['matches']} partidos pronosticados antes de jugarse en los {d['days']} días anteriores): "
                "esta semana no se dice nada")
    return (f"   dispersión con el nivel de cada semana: local {_num(float(d['home']))} · visitante {_num(float(d['away']))} · total "
            f"{_num(float(d['total']))} ({d['matches']} partidos de los {d['days']} días anteriores, pronosticados antes de jugarse)")


def render_measure(found: Sequence[Mapping[str, Any]]) -> str:
    lines = [f"Tiros y tiros a puerta medidos ahora ({own.VERSION}); no se guarda nada"]
    for r in found:
        was = r["recorded"]
        lines.append(f"Semana del {_day(str(r['block']))} · {COUNTS.get(str(r['count']), str(r['count']))}"
                     f"{' · ya registrada' if was is not None else ' · sin registrar todavía'}")
        for m, e in r["level"].items():
            lines.append(factor_line(m, e))
            before = None if was is None else was["level"].get(m)
            if before is not None and (before["home"], before["away"]) != (e["home"], e["away"]):
                lines.append(f"      registrado al empezar la semana: local por {_num(float(before['home']))} · visitante por "
                             f"{_num(float(before['away']))} ({before['matches']} partidos); el registrado es el que se usa toda la semana")
        lines.append(dispersion_line(r["dispersion"]))
        if was is not None and was["dispersion"] != r["dispersion"]:
            lines.append("      registrada al empezar la semana:" + dispersion_line(was["dispersion"]).replace("   dispersión", " dispersión", 1)
                         + "; la registrada es la que se usa toda la semana")
        for s in r["stated"]:
            lines.append(f"   Partido {s['fixture_id']}: media del local {_num(s['mean_home'], 2)} · del visitante {_num(s['mean_away'], 2)}")
            for m in s["markets"]:
                said = " · ".join(f"{SELECTIONS.get(sel, sel)} {_pct(p)} %" for sel, p in m["outcomes"] if sel != "Under")
                at = "" if m["key"].endswith("_1X2") else f" {str(m['line']).replace('.', ',')}"
                lines.append(f"      {MARKETS.get(m['key'], m['key'])}{at}: {said}")
        if r["fixtures"] and not r["stated"]:
            lines.append("   De los partidos pedidos no se puede decir nada: su competición no tiene historial bastante o no conoce a un equipo.")
    return "\n".join(lines)


def render_score(report: Mapping[str, Any]) -> str:
    w = report["window"]
    lines = [f"Tiros y tiros a puerta: lo dicho frente a lo ocurrido ({report['version']}) · partidos del {_day(w['since'])} al "
             f"{_day(w['until'])} (se esperan {w['wait_hours']:g} h los resultados) · {w['forecast_rows']} filas leídas · sin calificar: "
             f"{report['left_out']}"]
    if not report["models"]:
        lines.append("Todavía no hay partidos terminados con su pronóstico guardado antes de empezar.")
    for model, m in report["models"].items():
        e = m["every_line"]
        lines.append(f"{model}: {e['fixtures']} partidos, {e['rows']} filas · log loss {_num(e['log_loss'])} frente a {_num(e['log_loss_constant'])} "
                     f"de decir siempre la frecuencia (ganancia {_num(e['gain'])} por fila) · distancia de calibración {_pct(e['ece'])} pts")
        for x in m["markets"]:
            if x["selection"] == "Under":
                continue
            few = "" if x["n"] >= MIN_ROWS else f" (menos de {MIN_ROWS} partidos: no se lee)"
            lines.append(f"   {MARKETS.get(x['key'], x['key'])} · {selection_text(x['key'], x['line'], x['selection'])}: {x['n']} partidos · "
                         f"dicho {_pct(x['mean_p'])} % · ocurrió {_pct(x['observed'])} % · distancia "
                         f"{_pct(abs(x['mean_p'] - x['observed']))} pts{few}")
    lines += ["", "Es una lectura de calibración: ninguna de nuestras casas da estas líneas en tres, así que no se puede medir contra un mercado. "
                  "Nada la lee."]
    return "\n".join(lines)


def measure_now(conn: psycopg.Connection[Any], at: datetime, fixtures: Sequence[int]) -> list[dict[str, Any]]:
    """What the first pass of this week measures, count by count, measured again with what is stored now - the level of the week and the
    dispersion - beside the recorded ones, and what would be stated of ``fixtures`` with the ones in use. Records and stores nothing."""
    block = level.block_start(at)
    targets = own.targets_of(conn, fixtures) if fixtures else {}
    available = family.available_keys(conn) if fixtures else frozenset()
    out = []
    for spec in own.SPECS:
        loaded = own.history_of(conn, spec, at)
        measured = own.measure(spec, loaded[spec.measures[0]], block=block)
        found = own.recorded(conn, spec, block)
        week = measured if found is None else found[1]
        said = [] if week.dispersion is None else [
            {"fixture_id": s.fixture_id, "mean_home": s.mean_home, "mean_away": s.mean_away,
             "markets": [{"key": m.market_key, "line": m.line, "outcomes": [[sel, p] for sel, p in m.outcomes]} for m in s.markets]}
            for s in own.stated(spec, loaded, targets, at=at, week=week.level, dispersion=week.dispersion, available=available,
                                report=job.SpecReport())]
        out.append({"count": spec.key, "block": block.date().isoformat(), "level": measured.level.as_json(),
                    "dispersion": measured.dispersion_json(),
                    "recorded": None if found is None else {"level": found[1].level.as_json(), "dispersion": found[1].dispersion_json()},
                    "fixtures": list(fixtures), "stated": said})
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
                rows = board.levels(conn, since=now - timedelta(days=args.days), specs=own.SPECS)
                print(json.dumps(rows, ensure_ascii=False) if args.as_json else render_levels(rows))
            elif args.command == "measure":
                found = measure_now(conn, now, args.fixture)
                print(json.dumps(found, ensure_ascii=False) if args.as_json else render_measure(found))
            else:
                report = own.scoreboard(conn, now=now, days=args.days, wait_hours=args.wait_hours)
                print(json.dumps(report, ensure_ascii=False) if args.as_json else render_score(report))
    except psycopg.Error as exc:
        print(f"cannot read: {type(exc).__name__}: {exc}"[:300], file=sys.stderr)
        return CANNOT
    return OK


if __name__ == "__main__":
    raise SystemExit(main())
