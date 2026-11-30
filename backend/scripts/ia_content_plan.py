"""PrediGol Intelligence - RP-7.1 and RP-7.2: the plan of six questions and its quick reading over the real matches.

    python -m scripts.ia_content_plan [--days 2] [--at 2026-12-01T12:00:00+00:00] [--focus resultado_mas_probable|ninguna] [--json]
    python -m scripts.ia_content_plan --fixture 48211 [--at ...] [--focus ...] [--market 1X2 --selection Home [--line 0]]   # one match
    python -m scripts.ia_content_plan --sheet 50 [--days 7] [--at ...] [--focus ...]                                         # review sheet

For the matches with a market still to be played in the coming days: how many have their plan (the piece's indicator: all of them) and their
quick reading clean by its own control, which of the six answers are empty and with which word, and how the levels of evidence are spread -
the first thing to look at before the level is used for anything. ``--fixture`` (``core.fixtures.id``) prints one match's quick reading and
plan with the notes of what it was made from; with ``--market`` and ``--selection`` the reading is about that selection. ``--sheet N``
prints the review sheet of the quick reading: the next N matches in kick-off order (never chosen), each line with the facts it names, for
a person to mark any claim no fact backs. Read only: the connection refuses writes, no plan or text is stored, nothing is shown to a reader
and nothing here is read by a decision, a forecast or a page. Exit 0 when it ran, 2 when it cannot.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from typing import Any, Final

import psycopg

from fbi.chronicle import plan_v2, plan_v2_report
from fbi.chronicle import plan_v2_inputs as inputs

OK, CANNOT = 0, 2
READ_ONLY: Final = "-c TimeZone=UTC -c default_transaction_read_only=on -c statement_timeout=95000"
QUESTION_ES: Final = {"que_observamos": "Qué observamos", "por_que_importa": "Por qué importa", "que_lo_respalda": "Qué lo respalda",
                      "que_puede_salir_mal": "Qué puede salir mal", "que_precio_existe": "Qué precio existe",
                      "que_conclusion": "Qué conclusión corresponde"}
WORD_ES: Final = {
    "con_respuesta": "con respuesta",
    plan_v2.NO_STATISTICS: "no llegó ninguna estadística",
    plan_v2.NO_FAVOUR: "hay tendencias que se apartan de la liga y ninguna va a favor de la selección",
    plan_v2.NO_REFERENCE: "menos de tres casas: referencia insuficiente",
    plan_v2.EMPTY["que_observamos"]: "ninguna tendencia se aparta de su liga",
    plan_v2.EMPTY["por_que_importa"]: "sin hechos de contexto",
    plan_v2.EMPTY["que_lo_respalda"]: "sin ningún hecho que citar",
    plan_v2.EMPTY["que_puede_salir_mal"]: "sin dato contrario ni duda conocida",
    plan_v2.EMPTY["que_precio_existe"]: "sin precio",
    plan_v2.EMPTY["que_conclusion"]: "sin selección",
}
SUPPORT_ES: Final = {"estadistica": "una tendencia fuerte", "contexto": "un hecho de contexto cierto", "precio": "una referencia de precio suficiente",
                     "busqueda": "una búsqueda web hecha"}
COVERAGE_ES: Final = {plan_v2.COVERED: "con búsqueda", plan_v2.NOT_COVERED: "sin búsqueda", plan_v2.NO_RECORD: "sin registro"}
FOCUS_ES: Final = {plan_v2_report.STATED: "con cifra que se puede enunciar", plan_v2_report.CARRIED: "con selección y sin cifra enunciable",
                   plan_v2_report.NO_FOCUS: "sin selección"}
MODE_ES: Final = {inputs.FOCUS_NONE: "sin selección", inputs.FOCUS_LIKELIEST: "el resultado más probable del partido",
                  inputs.FOCUS_ASKED: "la selección pedida"}
REASON_ES: Final = {
    inputs.NO_FIGURE: "los modelos no dan cifra",
    inputs.NO_PRICES: "el partido no tiene precios en vigor",
    inputs.NOT_PRICED: "ninguna casa cotiza la selección",
    inputs.PRICE_AFTER: "el precio en vigor es posterior al momento pedido",
    inputs.NO_PACKET: "sin paquete del partido",
    inputs.WITH_PACKET: "con paquete del partido",
    "ok": "con hechos", "sin_hechos": "documento sin ningún hecho citable", "no_document": "no hay documento",
    "after_cutoff": "el documento es posterior al momento pedido",
}
DOCUMENT_ES: Final = {"home:all": "local, toda la temporada", "home:home": "local, en casa", "away:all": "visitante, toda la temporada",
                      "away:away": "visitante, fuera"}


def _counts(counts: Mapping[str, int], names: Mapping[str, str]) -> str:
    shown = [(names.get(k, k), n) for k, n in counts.items() if n]
    return " · ".join(f"{name}: {n}" for name, n in sorted(shown, key=lambda kv: (-kv[1], kv[0]))) or "ninguno"


def render(r: Mapping[str, Any]) -> str:
    """The report of the coming days, in the owner's words."""
    plans, matches = int(r["plans"]), int(r["matches"])
    share = "sin partidos" if not matches else f"{100 * plans // matches} %"
    out = [f"Plan de contenido de seis preguntas ({r['plan_version']}) a {r['at']}",
           f"Días: {', '.join(r['days'])}. La lectura habla de: {MODE_ES.get(r['focus_mode'], r['focus_mode'])}.",
           "",
           f"Partidos con mercado por jugar: {matches}. Con plan: {plans} ({share}).",
           ]
    if r["failed"]:
        out.append("  No se pudo construir el plan ni escribir la lectura de: "
                   + ", ".join(f"{f['fixture_id']} ({f['error']})" for f in r["failed"]))
    readings = r["readings"]
    out.append(f"Lectura rápida ({readings['version']}): escrita para {readings['written']} planes. Sin ningún reparo de su propio control: "
               f"{readings['clean']['es']} en español y {readings['clean']['en']} en inglés.")
    for bad in readings["problems"]:
        out.append(f"  Partido {bad['fixture_id']} ({bad['lang']}): " + "; ".join(bad["problems"]))
    out += ["",
            f"Nivel de evidencia ({r['level_version']}; no mira ningún resultado): " + " · ".join(f"{k}: {v}" for k, v in r["levels"].items()),
            "Apoyos que tienen los planes: " + _counts(r["supports"], SUPPORT_ES),
            "Planes por número de apoyos: " + " · ".join(f"{k}: {v}" for k, v in r["supports_held"].items()),
            f"Planes con un dato contrario: {r['with_contrary_fact']}. De ellos, con el contrario tan fuerte como lo mejor a favor: {r['contradicted']}.",
            "Hechos observados por plan: " + " · ".join(f"{k}: {v}" for k, v in r["observed"].items()),
            "",
            "Selección: " + _counts(r["focus"]["states"], FOCUS_ES),
            ]
    if r["focus"]["selections"]:
        out.append("  Por selección: " + _counts(r["focus"]["selections"], {}))
    if r["focus"]["missing"]:
        out.append("  Sin cifra: " + _counts(r["focus"]["missing"], REASON_ES))
    if r["price_missing"]:
        out.append("  Sin referencia de precio: " + _counts(r["price_missing"], REASON_ES))
    out += ["Búsqueda web: " + _counts(r["coverage"], COVERAGE_ES), "", "Las seis respuestas:"]
    for code in plan_v2.QUESTIONS:
        out.append(f"  {QUESTION_ES[code]}: " + _counts(r["answers"][code], WORD_ES))
    out += ["", "De dónde sale el contexto: " + _counts(r["context"], REASON_ES), "Documentos de estadísticas leídos:"]
    for name, counts in r["documents"].items():
        out.append(f"  {DOCUMENT_ES.get(name, name)}: " + _counts(counts, REASON_ES))
    return "\n".join(out) + "\n"


