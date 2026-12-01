"""PrediGol Intelligence - the basic statistical chronicle of a match, over the real records (``basic-chronicle-v1``): read only.

    python -m scripts.ia_basic_chronicle --fixture 7821 [--lang es|en] [--json]    # one match's chronicle, section by section
    python -m scripts.ia_basic_chronicle --sample 20 [--days 3] [--json]           # the matches around today: how much of each can be told

What it reports first is how much of the chronicle CAN be told from stored figures: for each section, in how many matches of the sample it has
at least one line, and which omission codes explain the rest (no document, small sample, no league reference, no series, few rivals, no price).
The check of the chronicle by code (``check``) is run on every one: a chronicle that does not pass is a defect to fix, never to show.
Nothing is stored, shown to a reader or read by a decision. Exit 0 when it ran, 2 when it cannot.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any, Final

import psycopg

from fbi.chronicle import basic_chronicle as bc
from fbi.chronicle import basic_chronicle_inputs as inputs

OK, CANNOT = 0, 2
READ_ONLY: Final = "-c TimeZone=UTC -c default_transaction_read_only=on -c statement_timeout=95000"
SAMPLE_SQL: Final = """
SELECT f.id FROM core.fixtures f
 WHERE f.kickoff_at BETWEEN now() - make_interval(days => %(days)s) AND now() + make_interval(days => %(days)s)
 ORDER BY f.kickoff_at DESC, f.id DESC LIMIT %(n)s
"""


def one(conn: psycopg.Connection[Any], fixture_id: int, lang: str, at: datetime) -> dict[str, Any]:
    loaded = inputs.load(conn, fixture_id, at=at)
    if loaded is None:
        raise ValueError(f"no such fixture: {fixture_id}")
    chron = bc.build(loaded, lang)
    return {"chronicle": chron.as_json(), "hash": chron.hash(), "problems": bc.check(chron)}


def sample(conn: psycopg.Connection[Any], *, days: int, limit: int, lang: str, at: datetime) -> dict[str, Any]:
    with conn.cursor() as cur:
        cur.execute(SAMPLE_SQL, {"days": days, "n": limit})
        ids = [int(r[0]) for r in cur.fetchall()]
    told: Counter[str] = Counter()
    omissions: dict[str, Counter[str]] = {k: Counter() for k in bc.SECTIONS}
    problems: list[dict[str, Any]] = []
    for fid in ids:
        got = one(conn, fid, lang, at)
        for s in got["chronicle"]["sections"]:
            told[s["key"]] += 0 if s["empty"] else 1
            for o in s["omitted"]:
                omissions[s["key"]][o["code"]] += 1
        if got["problems"]:
            problems.append({"fixture_id": fid, "problems": got["problems"]})
    return {"fixtures": len(ids), "sections_told": {k: told[k] for k in bc.SECTIONS},
            "omissions": {k: dict(v.most_common()) for k, v in omissions.items()}, "failed_the_check": problems}


def render(out: dict[str, Any]) -> str:
    if "chronicle" in out:
        c = out["chronicle"]
        lines = [f"Crónica básica del partido {c['fixture_id']} ({c['version']}, hash {out['hash'][:12]})"]
        for s in c["sections"]:
            lines.append(f"\n{s['title']}")
            lines += [f"  - {x['text']}" for x in s["lines"]] or [f"  - {s['no_data']}"]
            lines += [f"    (omitido: {o['what']} → {o['code']})" for o in s["omitted"]]
        lines.append("\nControl: " + ("pasa" if not out["problems"] else "; ".join(out["problems"])))
        return "\n".join(lines)
    lines = [f"Partidos de la muestra: {out['fixtures']}", "", "Secciones con al menos una línea:"]
    lines += [f"  {k:<13} {v:>4} de {out['fixtures']}" for k, v in out["sections_told"].items()]
    lines += ["", "Por qué faltan (código: veces):"]
    lines += [f"  {k}: " + ", ".join(f"{c}={n}" for c, n in v.items()) for k, v in out["omissions"].items() if v]
    lines += ["", f"No pasan el control: {len(out['failed_the_check'])}"]
    lines += [f"  partido {p['fixture_id']}: {'; '.join(p['problems'])}" for p in out["failed_the_check"]]
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    ap.add_argument("--fixture", type=int, default=None, help="core.fixtures.id: that match's chronicle")
    ap.add_argument("--sample", type=int, default=None, help="the chronicles of the N matches nearest today")
    ap.add_argument("--days", type=int, default=3)
    ap.add_argument("--lang", default="es", choices=bc.LANGS)
    ap.add_argument("--json", action="store_true", dest="as_json")
    ap.add_argument("--dsn", default=None)
    args = ap.parse_args(argv)
    try:
        if (args.fixture is None) == (args.sample is None):
            raise ValueError("give one of --fixture or --sample")
        if args.sample is not None and not 1 <= args.sample <= 200:
            raise ValueError("--sample is between 1 and 200")
        if not 1 <= args.days <= 30:
            raise ValueError("--days is between 1 and 30")
        if args.dsn:
            dsn = args.dsn
        else:
            from fbi.core.config import settings

            dsn = settings.database.psycopg_url
        at = datetime.now(UTC)
        with psycopg.connect(dsn, options=READ_ONLY) as conn:
            out = (one(conn, args.fixture, args.lang, at) if args.fixture is not None
                   else sample(conn, days=args.days, limit=args.sample, lang=args.lang, at=at))
    except (psycopg.Error, ValueError) as exc:
        sys.stderr.write(f"cannot run: {type(exc).__name__}: {exc}\n")
        return CANNOT
    sys.stdout.write((json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True, default=str) if args.as_json else render(out)) + "\n")
    return OK


if __name__ == "__main__":
    sys.exit(main())
