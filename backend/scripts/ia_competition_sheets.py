"""The sheets and cards of the competitions (IA-483, IA-488; Plan Maestro 4.1 to 4.3), from the command line. Read-only: nothing is written.

    python -m scripts.ia_competition_sheets check                 # the base holds to its schema (no database)
    python -m scripts.ia_competition_sheets status [--json]       # every tracked competition: what is known of it and what is not
    python -m scripts.ia_competition_sheets show --league 239     # one sheet
    python -m scripts.ia_competition_sheets card --league 239     # one card: sheet, rules and what the provider gives of its season
    python -m scripts.ia_competition_sheets card --json           # every tracked competition's card, and the counts
    python -m scripts.ia_competition_sheets watch [--json]        # what must be read again today (the owner's morning report says it too)
    python -m scripts.ia_competition_sheets levels [--days 14]    # per day: the matches of each research level today and with the division rule

Exit 0; 1 when a check fails (an invalid base, a tracked league without a division); 2 when it cannot run.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from typing import Any

import psycopg
from psycopg.rows import dict_row

from fbi.ai import competition_watch, research_order
from fbi.ai import context as ai_context
from fbi.ai.calendar import local_day
from fbi.ai.day import universe
from fbi.competitions import card as cd
from fbi.competitions import sheet as sh
from fbi.core.config import settings as core

OK, NO, CANNOT = 0, 1, 2

TRACKED_SQL = """
SELECT c.provider_league_id, c.name, c.country, c.competition_type, c.tier, c.gender, c.age_group,
       (SELECT max(cs.season) FROM core.competition_seasons cs WHERE cs.competition_id = c.id) AS season
  FROM core.competitions c
 WHERE c.is_tracked AND c.provider_league_id IS NOT NULL
 ORDER BY c.country NULLS FIRST, c.name