def _fact(item: Mapping[str, Any]) -> str:
    p = item["params"]
    if item["kind"] == "stat.trend":
        return (f"{p.get('team')}: {p.get('key')} {p.get('hits')} de {p.get('n')} (liga {p.get('league_pct')} %), "
                f"peso {item['weight']}, {item['relation'] or 'sin relación con la selección'}")
    return f"{item['kind']}" + (f" ({item['side']})" if item["side"] else "")


def render_one(o: Mapping[str, Any]) -> str:
    """One match's plan: each answer with its facts or its word for having none."""
    plan, notes = o["plan"], o["notes"]
    items = {i["id"]: i for i in plan["items"]}
    focus = plan["focus"]
    out = [f"{plan['match']['home']} - {plan['match']['away']} ({plan['match']['competition']}) · partido {plan['fixture_id']} · a {plan['at']}",
           f"Huella del plan: {o['hash']}",
           "Selección: " + ("ninguna" if focus is None else f"{focus['market']} {focus['selection']} {focus['line']} ({MODE_ES.get(focus['chosen_by'], focus['chosen_by'])}); "
                            + ("cifra enunciable" if focus["stated"] else "sin cifra enunciable")),
           f"Nivel de evidencia: {plan['level']} · apoyos: {', '.join(plan['supports']) or 'ninguno'} · contradicho: {'sí' if plan['contradicted'] else 'no'}"
           f" · búsqueda web: {COVERAGE_ES.get(plan['coverage'], plan['coverage'])}",
           ""]
    for lang, title in (("es", "Lectura rápida"), ("en", "Quick reading")):
        out += [f"{title} ({o['readings'][lang]['version']}, {lang}):", *(f"  {x['text']}" for x in o["readings"][lang]["lines"])]
        if o["reading_problems"][lang]:
            out.append("  REPAROS DE SU CONTROL: " + "; ".join(o["reading_problems"][lang]))
    out.append("")
    for a in plan["answers"]:
        head = QUESTION_ES[a["code"]] + (f" — {WORD_ES.get(a['abstention'], a['abstention'])}" if a["abstention"] else "")
        out.append(head)
        if a["code"] != "que_lo_respalda":
            out += [f"  - {_fact(items[i])}" + (" [obligatorio]" if i in a["mandatory"] else "") for i in a["facts"]]
        block = {k: v for k, v in a["block"].items() if k != "citations"}
        if block:
            out.append("  " + json.dumps(block, ensure_ascii=False, sort_keys=True))
        if a["code"] == "que_lo_respalda":
            out.append(f"  {len(a['block'].get('citations', []))} citas")
    out += ["", "De qué se hizo: contexto " + REASON_ES.get(notes["context"], str(notes["context"]))
            + "; documentos " + ", ".join(f"{DOCUMENT_ES.get(k, k)}: {REASON_ES.get(str(d['status']), d['status'])} ({d['facts']} hechos)"
                                           for k, d in notes["documents"].items())
            + (f"; selección: {REASON_ES.get(notes['focus']['missing'], notes['focus']['missing'])}" if notes["focus"]["missing"] else "")
            + (f"; precio: {REASON_ES.get(notes['price'], notes['price'])}" if notes["price"] else "")
            + f"; filas del registro de búsqueda: {notes['coverage']}"]
    return "\n".join(out) + "\n"


