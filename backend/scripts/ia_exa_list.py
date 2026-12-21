"""The list of absences Exa writes itself, kept in shadow (IA-486), measured against what happened. Read-only: nothing is written.

    python -m scripts.ia_exa_list report [--days 7] [--json]

For each list kept of a match already played with its confirmed matchday squad: of the players it gave as out, how many were not in the
squad (true), how many started, how many were on the bench, and how many names the squad tables do not know; beside it, the same count for
the absences the extractor stored of the same match from the web before kick-off (``fbi.ai.evidence.LOAD_SQL``: origin web, out). Exit 0; 2 when it cannot run.
"""

from __future__ import annotations

import argparse
import json
import sys
import unicodedata
from collections import Counter
from collections.abc import Sequence
from typing import Any

import psycopg
from psycopg.rows import dict_row

from fbi.ai import evidence, exa_list
from fbi.core.config import settings as core

OK, CANNOT = 0, 2

KEPT_SQL = """
SELECT c.payload, f.id AS fixture_id, f.kickoff_at, f.home_team_id, f.away_team_id, th.name AS home, ta.name AS away
  FROM ai.research_cache c
  JOIN core.fixtures f ON f.id = (c.payload ->> 'fixture_id')::bigint
  JOIN core.teams th ON th.id = f.home_team_id JOIN core.teams ta ON ta.id = f.away_team_id
 WHERE c.scope = %(scope)s AND c.key LIKE 'exa-list:%%' AND c.fetched_at >= now() - make_interval(days => %(days)s)
   AND f.kickoff_at < now() - interval '3 hours'
 ORDER BY f.kickoff_at, c.key
"""
SQUAD_SQL = "SELECT team_side, player_name, is_starter FROM core.fixture_lineup_players WHERE fixture_id = %(fixture)s"
MEMBERS_SQL = "SELECT team_id, player_name FROM core.squad_members WHERE team_id = ANY(%(teams)s)"
def tokens(name: str | None) -> list[str]:
    plain = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode().lower()
    return "".join(ch if ch.isalnum() else " " for ch in plain).split()


def same(a: str | None, b: str | None) -> bool:
    """Whether two names are one player's: the same last word and compatible initials («K. Mbappé» and «Kylian Mbappe»), or one name
    inside the other."""
    ta, tb = tokens(a), tokens(b)
    if not ta or not tb:
        return False
    if ta[-1] != tb[-1]:
        la, lb = {t for t in ta if len(t) > 1}, {t for t in tb if len(t) > 1}
        return min(len(la), len(lb)) >= 2 and (la <= lb or lb <= la)
    first_a, first_b = (ta[0] if len(ta) > 1 else ""), (tb[0] if len(tb) > 1 else "")
    return not first_a or not first_b or first_a[0] == first_b[0]


def score(names: Sequence[tuple[str, str]], squad: Sequence[dict[str, Any]], members: Sequence[dict[str, Any]],
          team_of: dict[str, int]) -> Counter[str]:
    """(side, player) given as out -> true | started | bench | unknown, each player once."""
    out: Counter[str] = Counter()
    seen: set[tuple[str, str]] = set()
    for side, player in names:
        last = tokens(player)[-1:] or [player]
        if (side, last[0]) in seen:
            continue
        seen.add((side, last[0]))
        mine = [p for p in squad if p["team_side"] == side and same(player, p["player_name"])]
        if any(p["is_starter"] for p in mine):
            out["started"] += 1
        elif mine:
            out["bench"] += 1
        elif any(same(player, m["player_name"]) for m in members if m["team_id"] == team_of[side]):
            out["true"] += 1
        else:
            out["unknown"] += 1
    return out


def cmd_report(args: argparse.Namespace) -> tuple[dict[str, Any], int]:
    totals: dict[str, Counter[str]] = {"exa_list": Counter(), "extractor": Counter()}
    matches: list[dict[str, Any]] = []
    with psycopg.connect(args.dsn or core.database.psycopg_url, autocommit=True,
                         options="-c default_transaction_read_only=on -c statement_timeout=120000") as conn, \
            conn.cursor(row_factory=dict_row) as cur:
        cur.execute(KEPT_SQL, {"scope": exa_list.SCOPE, "days": max(args.days, 1)})
        kept = [dict(r) for r in cur.fetchall()]
        for k in kept:
            cur.execute(SQUAD_SQL, {"fixture": k["fixture_id"]})
            squad = [dict(r) for r in cur.fetchall()]
            if len({p["team_side"] for p in squad if not p["is_starter"]}) < 2:
                continue  # no confirmed squad with its bench on both sides: nothing to measure against
            team_of = {"home": int(k["home_team_id"]), "away": int(k["away_team_id"])}
            cur.execute(MEMBERS_SQL, {"teams": list(team_of.values())})
            members = [dict(r) for r in cur.fetchall()]
            cur.execute(evidence.LOAD_SQL, {"fixture": k["fixture_id"], "at": k["kickoff_at"]})  # v1's own reading of the match
            side_of = {v: s for s, v in team_of.items()}
            web = [(side_of[int(r["team_id"])], str(r["attributes"]["player_name"])) for r in cur.fetchall()
                   if r["origin"] == "web" and str(r["story_key"] or "").endswith(":out") and r["team_id"] in side_of
                   and isinstance(r["attributes"], dict) and r["attributes"].get("player_name")]
            items = [x for x in (k["payload"].get("items") or []) if isinstance(x, dict) and x.get("status") == "out"]
            listed = score([(str(x["side"]), str(x["player"])) for x in items], squad, members, team_of)
            read = score(web, squad, members, team_of)
            totals["exa_list"].update(listed)
            totals["extractor"].update(read)
            matches.append({"fixture_id": k["fixture_id"], "match": f"{k['home']} - {k['away']}", "bucket": k["payload"].get("bucket"),
                            "exa_list": dict(listed), "extractor": dict(read),
                            "with_source": sum(bool(x.get("sources")) for x in items), "items": len(items)})
    return {"version": exa_list.VERSION, "lists_kept": len(kept), "matches_measured": len(matches),
            "totals": {name: dict(c) for name, c in totals.items()}, "matches": matches}, OK


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="ia_exa_list", description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("command", choices=("report",))
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--json", action="store_true", dest="as_json")
    ap.add_argument("--dsn")
    args = ap.parse_args(argv)
    try:
        out, code = cmd_report(args)
    except psycopg.Error as exc:
        print(json.dumps({"error": f"database: {type(exc).__name__}"}), file=sys.stderr)
        return CANNOT
    print(json.dumps(out, ensure_ascii=False, indent=None if args.as_json else 2))
    return code


if __name__ == "__main__":
    sys.exit(main())
