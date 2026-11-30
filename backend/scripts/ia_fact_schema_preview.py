"""RP-4.1: what the provider's facts would be like under ``context-fact-v1`` if ``FBI_CONTEXT_FACT_SCHEMA`` were ``on``. Read-only: it writes nothing.

    python -m scripts.ia_fact_schema_preview [--hours-back 24] [--hours-ahead 48] [--json]
    python -m scripts.ia_fact_schema_preview --web [--days 7] [--json]

For every match with a line-up or an availability answer in the window it runs the SAME code the collector runs (``fbi.ai.collectors.collect_provider``) with the
switch on in this process and the writing of evidence replaced by a recorder, so the connection is read-only and nothing is stored. It counts how each fact would
have been written (``new_story``, ``same_story``, ``old_story``, ``incomplete``) and, for the incomplete ones, which of the seven attributes were missing. Exit 0 when it ran, 2 when it cannot.

``--web`` (IA-241): the same question for the web writer of v1 (``FBI_CONTEXT_FACT_SCHEMA_WEB``). The collector of the web cannot be run again - it would
search and call a model - so the preview walks the web facts v1 ALREADY stored in the last ``--days`` days, story by story in the order they were written,
with the writer's own rule (``fbi.ai.fact_writer.decide``): how many are complete, what the others lack, and how many would be under the schema had the
switch been on from the start of the window, and since ever. It reads which attributes each row has, never its words.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter
from datetime import UTC, datetime, timedelta
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row

from fbi.ai import collectors, fact_writer, factor_counts, factor_schema, value_sheet_readers
from fbi.ai.prompts import EXTRACT_VERSION

OK, CANNOT = 0, 2
READ_ONLY: Final = "-c default_transaction_read_only=on -c statement_timeout=95000 -c TimeZone=UTC"
FIXTURES_SQL: Final = """
SELECT f.id FROM core.fixtures f
 WHERE f.kickoff_at >= %(since)s AND f.kickoff_at < %(until)s
   AND (EXISTS (SELECT 1 FROM core.fixture_lineups l WHERE l.fixture_id = f.id)
        OR EXISTS (SELECT 1 FROM core.player_availability_obs o WHERE o.fixture_id = f.id))
 ORDER BY f.kickoff_at
