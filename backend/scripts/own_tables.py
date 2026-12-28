"""The seasons in play whose table at the provider is not the season's (IA-618: which cases, in ``fbi.ingestion.own_table``), and the one to read.

    python -m scripts.own_tables                    # which ones, and what would be written (read-only)
    python -m scripts.own_tables --league 380       # only that one, row by row
    python -m scripts.own_tables --apply            # writes them now, without waiting for the next time their table is asked for

The worker does the same every time it asks for a table (``fbi.ingestion.own_table``). 0 provider requests.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence

import psycopg
from psycopg.rows import dict_row

from fbi.core.clock import now
from fbi.core.config import settings
from fbi.ingestion import own_table


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="own_tables", description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--league", type=int, help="the provider's id of one league")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args(argv)
    with psycopg.connect(settings.database.psycopg_url) as conn:
        conn.read_only = not args.apply
        with conn.cursor(row_factory=dict_row) as cur:
            seasons = [r for r in cur.execute(own_table.SEASONS_SQL).fetchall() if args.league in (None, int(r["league"]))]
        for s in seasons:
            league, season = int(s["league"]), int(s["season"])
            found, told = own_table.read(conn, int(s["id"]), league=league, season=season)
            if found is None:
                continue
            written = args.apply and own_table.complete(conn, int(s["id"]), league=league, season=season, at=now()) is not None
            print(json.dumps({"league": league, "season": season, "name": f"{s['name']} · {s['country']}", "why": list(found.why), "rows": len(found.rows),
                              "ours": list(found.ours), "already_told": told, "written": written}, ensure_ascii=False))
            if args.league is not None:
                for r in found.rows:
                    print("  ", *(r[k] for k in own_table.NUMBERS), r["provider_team_id"])
        conn.commit()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
