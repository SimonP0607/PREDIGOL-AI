"""The list of derbies and clásicos (IA-531, ``config/competitions/rivalries.yaml``) against the database. Read only; 0 provider requests.

    python -m scripts.rivalries check             # the clubs' names in the file against ``core.teams``: exits 1 when one is not its id's
    python -m scripts.rivalries next --days 10    # the matches of the list in the days to come

The file is written by hand with the provider's ids; ``who`` has the names, so that a person can read it. ``check`` says that each name is the
one the database has for that id: a wrong digit would call a derby a match between two other clubs.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Mapping, Sequence
from typing import Any

import psycopg

from fbi.competitions import rivalries as rv
from fbi.core.config import settings

NAMES_SQL = "SELECT provider_team_id, name FROM core.teams WHERE provider_team_id = ANY(%s)"
NEXT_SQL = """
SELECT f.kickoff_at, th.provider_team_id, ta.provider_team_id, th.name, ta.name, c.name
  FROM core.fixtures f
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
 WHERE f.kickoff_at >= now() AND f.kickoff_at < now() + %s * interval '1 day'
   AND th.provider_team_id = ANY(%s) AND ta.provider_team_id = ANY(%s)
 ORDER BY f.kickoff_at, f.id
"""


def wrong_names(names: Mapping[int, str], listed: Sequence[rv.Rivalry]) -> list[str]:
    """The clubs of the list whose id is another club's in the database, or no club's. Pure."""
    return sorted({f"{club}: «{said}» in the file, {names.get(club) or 'no such club'} in the database" for r in listed
                   for club, said in zip(r.clubs, r.names, strict=True) if names.get(club) != said})


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m scripts.rivalries", description=(__doc__ or "").split("\n")[0])
    sub = ap.add_subparsers(dest="command", required=True)
    sub.add_parser("check")
    sub.add_parser("next").add_argument("--days", type=int, default=10)
    args = ap.parse_args(argv)
    listed = rv.rivalries_file().rivalries
    clubs = sorted({c for r in listed for c in r.clubs})
    with psycopg.connect(settings.database.psycopg_url) as conn:
        conn.read_only = True
        if args.command == "check":
            wrong = wrong_names(dict(conn.execute(NAMES_SQL, (clubs,)).fetchall()), listed)
            print(f"{len(listed)} entries, {len(clubs)} clubs: {'every name is its id' if not wrong else f'{len(wrong)} wrong'}")
            for line in wrong:
                print(f"  {line}")
            return 1 if wrong else 0
        rows: list[tuple[Any, ...]] = conn.execute(NEXT_SQL, (args.days, clubs, clubs)).fetchall()
    for at, home_id, away_id, home, away, competition in rows:
        found = rv.between(home_id, away_id)
        if found is not None:
            print(f"{at:%Y-%m-%d %H:%M} UTC  {home} - {away}  ({competition}): {found.es}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
