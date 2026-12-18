"""THE COVERAGE OF THE READERS' CHRONICLE, DAY BY DAY - ``chronicle-coverage-v1`` (second audit, C-11; master plan of 10-dic-2026, front 3:
«cero partidos elegibles sin una lectura prepartido útil», measured and never rounded up).

Until now the figure was counted by hand, with a query run from a terminal. This is the same count, by code, for the matches of tracked
competitions that kicked off on a Bogotá day (not postponed, cancelled or abandoned), from stored data only:

    eligible       those matches (of a day still being played: the ones already kicked off)
    with_facts     with a packet before kick-off - the structured reading a reader is shown whatever happens to the chronicle
    told           with a chronicle accepted before kick-off that a reader could be shown (``status = ok``, not taken back by the checks)
    not_told       the rest, each under ONE cause - the first of these that applies:
        no_packet     no packet before kick-off: PrediGol had not prepared the match
        taken_back    a chronicle was accepted and the checks took it back later (IA-340), with nothing written since
        refused       tried, and every answer was refused by the checks
        invalid       tried, and no answer had the shape of a chronicle (or the call failed)
        no_story      never tried: a side with fewer than ``MIN_RESULTS`` results settled before kick-off has no story to tell -
                      the explicit state of «información insuficiente», which is never counted as a chronicle
        never_tried   never tried, with a story to tell: the job did not reach it (no pass, the day's money spent, its turn never came)
    cost_usd       what the readers' AI spent on those matches (``ai.user_usage``), and ``cost_per_told``
    worst          the competitions with most matches not told

Nothing is estimated, no model is called, nothing is written. The Admin Console's view of the readers' AI shows it
(``fbi.api.services.ai_layer.user_ai``); ``python -m fbi.api.services.chronicle_coverage [days]`` prints it. It lives beside the
reading it counts (the API's own package: the readers' job never imports it, nor does anything of PrediGol Intelligence -
``tests/unit/test_user_layer_isolation.py``).
"""

from __future__ import annotations

import sys
from datetime import date, datetime, timedelta
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row

from fbi.ai.calendar import DAY_TZ, day_bounds, local_day
from fbi.api.services.reading import BASIC_NARRATIVE_VERSION, NARRATIVE_VERSION
from fbi.api.services.story import MIN_RESULTS

VERSION: Final = "chronicle-coverage-v1"
CAUSES: Final = ("no_packet", "taken_back", "refused", "invalid", "no_story", "never_tried")
WORST: Final = 5
DAYS: Final = 7

RESULTS: Final = """
(SELECT count(*) FROM (
    SELECT 1 FROM core.fixtures g JOIN core.fixture_results r ON r.fixture_id = g.id
     WHERE (g.home_team_id = {team} OR g.away_team_id = {team}) AND g.kickoff_at < m.kickoff_at
       AND g.kickoff_at >= m.kickoff_at - interval '400 days' AND r.settled_at <= m.kickoff_at
       AND r.reg_goals_home IS NOT NULL AND r.reg_goals_away IS NOT NULL
     LIMIT %(min_results)s) q)
"""
"""A side's results settled before kick-off, counted up to the two a story needs (``fbi.api.services.story.RESULTS_SQL``'s own rule)."""

MATCHES_SQL: Final = f"""
WITH m AS (
    SELECT f.id, f.kickoff_at, f.home_team_id, f.away_team_id, c.name AS competition, coalesce(c.country, '') AS country,
           (f.kickoff_at AT TIME ZONE %(tz)s)::date AS day
      FROM core.fixtures f
      JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
      JOIN core.competitions c ON c.id = cs.competition_id
     WHERE c.is_tracked AND f.kickoff_at >= %(start)s AND f.kickoff_at < %(end)s AND f.kickoff_at <= %(at)s
       AND f.status_short NOT IN ('PST', 'CANC', 'ABD')
), spent AS (
    SELECT u.fixture_id, sum(u.cost_usd)::float8 AS cost_usd
      FROM ai.user_usage u
     WHERE u.at >= %(start)s - interval '3 days' AND u.at < %(end)s + interval '1 day' AND u.fixture_id IS NOT NULL
     GROUP BY 1
), n AS (
    SELECT m.id,
           (SELECT NOT coalesce(x.content ? 'withdrawn', false) FROM ai.user_narratives x
             WHERE x.fixture_id = m.id AND x.version = %(version)s AND x.status = 'ok' AND x.created_at <= m.kickoff_at
             ORDER BY x.created_at DESC, x.id DESC LIMIT 1) AS told,
           EXISTS (SELECT 1 FROM ai.user_narratives x WHERE x.fixture_id = m.id AND x.version = %(version)s
                    AND x.status = 'rejected' AND x.created_at <= m.kickoff_at) AS refused,
           EXISTS (SELECT 1 FROM ai.user_narratives x WHERE x.fixture_id = m.id AND x.version = %(version)s
                    AND x.status IN ('invalid_output', 'failed') AND x.created_at <= m.kickoff_at) AS invalid,
           EXISTS (SELECT 1 FROM ai.user_narratives x WHERE x.fixture_id = m.id AND x.version = %(basic)s
                    AND x.status = 'ok' AND x.created_at <= m.kickoff_at) AS basic
      FROM m
)
SELECT m.id, m.day, m.competition, m.country,
       EXISTS (SELECT 1 FROM ai.match_packets p WHERE p.fixture_id = m.id AND p.as_of <= m.kickoff_at) AS packet,
       n.told, n.refused, n.invalid, n.basic,
       CASE WHEN n.told IS NULL AND NOT n.refused AND NOT n.invalid
            THEN least({RESULTS.format(team="m.home_team_id")}, {RESULTS.format(team="m.away_team_id")}) END AS results,
       coalesce(s.cost_usd, 0) AS cost_usd
  FROM m JOIN n ON n.id = m.id LEFT JOIN spent s ON s.fixture_id = m.id
 ORDER BY m.day, m.id
"""
"""One row per match. A side's results are counted only for a match never tried (what tells «no story» from «never tried»).
``basic`` (IA-343): the match had the chronicle the code writes from its facts (``fbi.narrative.basic``) before kick-off."""


