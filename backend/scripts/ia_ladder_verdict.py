"""RP-2.2: the verdict of ``LAD-P1`` over the shadow of the ladder (``intel.ladder_shadow``) and the settled results. Read-only.

    python -m scripts.ia_ladder_verdict [--json] [--since 2026-11-27]

It reads the photographs the shadow took before each match, the regulation score and the score of each half of the matches that are over, and prints the criterion for
the two readings (``pooled`` decides, ``half`` is reported). With fewer than 30 days or 5.000 settled figures the verdict is ``pendiente`` and says how far it is: it never
judges early, and it changes nothing. Exit 0 when it ran, 2 when it cannot.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row

from fbi.forecasting import ladder_eval, ladder_verdict

OK, CANNOT = 0, 2
READ_ONLY: Final = "-c default_transaction_read_only=on -c statement_timeout=95000 -c TimeZone=UTC"
GOALS_SQL: Final = """
SELECT o.fixture_id, o.goals_ft_home AS home, o.goals_ft_away AS away, o.goals_1h_home AS h1_home, o.goals_1h_away AS h1_away,
       o.goals_2h_home AS h2_home, o.goals_2h_away AS h2_away
  FROM market.fixture_outcomes o
  JOIN intel.ladder_shadow_matches m ON m.fixture_id = o.fixture_id
 WHERE NOT o.extra_time AND o.goals_ft_home IS NOT NULL AND o.goals_ft_away IS NOT NULL AND m.kickoff_at >= %(since)s
"""
SHADOW_SQL: Final = """
SELECT fixture_id, market, selection, line, kickoff_at, win, push, half_win, half_push, half_kind, pooled_win, pooled_push, pooled_kind
  FROM intel.ladder_shadow WHERE kickoff_at >= %(since)s
"""
MATCH_SQL: Final = """
SELECT fixture_id, stored_violations, half_violations, pooled_violations FROM intel.ladder_shadow_matches WHERE kickoff_at >= %(since)s
"""


def render(r: dict[str, Any]) -> str:
    lines = [f"Escalera de líneas · {r['protocol']} ({r['version']}) · desde {r['since']} · {r['matches']} partidos liquidados · veredicto: {r['verdict'].upper()}"]
    for name, v in r["variants"].items():
        mark = " (decide)" if v["decides"] else ""
        diff = "—" if v["difference"] is None else f"{v['difference']:+.5f} [{v['low']:+.5f}, {v['high']:+.5f}]"
        share = "—" if v["publishable_share"] is None else f"{v['publishable_share'] * 100:.0f} % de {v['refused_matches']}"
        lines.append(f"  {name}{mark}: {v['verdict']} · {v['figures']} cifras en {v['days']} días · diferencia {diff} nats · rechazados que quedan publicables {share}")
        lines.append(f"    {v['why']}")
        for m, s in v["by_market"].items():
            lines.append(f"    {m}: {int(s['figures'])} cifras, diferencia media {s['mean_difference']:+.5f}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--since", default=ladder_eval.FROZEN_ON.isoformat())
    ap.add_argument("--json", action="store_true", dest="as_json")
    ap.add_argument("--dsn", default=None)
    args = ap.parse_args(argv)
    try:
        since = date.fromisoformat(args.since)
        if args.dsn:
            dsn = args.dsn
        else:
            from fbi.core.config import settings

            dsn = settings.database.psycopg_url
        with psycopg.connect(dsn, options=READ_ONLY) as conn, conn.cursor(row_factory=dict_row) as cur:
            params = {"since": since}
            goals = {int(r["fixture_id"]): {k: v for k, v in r.items() if k != "fixture_id"} for r in cur.execute(GOALS_SQL, params).fetchall()}
            shadow = cur.execute(SHADOW_SQL, params).fetchall()
            matches = cur.execute(MATCH_SQL, params).fetchall()
        out = ladder_verdict.verdict(shadow, matches, goals, since=since)
    except (psycopg.Error, ValueError) as exc:
        sys.stderr.write(f"cannot run: {type(exc).__name__}: {exc}\n")
        return CANNOT
    sys.stdout.write(json.dumps(out, ensure_ascii=False, indent=1, default=str, sort_keys=True) + "\n" if args.as_json else render(out))
    return OK


if __name__ == "__main__":
    sys.exit(main())
