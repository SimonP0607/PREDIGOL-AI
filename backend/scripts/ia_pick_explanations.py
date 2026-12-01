"""PrediGol Intelligence - the explanation of a pick, over the real records (``pick-explanation-v1``): read only.

    python -m scripts.ia_pick_explanations --pick 466697 [--json]          # one pick's explanation, part by part, in Spanish
    python -m scripts.ia_pick_explanations --sample 50 [--days 14] [--json]   # the explanations of the parlays' picks of the last days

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
    return {"explanation": explanation.as_json(), "notes": loaded.notes, "result": None if result is None else str(result["result_status"]),
            "houses": loaded.pick.houses}


def sample(conn: psycopg.Connection[Any], *, days: int, limit: int) -> dict[str, Any]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(SAMPLE_SQL, {"days": days, "n": limit})
        ids = [int(r["pick_id"]) for r in cur.fetchall()]
    rows = [one(conn, i) for i in ids]
    verdicts = Counter(r["explanation"]["verdict"] for r in rows)
    conflicts = Counter(c for r in rows for c in r["explanation"]["conflicts"])
    thin = sum(1 for r in rows if r["houses"] is None or r["houses"] < pe.MIN_HOUSES)
    results = Counter(r["result"] or "sin liquidar" for r in rows)
    return {"version": pe.VERSION, "days": days, "picks": len(rows), "verdicts": dict(verdicts), "conflicts": dict(conflicts),
            "thin_market": thin, "results": dict(results), "rows": rows}


def render_one(o: dict[str, Any]) -> str:
    e = o["explanation"]
    out = [f"Pick {e['pick_id']} (partido {e['fixture_id']}) · {VERDICT_ES[e['verdict']]} · resultado: {o['result'] or 'sin liquidar'}"]
    for part in e["parts"]:
        out.append(f"  {part['code'].upper()}")
        out.extend(f"    - {s['es']}" for s in part["statements"])
    return "\n".join(out) + "\n"


def render(r: dict[str, Any]) -> str:
    n = r["picks"]
    out = [f"Explicaciones de picks · {r['version']} · {n} picks de los parlays de los últimos {r['days']} días (los N más nuevos, sin mirar su resultado)"]
    if not n:
        return out[0] + "\n  Ninguno.\n"
    out.append("  Veredicto: " + "; ".join(f"{VERDICT_ES[v]} {r['verdicts'].get(v, 0)}" for v in pe.VERDICTS))
    out.append("  Conflictos: " + ("; ".join(f"{k} {v}" for k, v in sorted(r["conflicts"].items())) or "ninguno"))
    out.append(f"  Referencia de mercado de menos de {pe.MIN_HOUSES} casas (o sin dato): {r['thin_market']} de {n}")
    out.append("  Resultados: " + "; ".join(f"{k} {v}" for k, v in sorted(r["results"].items())))
    if n < MIN_FOR_VERDICT:
        out.append(f"  Con menos de {MIN_FOR_VERDICT} picks no hay veredicto sobre ninguna proporción.")
    for row in r["rows"]:
        e = row["explanation"]
        out.append(f"  - pick {e['pick_id']} · {VERDICT_ES[e['verdict']]} · conflictos: {', '.join(e['conflicts']) or 'ninguno'} · casas: {row['houses']}")
    return "\n".join(out) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    ap.add_argument("--pick", type=int, default=None, help="picks.picks.id: that pick's explanation")
    ap.add_argument("--sample", type=int, default=None, help="the explanations of the N newest picks that entered a parlay")
    ap.add_argument("--days", type=int, default=14)
    ap.add_argument("--json", action="store_true", dest="as_json")
    ap.add_argument("--dsn", default=None)
    args = ap.parse_args(argv)
    try:
        if (args.pick is None) == (args.sample is None):
            raise ValueError("give --pick or --sample")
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
            out = one(conn, args.pick) if args.pick is not None else sample(conn, days=args.days, limit=args.sample)
    except (psycopg.Error, ValueError) as exc:
        sys.stderr.write(f"cannot run: {type(exc).__name__}: {exc}\n")
        return CANNOT
    if args.as_json:
        sys.stdout.write(json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True, default=str) + "\n")
    else:
        sys.stdout.write(render_one(out) if "explanation" in out else render(out))
    return OK


if __name__ == "__main__":
    raise SystemExit(main())