LINE_ES: Final = {"seleccion": "La selección", "a_favor": "A favor", "en_contra": "En contra", "informacion": "La información"}


def render_sheet(sheet: Mapping[str, Any]) -> str:
    """The review sheet, in Markdown: each line of each reading with the facts it names and a box for the reviewer."""
    out = [f"# Hoja de revisión de la lectura rápida ({sheet['reading_version']})", "",
           f"Momento: {sheet['at']}. Partidos con mercado por jugar: {sheet['with_market']}. En esta hoja: los {len(sheet['matches'])} primeros "
           f"por hora de inicio (se pidieron {sheet['asked']}; no se eligen). La lectura habla de: "
           f"{MODE_ES.get(sheet['focus_mode'], sheet['focus_mode'])}.", "",
           "Qué revisar en cada línea: **¿dice algo que no esté en los hechos que nombra?** Una línea sin hechos solo puede decir que no hay "
           "nada que decir. Marca «no» o «sí» y, si es «sí», escribe qué. La última frase de la cuarta línea dice el nivel de evidencia del "
           "plan: bajo el nombre de cada partido están ese nivel y los apoyos de los que sale.", ""]
    for n, m in enumerate(sheet["matches"], start=1):
        if "error" in m:
            out += [f"## {n}. Partido {m['fixture_id']}: no se pudo escribir su lectura ({m['error']})", "",
                    "No hay nada que revisar de este partido. Queda nombrado en su sitio para que la hoja no lo deje fuera en silencio.", ""]
            continue
        held = ", ".join(SUPPORT_ES.get(x, x) for x in m["supports"]) or "ninguno"
        against = " Hay un hecho en contra tan pesado como lo mejor a favor." if m["contradicted"] else ""
        out += [f"## {n}. {m['match']['home']} - {m['match']['away']} ({m['match']['competition']}) · partido {m['fixture_id']}", "",
                f"Nivel de evidencia del plan: {m['level']}. Apoyos: {held}.{against}", ""]
        for lang, problems in m["problems"].items():
            if problems:
                out.append(f"**Reparos del control automático ({lang}):** " + "; ".join(problems))
        for line in m["lines"]:
            out += [f"**{LINE_ES.get(line['code'], line['code'])}.** {line['es']}", "", f"*{line['en']}*", ""]
            if line["facts"]:
                out += [f"- hecho `{f['id']}`: fuente {f.get('source', 'sin dato')}"
                        + (f", muestra {f['sample']}" if f.get("sample") is not None else "")
                        + (f", conocido el {f['known_at']}" if f.get("known_at") else "") for f in line["facts"]]
            else:
                out.append("- no nombra ningún hecho")
            out += ["- ¿algo sin hecho? [ ] no  [ ] sí: ", ""]
    return "\n".join(out) + "\n"