def cause(row: dict[str, Any]) -> str | None:
    """Why a match was not told, or None when it was. Pure."""
    if row["told"]:
        return None
    if not row["packet"]:
        return "no_packet"
    if row["told"] is False:
        return "taken_back"
    if row["refused"]:
        return "refused"
    if row["invalid"]:
        return "invalid"
    if row["results"] is not None and int(row["results"]) < MIN_RESULTS:
        return "no_story"
    return "never_tried"


def summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """A day's figures from its matches' rows. Pure."""
    causes = [cause(r) for r in rows]
    told = sum(1 for c in causes if c is None)
    cost = round(sum(float(r["cost_usd"] or 0) for r in rows), 4)
    by_competition: dict[str, list[int]] = {}
    for r, c in zip(rows, causes, strict=True):
        name = f"{r['competition']} ({r['country']})" if r["country"] else str(r["competition"])
        seen = by_competition.setdefault(name, [0, 0])
        seen[0] += 1
        seen[1] += 0 if c is None else 1
    worst = sorted(((name, n, missing) for name, (n, missing) in by_competition.items() if missing), key=lambda x: (-x[2], -x[1], x[0]))
    basic = sum(1 for r, c in zip(rows, causes, strict=True) if c is not None and r.get("basic"))
    return {
        "eligible": len(rows), "with_facts": sum(1 for r in rows if r["packet"]), "told": told,
        "share": round(told / len(rows), 4) if rows else None,
        "told_basic": basic, "share_with_basic": round((told + basic) / len(rows), 4) if rows else None,
        "not_told": {name: sum(1 for c in causes if c == name) for name in CAUSES},
        "cost_usd": cost, "cost_per_told": round(cost / told, 4) if told else None,
        "worst": [{"competition": name, "eligible": n, "not_told": missing} for name, n, missing in worst[:WORST]],
    }


def of_days(conn: psycopg.Connection[Any], *, at: datetime, days: int = DAYS) -> dict[str, Any]:
    """The coverage of the last ``days`` Bogotá days (today included, as far as it has been played) as it stands at ``at``, and of all
    of them together. Read-only."""
    today = local_day(at)
    first = today - timedelta(days=days - 1)
    start, _ = day_bounds(first)
    _, end = day_bounds(today)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(MATCHES_SQL, {"start": start, "end": end, "at": at, "tz": DAY_TZ.key, "version": NARRATIVE_VERSION,
                                  "basic": BASIC_NARRATIVE_VERSION, "min_results": MIN_RESULTS})
        rows = [dict(r) for r in cur.fetchall()]
    by_day: dict[date, list[dict[str, Any]]] = {first + timedelta(days=i): [] for i in range(days)}
    for r in rows:
        by_day.setdefault(r["day"], []).append(r)
    return {"version": VERSION, "at": at.isoformat(), "days": [{"day": d.isoformat(), **summary(by_day[d])} for d in sorted(by_day)],
            "total": summary(rows)}


LABELS: Final = {"no_packet": "sin preparar", "taken_back": "retirada por los controles", "refused": "rechazada por los controles",
                 "invalid": "respuesta sin forma válida", "no_story": "sin datos mínimos (información insuficiente)",
                 "never_tried": "nunca intentada"}


def line(c: dict[str, Any]) -> str:
    """A day's coverage in one Spanish line."""
    if not c.get("eligible"):
        return "ningún partido de competiciones seguidas jugado todavía"
    missing = ", ".join(f"{LABELS[name]} {n}" for name, n in c["not_told"].items() if n) or "ninguno"
    cost = "" if c["cost_per_told"] is None else f" Coste US${c['cost_usd']:.2f} (US${c['cost_per_told']:.4f} por partido con crónica)."
    basic = f" De ellos, {c['told_basic']} con la crónica básica ({c['share_with_basic']:.0%} con una u otra)." if c.get("told_basic") else ""
    return (f"{c['told']} de {c['eligible']} partidos con crónica aceptada antes del pitido ({c['share']:.0%}); con la lectura de datos "
            f"{c['with_facts']}. Sin crónica: {missing}.{basic}{cost}")


def main(argv: list[str]) -> int:
    """``python -m fbi.api.services.chronicle_coverage [days]``: the coverage of the last days, read-only."""
    from fbi.core.clock import now
    from fbi.core.config import settings

    days = int(argv[1]) if len(argv) > 1 and argv[1].isdigit() else DAYS
    with psycopg.connect(settings.database.psycopg_url, options="-c default_transaction_read_only=on") as conn:
        out = of_days(conn, at=now(), days=days)
    for d in out["days"]:
        print(f"{d['day']}: {line(d)}")
    print(f"total: {line(out['total'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

__all__ = ["CAUSES", "DAYS", "LABELS", "VERSION", "cause", "line", "of_days", "summary"]
