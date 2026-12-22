"""The tables of a competition season computed from its rules file (BE-075, plan PM, PM-09-01), from the command line.

    python -m scripts.competition_tables show --league 239 --season 2026 [--cup-winner "Copa BetPlay DIMAYOR 2026=1138"]
    python -m scripts.competition_tables check --league 239 --season 2026     # against the provider's own tables

Both commands open the database READ-ONLY and write nothing: they read ``core.fixtures``, ``core.fixture_results`` and
``core.standings`` of the season (and of the earlier seasons an average counts), apply ``decisions/<season>.yaml`` and compute
with ``fbi.competitions.season_tables``; nothing they print reaches a reader. ``check`` compares every computed table with the
provider's table of the same clubs (the Fase I tables, the «Tabla Anual»), each on the matches the provider's counts, and the season's
calendar with the rulebook's phases - the rounds no phase covers, the pairings with other legs than it says (IA-494, the only check a cup
has) - and exits 1 on any difference. Exit 2 when it cannot run. Every rulebook of a season being played is checked the same way every
morning (``fbi.ai.competition_watch``; ``python -m scripts.ia_competition_sheets watch``).

IA-149 (PM-03-09): it also reads a version coded in shadow (``state: shadow``) and says so (``rules_state``); ``rules_for`` keeps answering
«reglamento no codificado» to every reader.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from typing import Any

import psycopg

from fbi.competitions import rules as rl
from fbi.competitions import season_tables as st
from fbi.competitions import table_check as tc
from fbi.competitions import table_read as tr

OK, NO, CANNOT = 0, 1, 2


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="competition_tables", description=(__doc__ or "").split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("show", "check"))
    ap.add_argument("--league", type=int, required=True, help="the provider's league id")
    ap.add_argument("--season", type=int, required=True, help="the provider's season key")
    ap.add_argument("--cup-winner", action="append", default=[], metavar="NAME=TEAM",
                    help="show: the winner of another competition a place names (provider team id), in place of the one its matches give")
    ap.add_argument("--json", action="store_true", dest="as_json")
    ap.add_argument("--dsn", help="the database (default: the worker's own)")
    return ap


def _connect(args: argparse.Namespace) -> psycopg.Connection[Any]:
    from fbi.core.config import settings as platform

    conn = psycopg.connect(args.dsn or platform.database.psycopg_url, options="-c TimeZone=UTC -c statement_timeout=60000")
    conn.read_only = True
    return conn


def run(args: argparse.Namespace) -> tuple[dict[str, Any], int]:
    answer = rl.rules_for(args.league, args.season, include_shadow=True)
    if not isinstance(answer, rl.Coded):
        return answer.as_json(), NO
    cups: dict[str, int] = {}
    for item in args.cup_winner:
        name, _, team = item.rpartition("=")
        if not name or not team.isdigit():
            return {"error": f"--cup-winner {item!r}: NAME=TEAM (provider team id)"}, CANNOT
        cups[name] = int(team)
    decisions = st.load_decisions(args.league)
    with _connect(args) as conn:
        matches = tr.matches(conn, args.league, tr.seasons_needed(answer.rules, args.season))
        team_names = tr.names(conn, args.league, args.season)
        cups = {**tr.cup_winners(conn, answer.rules, args.season), **cups}
        provider = tr.provider_tables(conn, args.league, args.season) if args.command == "check" else {}
    if not any(m.season == args.season for m in matches):
        return {"error": "season not in the database"}, CANNOT
    reading = st.compute(answer.rules, args.season, matches, decisions=decisions, cup_winners=cups, compositions=tc.compositions(provider))
    head = {"shadow": True, "switch": {"name": st.SWITCH, "on": st.switch_on()},
            "rules_file": answer.file.path, "rules_sha256": answer.file.sha256, "rules_state": answer.rules.state}
    if args.command == "check":
        checks = tc.check(answer.rules, args.season, matches, provider, decisions=decisions, cup_winners=cups)
        calendar = tc.calendar(answer.rules, args.season, matches)
        ok = calendar.holds and (bool(checks) or not reading.phases) and all(not c.differences and c.agrees for c in checks)
        return {**head, "comparisons": [c.as_json() for c in checks], "calendar": calendar.as_json(),
                "decisions": reading.as_json()["decisions"],
                "problems": list(reading.decisions.problems)}, OK if ok else NO
    return {**head, "names": {str(k): v for k, v in sorted(team_names.items())}, **reading.as_json()}, OK


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        result, code = run(args)
    except psycopg.Error as exc:
        result, code = {"error": f"database: {type(exc).__name__}"}, CANNOT
    except rl.RulesError as exc:
        result, code = {"error": str(exc)}, NO
    print(json.dumps(result, ensure_ascii=False, indent=None if args.as_json else 2, default=str))
    return code


if __name__ == "__main__":
    sys.exit(main())