def run(conn: psycopg.Connection[Any], *, at: datetime, days: int, focus: str, fixture: int | None,
        asked: inputs.Asked | None, sheet: int | None = None) -> dict[str, Any]:
    """What the command answers: one match's plan when a match is named, the review sheet when one is asked for, the report of the coming
    days otherwise."""
    if sheet is not None:
        return plan_v2_report.sheet(conn, at=at, days=days, focus=focus, limit=sheet)
    if fixture is not None:
        found = plan_v2_report.one(conn, fixture, at=at, focus=inputs.FOCUS_ASKED if asked is not None else focus, asked=asked)
        if found is None:
            raise ValueError(f"no such fixture: {fixture}")
        return found
    return plan_v2_report.report(conn, at=at, days=days, focus=focus)


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    ap.add_argument("--days", type=int, default=plan_v2_report.DAYS, help="days of coming matches, today included (default 2)")
    ap.add_argument("--at", default=None, help="the moment asked, ISO 8601 with its offset; now by default")
    ap.add_argument("--focus", choices=(inputs.FOCUS_LIKELIEST, inputs.FOCUS_NONE), default=inputs.FOCUS_LIKELIEST)
    ap.add_argument("--fixture", type=int, default=None, help="core.fixtures.id: that match's plan")
    ap.add_argument("--market", default=None, help="with --fixture and --selection: the market of the selection asked for (1X2, OU, BTTS)")
    ap.add_argument("--selection", default=None)
    ap.add_argument("--line", type=float, default=0.0)
    ap.add_argument("--sheet", type=int, default=None, help="the review sheet of the quick reading: the next N matches (Markdown)")
    ap.add_argument("--json", action="store_true", dest="as_json")
    ap.add_argument("--dsn", default=None)
    args = ap.parse_args(argv)
    try:
        at = datetime.fromisoformat(args.at) if args.at else datetime.now(UTC)
        if at.tzinfo is None:
            raise ValueError("--at needs its offset (…+00:00)")
        if not 1 <= args.days <= 7:
            raise ValueError("--days is between 1 and 7")
        if (args.market is None) != (args.selection is None):
            raise ValueError("--market and --selection go together")
        if args.market is not None and args.fixture is None:
            raise ValueError("a selection is asked for one match: give --fixture")
        if args.sheet is not None and args.fixture is not None:
            raise ValueError("--sheet and --fixture do not go together")
        if args.sheet is not None and not 1 <= args.sheet <= 200:
            raise ValueError("--sheet is between 1 and 200")
        asked = None if args.market is None else inputs.Asked(args.market, args.selection, args.line)
        if args.dsn:
            dsn = args.dsn
        else:
            from fbi.core.config import settings

            dsn = settings.database.psycopg_url
        with psycopg.connect(dsn, options=READ_ONLY) as conn:
            out = run(conn, at=at, days=args.days, focus=args.focus, fixture=args.fixture, asked=asked, sheet=args.sheet)
    except (psycopg.Error, ValueError) as exc:
        sys.stderr.write(f"cannot run: {type(exc).__name__}: {exc}\n")
        return CANNOT
    if args.as_json:
        sys.stdout.write(json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    else:
        sys.stdout.write(render_one(out) if "plan" in out else render_sheet(out) if "asked" in out else render(out))
    return OK


if __name__ == "__main__":
    raise SystemExit(main())
