"""PrediGol Intelligence - the explanation of a pick, over the real records (``pick-explanation-v1``): read only.

    python -m scripts.ia_pick_explanations --pick 466697 [--json]          # one pick's explanation, part by part, in Spanish
    python -m scripts.ia_pick_explanations --sample 50 [--days 14] [--json]   # the explanations of the parlays' picks of the last days
    python -m scripts.ia_pick_explanations --parlay 117 [--json]           # one parlay: its checks, its joint risk and each selection's verdict

The sample is the picks that entered a parlay in the last ``--days`` days, the newest N by id and each pick once: no outcome is looked at to
choose them. What it reports is the first thing to read before any explanation is shown: how many CAN be explained (``explicable``), how many
the evidence contradicts (``en_conflicto``, with which conflicts) and how many nothing backs (``sin_respaldo``: a pick that cannot be
explained is a candidate to abstain, never to be justified with filler); how many have a market reference of fewer than three houses; and the
results of the settled ones, side by side and with no verdict under 30. Each explanation is built as of the pick's own moment. Nothing is
stored, shown to a reader or read by a decision. Exit 0 when it ran, 2 when it cannot.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Sequence
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row

from fbi.chronicle import parlay_explanation as px
from fbi.chronicle import parlay_explanation_inputs as parlay_inputs
from fbi.chronicle import pick_explanation as pe
from fbi.chronicle import pick_explanation_inputs as inputs

OK, CANNOT = 0, 2
READ_ONLY: Final = "-c TimeZone=UTC -c default_transaction_read_only=on -c statement_timeout=95000"
MIN_FOR_VERDICT: Final = 30
SAMPLE_SQL: Final = """
SELECT DISTINCT ON (l.pick_id) l.pick_id
  FROM picks.parlay_legs l
 WHERE l.added_at >= now() - make_interval(days => %(days)s)
 ORDER BY l.pick_id DESC
 LIMIT %(n)s