"""


def preview(conn: psycopg.Connection[Any], fixtures: list[int], *, at: datetime) -> dict[str, Any]:
    """How the facts of ``fixtures`` would be written with the schema on, as of ``at``. Nothing is stored."""
    outcomes: Counter[str] = Counter()
    by_kind: Counter[str] = Counter()
    missing: Counter[str] = Counter()
    examples: dict[str, str] = {}
    real_apply, real_store, real_refresh = fact_writer.apply, collectors.__dict__["store"], collectors.__dict__["refresh_statuses"]

    def apply(c: psycopg.Connection[Any], item: Any, **kw: Any) -> tuple[Any, str]:
        kept, how = real_apply(c, item, **kw)
        by_kind[f"{item.kind}:{how}"] += 1
        if how == "incomplete":
            from dataclasses import replace

            candidate = replace(item, fact_schema=factor_schema.VERSION, side=kw["side"], fresh_until=kw["fresh_until"],
                                published_at=item.published_at if item.published_at is not None else item.retrieved_at)
            for m in factor_schema.missing(candidate.fact_view()):
                missing[f"{item.kind}:{m}"] += 1
            examples.setdefault(item.kind, item.story_key)
        return kept, how

    def store(*_a: Any, **_k: Any) -> tuple[int, bool]:
        return 0, False

    def refresh_statuses(*_a: Any, **_k: Any) -> dict[str, int]:
        return {}  # re-deciding the statuses writes them: the preview does not

    previous = os.environ.get(fact_writer.SWITCH)
    os.environ[fact_writer.SWITCH] = "on"
    fact_writer.apply = apply  # type: ignore[assignment]
    collectors.__dict__["store"] = store
    collectors.__dict__["refresh_statuses"] = refresh_statuses
    try:
        for fid in fixtures:
            got = collectors.collect_provider(conn, fid, at=at)
            outcomes.update(got.fact_schema)
    finally:
        fact_writer.apply = real_apply
        collectors.__dict__["store"] = real_store
        collectors.__dict__["refresh_statuses"] = real_refresh
        if previous is None:
            os.environ.pop(fact_writer.SWITCH, None)
        else:
            os.environ[fact_writer.SWITCH] = previous
    total = sum(outcomes.values())
    return {"version": "fact-schema-preview-v1", "at": at.isoformat(), "matches": len(fixtures), "facts": total, "outcomes": dict(outcomes),
            "by_kind": dict(sorted(by_kind.items())), "missing": dict(sorted(missing.items())), "example_incomplete_stories": examples}


def web(conn: psycopg.Connection[Any], *, at: datetime, days: int) -> dict[str, Any]:
    """The preview of the web writer of v1 over the stories of the ``days`` days that end at ``at``. Nothing is stored."""
    if days <= 0:
        raise ValueError("--days is a number of days greater than zero")
    since = at - timedelta(days=days)
    doc = factor_counts.web_preview(value_sheet_readers.web_story_rows(conn, since=since, until=at), extractor=EXTRACT_VERSION)
    return doc | {"since": since.isoformat(), "until": at.isoformat(), "days": days}


def render_web(doc: dict[str, Any]) -> str:
    return "\n".join([*factor_counts.web_lines(doc), f"Ventana: {doc['days']} días, de {doc['since']} a {doc['until']}"]) + "\n"


def render(r: dict[str, Any]) -> str:
    out = [f"Hechos del proveedor bajo context-fact-v1 (simulación, no se escribe nada) · {r['matches']} partidos · {r['facts']} hechos · a {r['at']}"]
    for k, n in sorted(r["outcomes"].items()):
        out.append(f"  {k}: {n} ({n / r['facts'] * 100:.0f} %)" if r["facts"] else f"  {k}: {n}")
    for k, n in r["by_kind"].items():
        out.append(f"    {k}: {n}")
    if r["missing"]:
        out.append("  Atributos que faltan en los incompletos: " + ", ".join(f"{k} ({n})" for k, n in r["missing"].items()))
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--hours-back", type=int, default=24)
    ap.add_argument("--hours-ahead", type=int, default=48)
    ap.add_argument("--web", action="store_true", help="the web writer of v1, over the web facts already stored")
    ap.add_argument("--days", type=int, default=7, help="with --web: the days of the window (default 7)")
    ap.add_argument("--json", action="store_true", dest="as_json")
    ap.add_argument("--dsn", default=None)
    args = ap.parse_args(argv)
    if args.web and args.days <= 0:
        sys.stderr.write("cannot run: --days is a number of days greater than zero\n")
        return CANNOT
    try:
        if args.dsn:
            dsn = args.dsn
        else:
            from fbi.core.config import settings

            dsn = settings.database.psycopg_url
        at = datetime.now(UTC)
        with psycopg.connect(dsn, options=READ_ONLY) as conn:
            if args.web:
                out = web(conn, at=at, days=args.days)
            else:
                with conn.cursor(row_factory=dict_row) as cur:
                    ids = [int(r["id"]) for r in cur.execute(FIXTURES_SQL, {"since": at - timedelta(hours=args.hours_back), "until": at + timedelta(hours=args.hours_ahead)}).fetchall()]
                out = preview(conn, ids, at=at)
    except (psycopg.Error, ValueError) as exc:
        sys.stderr.write(f"cannot run: {type(exc).__name__}: {exc}\n")
        return CANNOT
    if args.as_json:
        sys.stdout.write(json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    else:
        sys.stdout.write(render_web(out) if args.web else render(out))
    return OK


if __name__ == "__main__":
    sys.exit(main())
