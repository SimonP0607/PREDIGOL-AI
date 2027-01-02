"""The parlays that are born from the readings of their matches (IA-726, ``fbi.picks.parlays``). Read only: it writes nothing and asks nobody anything.

    python -m scripts.ia_parlay_ideas dry
        what the day would be given right now with what the matches offer: its parlays, each with its twin drawn at random, and the sizes there is not enough for
    python -m scripts.ia_parlay_ideas kept [--days 3]
        the ones given, selection by selection, and how each one stands
    python -m scripts.ia_parlay_ideas progress
        how many of the ones the protocol counts there are (``SA-IA726-PARLAYS``): how many, never how they go
    python -m scripts.ia_parlay_ideas look [--second]
        the registered look, with what is told beside it; it refuses until its sample is there

The connection is READ ONLY with a 95-second statement timeout. Exit 0 when it ran, 1 when the protocol does not allow the look yet.
"""

from __future__ import annotations

import argparse
import sys
import time
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row

from fbi.core.calendar import local_day
from fbi.core.config import settings
from fbi.picks.parlays import forward, give, pair, rules, store

Conn = psycopg.Connection[Any]
OK, NOT_YET = 0, 1
READ_ONLY: Final = "-c default_transaction_read_only=on -c statement_timeout=95000 -c TimeZone=UTC"
KEPT_SQL: Final = """
SELECT g.id, g.day, g.size, g.arm, g.odds, g.p_page, g.p_houses, g.units, g.content, b.name AS house, last.status, last.profit_units, last.legs AS ended,
       (SELECT jsonb_agg(jsonb_build_object('no', l.leg_no, 'home', th.name, 'away', ta.name, 'at', f.kickoff_at, 'market', l.market_key, 'selection', l.selection, 'line', l.line, 'odds', l.odds,
               'page', l.p_page, 'houses', l.p_houses, 'idea', l.idea) ORDER BY l.leg_no)
          FROM intel.given_parlay_legs l JOIN core.fixtures f ON f.id = l.fixture_id JOIN core.teams th ON th.id = f.home_team_id JOIN core.teams ta ON ta.id = f.away_team_id
         WHERE l.parlay_id = g.id) AS selections
  FROM intel.given_parlays g JOIN market.bookmakers b ON b.id = g.bookmaker_id
  LEFT JOIN LATERAL (SELECT x.status, x.profit_units, x.legs FROM intel.given_parlay_results x WHERE x.parlay_id = g.id ORDER BY x.settled_at DESC, x.id DESC LIMIT 1) last ON true
 WHERE g.version = %(version)s AND g.day > %(since)s ORDER BY g.day, g.arm, g.id
"""


def pct(p: float) -> str:
    return f"{100 * float(p):.1f} %" if p >= 0.1 else f"{100 * float(p):.2f} %"


def dry(conn: Conn, at: datetime) -> int:
    began = time.perf_counter()
    matches = store.read_pool(conn, after=at + rules.LEAST_NOTICE, until=at + rules.WINDOW, looked_since=at - rules.LOOKED_WITHIN)
    found, missing = give.of_a_day(matches, local_day(at), pairs_of=lambda left: pair.read(conn, left))
    names = store.names(conn, sorted({g.house for g in found}))
    print(f"{len(matches)} matches looked at, {sum(1 for m in matches if m.said())} with reasons; {time.perf_counter() - began:.1f} s; not enough for: {', '.join(missing) or 'none'}")
    for g in found:
        print(f"\n{g.size} [{g.arm}] at {g.odds} in {names.get(g.house, g.house)}: page {pct(g.page)}, houses {pct(g.houses)}, leaves {g.content['keeps']:.3f}, {g.units} u")
        for leg in g.legs:
            print(f"   {leg.fixture_id} {leg.kickoff_at:%d %H:%M} {leg.market} {leg.selection} {leg.line} at {leg.odds}: page {pct(leg.page)}, houses {pct(leg.houses)} [{leg.idea or 'no reading'}]")
    return OK


def kept(conn: Conn, at: datetime, days: int) -> int:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(KEPT_SQL, {"version": rules.VERSION, "since": local_day(at) - timedelta(days=days)})
        rows = cur.fetchall()
    for r in rows:
        print(f"\n{r['day']} {r['size']} [{r['arm']}] at {r['odds']} in {r['house']}: page {pct(r['p_page'])}, houses {pct(r['p_houses'])}, {r['units']} u; "
              f"{r['status'] or 'open'}{'' if r['profit_units'] is None else f' {r["profit_units"]:+} u'}")
        how = {int(x["no"]): str(x["status"]) for x in r["ended"] or ()}
        for s in r["selections"]:
            print(f"   {str(s['at'])[5:16]} {s['home']} - {s['away']}: {s['market']} {s['selection']} {s['line']} at {s['odds']}, page {pct(s['page'])}, houses {pct(s['houses'])} "
                  f"[{s['idea'] or 'no reading'}] {how.get(int(s['no']), 'pending')}")
    print(f"\n{len(rows)} parlays in {days} days")
    return OK


def _there(conn: Conn, at: datetime) -> list[forward.Ended]:
    """The ones of the days that are over whole."""
    until = forward.waiting(conn) or local_day(at)
    return [r for r in forward.read(conn) if r.day < min(until, local_day(at))]


def progress(conn: Conn, at: datetime) -> int:
    there = forward.counted(_there(conn, at))
    print(f"{forward.PROTOCOL}: {len(there)} of {forward.ASKED[0]} parlays in {len({r.day for r in there})} of {forward.DAYS} days")
    return OK


def look(conn: Conn, at: datetime, *, second: bool) -> int:
    rows = _there(conn, at)
    found = forward.judge(rows, widened=second)
    if found["verdict"] == "sin_muestra":
        progress(conn, at)
        return NOT_YET
    print(found)
    print("beside it, and it decides nothing:")
    for size, how in forward.by_size(rows).items():
        print(f"   {size}: {how}")
    for arm, sides in forward.chosen_against_drawn(rows).items():
        print(f"   {arm}: {sides}")
    return OK


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ia_parlay_ideas", description=(__doc__ or "").split("\n")[0])
    sub = parser.add_subparsers(dest="what", required=True)
    sub.add_parser("dry")
    sub.add_parser("kept").add_argument("--days", type=int, default=3)
    sub.add_parser("progress")
    sub.add_parser("look").add_argument("--second", action="store_true")
    args = parser.parse_args(argv)
    at = datetime.now(UTC)
    with psycopg.connect(settings.database.psycopg_url, options=READ_ONLY, autocommit=True) as conn:
        if args.what == "dry":
            return dry(conn, at)
        if args.what == "kept":
            return kept(conn, at, args.days)
        return progress(conn, at) if args.what == "progress" else look(conn, at, second=args.second)


if __name__ == "__main__":
    sys.exit(main())
