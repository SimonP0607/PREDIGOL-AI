"""The general news of the sweep (IA-585), for the owner and for the reading by hand. See ``fbi.news.sweep``.

    python -m scripts.ia_general_news list [--hours 48] [--type coach] [--json]   # what the sweep keeps: each story with its outlets (read-only)
    python -m scripts.ia_general_news money                                       # what it has spent this month, by piece (read-only)
    python -m scripts.ia_general_news run                                         # ONE sweep now, whatever its hour (needs FBI_NEWS_SWEEP=on)
    python -m scripts.ia_general_news hold STORY_KEY --why "TEXT" [--apply]       # take ONE story read by hand from readers into the owner's queue

``list`` tells every page kept in the last hours, by story: PrediGol's headline and sentence, the kind of news, how the page states it, how much it can
weigh, the outlet, its date and its link - also of the types that are no story yet (``general.READY``), which is what a reading by hand needs. No title and
no text of a third party. A story with no headline of its own is told «no se enseña», and one in the queue or withdrawn, «retirada de la vista».

``hold`` (IA-616) is for a story whose words, read against its pages, say something else: it goes to the queue of ``/admin/news/moderation``, where the owner
puts it back or withdraws it, and no later sweep touches it. Without ``--apply`` it only says what it would do. Exit 0; 2 when it cannot run.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from fbi.news import general, sweep
from fbi.newsroom import moderation

BOGOTA = ZoneInfo("America/Bogota")
LIST_SQL = """
SELECT e.story_key, e.claim, e.source_name, e.source_url, e.published_at, e.retrieved_at, e.attributes,
       (SELECT s.level FROM news.stories s WHERE s.story_key = e.story_key ORDER BY s.version DESC LIMIT 1) AS level,
       (SELECT s.headline_es FROM news.stories s WHERE s.story_key = e.story_key ORDER BY s.version DESC LIMIT 1) AS headline,
       (SELECT s.status FROM news.stories s WHERE s.story_key = e.story_key ORDER BY s.version DESC LIMIT 1) AS status
  FROM ai.evidence e
  JOIN news.items i ON i.id = (e.attributes->>'item_id')::bigint
 WHERE i.seen_at >= %(since)s AND e.subject_type IS NULL AND e.attributes->>'scope' = 'general' AND e.story_key LIKE %(prefix)s
   AND (%(type)s::text IS NULL OR e.attributes->>'news_type' = %(type)s)
 ORDER BY e.story_key, e.id
"""


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="ia_general_news", description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("--dsn")
    sub = ap.add_subparsers(dest="command", required=True)
    ls = sub.add_parser("list", help="what the sweep keeps, by story")
    ls.add_argument("--hours", type=int, default=48)
    ls.add_argument("--type", choices=general.TYPES)
    ls.add_argument("--json", action="store_true")
    sub.add_parser("money", help="what it has spent this month")
    sub.add_parser("run", help="one sweep now")
    hold = sub.add_parser("hold", help="take one story read by hand from readers into the owner's queue")
    hold.add_argument("story_key")
    hold.add_argument("--why", required=True, help="what its words say that its pages do not")
    hold.add_argument("--apply", action="store_true")
    return ap


def _connect(dsn: str | None, *, read_only: bool) -> Any:
    import psycopg

    from fbi.core.config import settings as platform

    options = "-c default_transaction_read_only=on -c statement_timeout=95000" if read_only else "-c statement_timeout=120000"
    return psycopg.connect(dsn or platform.database.psycopg_url, options=options)


def pages(conn: Any, *, since: datetime, kind: str | None) -> list[dict[str, Any]]:
    from psycopg.rows import dict_row

    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(LIST_SQL, {"since": since, "prefix": sweep.STORY_PREFIX + "%", "type": kind})
        return [dict(r) for r in cur.fetchall()]


def when(moment: datetime | None) -> str:
    return "sin fecha" if moment is None else moment.astimezone(BOGOTA).strftime("%d-%m %H:%M")


def text_of(rows: Sequence[dict[str, Any]]) -> str:
    """The stories, one block each (pure): the headline a reader would see, or the page's own when the type is no story yet."""
    out: list[str] = []
    last = ""
    for r in rows:
        a = r["attributes"]
        if r["story_key"] != last:
            last = r["story_key"]
            shown = r["headline"] or a.get("headline")
            state = r["level"] or "sin publicar: tipo por leer"
            seen = "retirada de la vista · " if r.get("status") not in (None, "activa") else "" if r["headline"] or not r["level"] else "no se enseña · "
            out += ["", f"{shown}", f"  {seen}{a.get('news_type')} · {state} · peso {a.get('news_level')} · {a.get('country') or 'sin país'} · {last}"]
        out.append(f"  - {r['source_name']} · {when(r['published_at'])} · {a.get('stated_as')} · {r['claim']} · {r['source_url']}")
    return "\n".join(out).strip() or "Nada en esas horas."


def money(conn: Any, *, at: datetime) -> dict[str, str]:
    return {sweep.SEARCH_PIECE: str(sweep.spent(conn, sweep.VERSION, at=at)), sweep.READ_PIECE: str(sweep.spent_reading(conn, at=at))}


def hold(conn: Any, story_key: str, why: str, *, at: datetime, apply: bool) -> dict[str, Any]:
    """One story out of what readers see and into the owner's queue; only the story the reader sees today can go there."""
    story = moderation.current(conn, story_key)
    held = apply and story is not None and moderation.flag(conn, story_key, "lectura_a_mano", at=at, detail=why)
    return {"story": story_key, "held": bool(held), "status": "en_moderacion" if held else None if story is None else story.status, "dry_run": not apply}


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    at = datetime.now(UTC)
    if args.command == "run" and sweep.mode() != "on":
        print(json.dumps({"error": f"{sweep.SWITCH} is not on"}))
        return 2
    writes = args.command == "run" or (args.command == "hold" and args.apply)
    try:
        conn = _connect(args.dsn, read_only=not writes)
    except Exception as exc:  # the database is the one thing this script needs
        print(json.dumps({"error": f"database: {type(exc).__name__}"}))
        return 2
    with conn:
        if args.command == "list":
            rows = pages(conn, since=at - timedelta(hours=args.hours), kind=args.type)
            print(json.dumps(rows, ensure_ascii=False, default=str) if args.json else text_of(rows))
        elif args.command == "money":
            print(json.dumps(money(conn, at=at)))
        elif args.command == "hold":
            answer = hold(conn, args.story_key, args.why, at=at, apply=args.apply)
            print(json.dumps(answer))
            conn.commit()
            return 0 if answer["status"] in ("activa", "en_moderacion") else 2
        else:
            print(json.dumps(sweep.run(conn, at=at, force=True).as_json(), ensure_ascii=False, default=str))
            conn.commit()
    return 0


if __name__ == "__main__":
    sys.exit(main())