"""
RESULT_SQL: Final = "SELECT result_status FROM picks.pick_results WHERE pick_id = %(id)s ORDER BY settled_at DESC LIMIT 1"
VERDICT_ES: Final = {pe.EXPLICABLE: "se puede explicar", pe.EN_CONFLICTO: "la evidencia la contradice en algo", pe.SIN_RESPALDO: "nada la respalda"}


def one(conn: psycopg.Connection[Any], pick_id: int) -> dict[str, Any]:
    got = inputs.explain(conn, pick_id)
    if got is None:
        raise ValueError(f"no such pick: {pick_id}")
    explanation, loaded = got
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(RESULT_SQL, {"id": pick_id})
        result = cur.fetchone()
    documents = loaded.notes.get("documents") or {}
    rebuilt = any(isinstance(d, dict) and d.get("status") == "ok" for d in documents.values())
    return {"explanation": explanation.as_json(), "notes": loaded.notes, "result": None if result is None else str(result["result_status"]),
            "houses": loaded.pick.houses, "rebuildable": rebuilt}


def parlay(conn: psycopg.Connection[Any], parlay_id: int) -> dict[str, Any]:
    got = parlay_inputs.explain(conn, parlay_id)
    if got is None:
        raise ValueError(f"no such parlay: {parlay_id}")
    explanation, loaded = got
    return {"parlay": explanation.as_json(), "notes": loaded.notes,
            "picks": {str(n): {"verdict": e.verdict, "conflicts": list(e.conflicts)} for n, e in sorted(loaded.picks.items())}}


def sample(conn: psycopg.Connection[Any], *, days: int, limit: int) -> dict[str, Any]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(SAMPLE_SQL, {"days": days, "n": limit})
        ids = [int(r["pick_id"]) for r in cur.fetchall()]
    rows = [one(conn, i) for i in ids]
    verdicts = Counter(r["explanation"]["verdict"] for r in rows)
    conflicts = Counter(c for r in rows for c in set(r["explanation"]["conflicts"]))
    thin = sum(1 for r in rows if r["houses"] is None or r["houses"] < pe.MIN_HOUSES)
    results = Counter(r["result"] or "sin liquidar" for r in rows)
    gone = sum(1 for r in rows if not r["rebuildable"])
    return {"version": pe.VERSION, "days": days, "picks": len(rows), "verdicts": dict(verdicts), "conflicts": dict(conflicts),
            "thin_market": thin, "results": dict(results), "not_rebuildable": gone, "rows": rows}


def render_one(o: dict[str, Any]) -> str:
    e = o["explanation"]
    out = [f"Pick {e['pick_id']} (partido {e['fixture_id']}) · {VERDICT_ES[e['verdict']]} · resultado: {o['result'] or 'sin liquidar'}"]
    for part in e["parts"]:
        out.append(f"  {part['code'].upper()}")
        out.extend(f"    - {s['es']}" for s in part["statements"])
    return "\n".join(out) + "\n"


STATE_ES: Final = {px.CUMPLE: "cumple", px.NO_CUMPLE: "NO cumple", px.SIN_MEDIR: "sin medir"}


def render_parlay(o: dict[str, Any]) -> str:
    e = o["parlay"]
    out = [f"Parlay {e['parlay_id']} · {'se puede combinar' if e['verdict'] == px.COMBINABLE else 'NO se puede combinar'} · {e['risk']['es']}"]
    for c in e["checks"]:
        out.append(f"  - {c['code']} [{STATE_ES[c['state']]}]: {c['es']}")
    for n, p in o["picks"].items():
        out.append(f"  selección {n}: {VERDICT_ES[p['verdict']]} · conflictos: {', '.join(p['conflicts']) or 'ninguno'}")
    for x in e["effects"]:
        out.append(f"  sin la selección {x['leg_no']}: probabilidad {x['p_without']} y cuota {x['odds_without']}")
    return "\n".join(out) + "\n"


def render(r: dict[str, Any]) -> str:
    n = r["picks"]
    out = [f"Explicaciones de picks · {r['version']} · {n} picks de los parlays de los últimos {r['days']} días (los N más nuevos, sin mirar su resultado)"]
    if not n:
        return out[0] + "\n  Ninguno.\n"
    out.append("  Veredicto: " + "; ".join(f"{VERDICT_ES[v]} {r['verdicts'].get(v, 0)}" for v in pe.VERDICTS))
    out.append(f"  No reconstruibles (los documentos de estadísticas de ese momento ya no existen): {r['not_rebuildable']} de {n}; su «nada la respalda» "
               "no juzga el pick: dice que lo conocido entonces no se conserva")
    out.append("  Conflictos (cada uno una vez por pick): " + ("; ".join(f"{k} {v}" for k, v in sorted(r["conflicts"].items())) or "ninguno"))
    out.append(f"  Referencia de mercado de menos de {pe.MIN_HOUSES} casas (o sin dato): {r['thin_market']} de {n}")
    out.append("  Resultados: " + "; ".join(f"{k} {v}" for k, v in sorted(r["results"].items())))
    if n < MIN_FOR_VERDICT:
        out.append(f"  Con menos de {MIN_FOR_VERDICT} picks no hay veredicto sobre ninguna proporción.")
    for row in r["rows"]:
        e = row["explanation"]
        names = sorted(set(e["conflicts"]))
        out.append(f"  - pick {e['pick_id']} · {VERDICT_ES[e['verdict']]}{'' if row['rebuildable'] else ' (no reconstruible)'} · conflictos: "
                   f"{', '.join(names) or 'ninguno'} · casas: {row['houses']}")
    return "\n".join(out) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    ap.add_argument("--pick", type=int, default=None, help="picks.picks.id: that pick's explanation")
    ap.add_argument("--parlay", type=int, default=None, help="picks.parlays.id: that parlay's explanation")
    ap.add_argument("--sample", type=int, default=None, help="the explanations of the N newest picks that entered a parlay")
    ap.add_argument("--days", type=int, default=14)
    ap.add_argument("--json", action="store_true", dest="as_json")
    ap.add_argument("--dsn", default=None)
    args = ap.parse_args(argv)
    try:
        if sum(x is not None for x in (args.pick, args.sample, args.parlay)) != 1:
            raise ValueError("give one of --pick, --sample or --parlay")
        if args.sample is not None and not 1 <= args.sample <= 200:
            raise ValueError("--sample is between 1 and 200")
        if not 1 <= args.days <= 60:
            raise ValueError("--days is between 1 and 60")
        if args.dsn:
            dsn = args.dsn
        else:
            from fbi.core.config import settings

            dsn = settings.database.psycopg_url
        with psycopg.connect(dsn, options=READ_ONLY) as conn:
            out = (one(conn, args.pick) if args.pick is not None else parlay(conn, args.parlay) if args.parlay is not None
                   else sample(conn, days=args.days, limit=args.sample))
    except (psycopg.Error, ValueError) as exc:
        sys.stderr.write(f"cannot run: {type(exc).__name__}: {exc}\n")
        return CANNOT
    if args.as_json:
        sys.stdout.write(json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True, default=str) + "\n")
    else:
        sys.stdout.write(render_one(out) if "explanation" in out else render_parlay(out) if "parlay" in out else render(out))
    return OK


if __name__ == "__main__":
    raise SystemExit(main())
