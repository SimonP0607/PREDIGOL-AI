"""The database side of ``fbi.ai.match_stakes`` (IA-517): the engine's reading of a match, taken only when it was made from the season as
it stands.

A reading of ``intel.scenario_readings`` is used when its ``certified_from`` equals ``scenario_store.proofs`` of the season at the moment
asked - the rules, every match with the result known by then, the provider's points and the sanctions. A result recorded after the reading,
a match added to the calendar, a sanction: the two differ, nothing is told, and the next run of the engine (every hour) writes the reading
that will be. Reads ``intel.scenario_readings`` and what ``scenario_store.prepare`` reads; writes nothing; 0 requests.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Final

import psycopg
from psycopg.rows import tuple_row

from fbi.ai import match_stakes
from fbi.competitions import rules as rl
from fbi.competitions import scenario_store as store

READING_SQL: Final = """
SELECT r.id, r.computed_at, r.reading->>'certified_from',
       t.value->>'key', t.value->>'kind', t.value->'flags', (t.value->>'pending')::int, t.value->'provider_differences',
       t.value->'matches'->%(fixture)s, t.value->'matches_per_team',
       (SELECT jsonb_agg(x) FROM jsonb_array_elements(t.value->'teams') x WHERE (x->>'team')::bigint = ANY(%(teams)s)),
       t.value->>'group', t.value->'zones'
  FROM (SELECT id, computed_at, reading FROM intel.scenario_readings
         WHERE competition_season_id = %(cs)s AND computed_at <= %(at)s AND status = 'ok'
         ORDER BY id DESC LIMIT 1) r
 CROSS JOIN LATERAL jsonb_array_elements(r.reading->'tables') t
 WHERE t.value->'matches' ? %(fixture)s
 ORDER BY t.value->>'key'
"""
"""The tables of the season's newest reading taken by the moment that read this match one result at a time, with the two sides' rows."""


NAMES_SQL: Final = "SELECT id, name FROM core.teams WHERE id = ANY(%(ids)s)"
"""The clubs of another match a block names (``match_stakes.other_teams``)."""


def block(conn: psycopg.Connection[Any], fixture_id: int, home: int, away: int, *, league: int | None, season: int | None,
          competition_season_id: int, at: datetime) -> dict[str, Any] | None:
    """The packet's ``match_stakes`` block of a match at ``at``, or None: the competition's regulation is not coded, the season has no
    reading made from it as it stands (module), or the reading has nothing to tell of the match."""
    if league is None or season is None:
        return None
    answer = rl.rules_for(int(league), int(season), on=at.date())
    if not isinstance(answer, rl.Coded):
        return None
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(READING_SQL, {"cs": competition_season_id, "at": at, "fixture": str(fixture_id), "teams": [home, away]})
        rows = cur.fetchall()
    if not rows:
        return None
    prepared = store.prepare(conn, int(league), int(season), at=at, simulate=False, focus=())
    if prepared is None or not rows[0][2] or rows[0][2] != prepared.proofs:
        return None
    for reading, computed_at, _proofs, key, kind, flags, pending, differences, match, per_team, teams, group, zones in rows:
        if zones is None:
            continue  # a reading of before IA-518: whether the table splits is not known, and its words would be a guess
        part = match_stakes.from_table(str(key), str(kind), flags or [], int(pending or 0), differences or [], match, teams, home, away,
                                       per_team=None if per_team is None else int(per_team),
                                       by_schedule=(int(league), int(season), str(key)) in match_stakes.WHOLE_BY_SCHEDULE,
                                       group=None if group is None else str(group), zones=zones)
        if part is not None:
            names: dict[str, str] = {}
            ids = match_stakes.other_teams(part)
            if ids:  # IA-518: the other match that decides with this one is told by its sides' names
                with conn.cursor(row_factory=tuple_row) as cur:
                    cur.execute(NAMES_SQL, {"ids": ids})
                    names = {str(i): str(n) for i, n in cur.fetchall()}
            return {"version": match_stakes.VERSION, "basis": match_stakes.BASIS, "reading": int(reading), "computed_at": computed_at.isoformat(),
                    **part, "names": names}
    return None


__all__ = ["NAMES_SQL", "READING_SQL", "block"]