"""


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="ia_competition_sheets", description=(__doc__ or "").split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("check", "status", "show", "card", "watch", "levels"))
    ap.add_argument("--league", type=int, help="show: the provider's league id")
    ap.add_argument("--days", type=int, default=14, help="levels: how many days ahead (default 14)")
    ap.add_argument("--json", action="store_true", dest="as_json")
    ap.add_argument("--dsn", help="the database (default: the worker's own)")
    return ap


def connect(dsn: str | None) -> psycopg.Connection[Any]:
    return psycopg.connect(dsn or core.database.psycopg_url, autocommit=True,
                           options="-c default_transaction_read_only=on -c statement_timeout=120000")


def sheets(conn: psycopg.Connection[Any], today: date) -> list[sh.Sheet]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(TRACKED_SQL)
        rows = [dict(r) for r in cur.fetchall()]
    return [sh.sheet_of(r, today=today, zones_reviewed=ai_context.zone_review_of) for r in rows]


def cmd_check(_args: argparse.Namespace) -> tuple[dict[str, Any], int]:
    try:
        base = sh.read()
    except sh.SheetError as exc:
        return {"valid": False, "problem": str(exc)}, NO
    return {"valid": True, "version": base.sheets.version, "competitions": len(base.sheets.competitions),
            "leagues": len(base.sheets.leagues), "sha256": base.sha256,
            "checked_on": base.sheets.checked_on.isoformat(), "review_by": base.sheets.review_by.isoformat()}, OK


def cmd_status(args: argparse.Namespace) -> tuple[dict[str, Any], int]:
    with connect(args.dsn) as conn:
        found = sheets(conn, datetime.now(UTC).date())
    cover = sh.coverage(found)
    out = {"coverage": cover, "sheets": [s.as_json() for s in found]}
    return out, NO if cover["leagues_without_division"] else OK


def cmd_show(args: argparse.Namespace) -> tuple[dict[str, Any], int]:
    if args.league is None:
        return {"error": "show needs --league"}, CANNOT
    with connect(args.dsn) as conn:
        found = [s for s in sheets(conn, datetime.now(UTC).date()) if s.league_id == args.league]
    if not found:
        return {"error": f"league {args.league} is not a tracked competition"}, NO
    return found[0].as_json(), OK


def cmd_card(args: argparse.Namespace) -> tuple[dict[str, Any], int]:
    today = datetime.now(UTC).date()
    with connect(args.dsn) as conn:
        found = competition_watch.cards(conn, today, args.league)
    if args.league is not None:
        if not found:
            return {"error": f"league {args.league} is not a tracked competition"}, NO
        return {"card": found[0].as_json(), "text": found[0].text()}, OK
    counts: dict[str, dict[str, int]] = {}
    for c in found:
        for k, v in c.data.items():
            counts.setdefault(k, {}).setdefault(v, 0)
            counts[k][v] += 1
    return {"version": cd.VERSION, "coverage": sh.coverage([c.sheet for c in found]), "data": counts,
            "cards": [c.as_json() for c in found]}, OK


def cmd_watch(args: argparse.Namespace) -> tuple[dict[str, Any], int]:
    with connect(args.dsn) as conn:
        found = competition_watch.watch_items(conn, at=datetime.now(UTC))
    if found is None:
        return {"error": "the cards cannot be read"}, CANNOT
    items = cd.by_urgency(found)
    return {"items": [{"league_id": w.league_id, "name": w.name, "country": w.country, "finding": w.finding, "detail": w.detail,
                       "next_days": w.next_days} for w in items], "text": cd.text_watch(items, limit=len(items) or 1)}, OK


def cmd_levels(args: argparse.Namespace) -> tuple[dict[str, Any], int]:
    now = datetime.now(UTC)
    days: list[dict[str, Any]] = []
    with connect(args.dsn) as conn:
        for i in range(max(args.days, 1)):
            day = local_day(now) + timedelta(days=i)
            fixtures = universe(conn, day=day, at=now)
            before = Counter(research_order.level_of(f, by_division=False) for f in fixtures)
            after = Counter(research_order.level_of(f, by_division=True) for f in fixtures)
            days.append({"day": day.isoformat(), "matches": len(fixtures),
                         "today": {lv: before.get(lv, 0) for lv in research_order.LEVELS},
                         "by_division": {lv: after.get(lv, 0) for lv in research_order.LEVELS}})
    total = {k: {lv: sum(d[k][lv] for d in days) for lv in research_order.LEVELS} for k in ("today", "by_division")}
    return {"days": days, "total": total, "switch_on": research_order.by_division_on()}, OK


COMMANDS = {"check": cmd_check, "status": cmd_status, "show": cmd_show, "card": cmd_card, "watch": cmd_watch, "levels": cmd_levels}


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        out, code = COMMANDS[args.command](args)
    except psycopg.Error as exc:
        print(json.dumps({"error": f"database: {type(exc).__name__}"}), file=sys.stderr)
        return CANNOT
    if args.command in ("card", "watch") and not args.as_json and "text" in out:
        print(out["text"])
        return code
    if args.as_json or args.command != "status":
        print(json.dumps(out, ensure_ascii=False, indent=None if args.as_json else 2))
        return code
    c = out["coverage"]
    print(f"competiciones seguidas: {c['competitions']} · ligas: {c['leagues']} · con división: {c['leagues_with_division']} · "
          f"reglamento codificado: {c['rules_coded']} · ligas con zonas revisadas: {c['leagues_zones_reviewed']}")
    for s in out["sheets"]:
        print(f"{s['league_id']:>5} {(s['country'] or '-')[:16]:16} {s['name'][:34]:34} div={s['division'] or '-'} "
              f"nivel={s['level_by_division'] or '-'} reglas={s['rules']['status'][:5]} zonas={s['zones_reviewed']} faltan={','.join(s['gaps']) or '-'}")
    return code


if __name__ == "__main__":
    sys.exit(main())
