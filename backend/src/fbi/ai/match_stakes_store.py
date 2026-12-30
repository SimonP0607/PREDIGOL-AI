"""The database side of ``fbi.ai.match_stakes`` (IA-517): the engine's reading of a match, taken only when it was made from the season as
it stands.

A reading of ``intel.scenario_readings`` is used when its ``certified_from`` equals ``scenario_store.proofs`` of the season at the moment
asked - the rules, every match with the result known by then, the provider's points and the sanctions. A result recorded after the reading,
a match added to the calendar, a sanction: the two differ and nothing is told from it.

IA-639: … AND IT IS READ AGAIN. The engine steps every hour, so a match built after another result of its league went without the block -
its chronicle lost what each side plays for, and its page the table of combinations, right before the kick-off, when it is read most (UX's
point 12: «que ningún partido llegue al saque sin ``combinations``»). The cycle of the AI, and nobody else, brings a ``Budget``: with it
the season's proofs are read there and then (``scenario_store.proofs_now``: no model, no simulation) and kept like any other reading, so
the next match of the season finds them made. Without a budget (a script, a test, a read-only connection) nothing is computed or written.

Reads ``intel.scenario_readings`` and what ``scenario_store.prepare`` reads; writes only that table, and only with a budget; 0 requests.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final

import psycopg
import structlog
from psycopg.rows import tuple_row

from fbi.ai import match_stakes
from fbi.competitions import rules as rl
from fbi.competitions import scenario_store as store
from fbi.core.version import code_version

log = structlog.get_logger(__name__)

CYCLE_SECONDS: Final = 45.0
"""IA-639: the most a cycle spends on proofs (``Budget``). A season takes under a tenth of a second in its last six rounds and a few seconds
in the middle of a long one (the slowest measured on made-up seasons, a Champions League's 36 clubs with three rounds left: ten); past it
the rest of the cycle goes as it went, and the next cycle starts anew."""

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


PROOFS_KEPT: Final = 16
"""IA-639: how much of what its proofs were made from a block says (``proofs``). Two readings with the same proofs say the same of a match:
the packet is the one that was stored, whichever of them it took (``fbi.ai.packet.AGE_FIELDS``)."""

NAMES_SQL: Final = "SELECT id, name FROM core.teams WHERE id = ANY(%(ids)s)"
"""The clubs of another match a block names (``match_stakes.other_teams``)."""


@dataclass
class Budget:
    """IA-639: the seconds a cycle has left for the proofs of the seasons that moved since the engine read them, and how many it read."""

    seconds: float = CYCLE_SECONDS
    made: int = 0


def _made(conn: psycopg.Connection[Any], prepared: store.Prepared, stands: str, fixture_id: int, *, at: datetime, budget: Budget) -> bool:
    """IA-639: whether the season's proofs were read now for this match. Not when the newest reading is already the season's as it ``stands``
    (it has nothing of the match, and another would say the same), nor for a match that is in no table. It never stops a packet."""
    if store.mode() != "shadow" or budget.seconds <= 0:
        return False
    started = time.monotonic()
    try:
        with conn.transaction():
            if store.newest_proofs(conn, prepared.inputs.competition_season_id, at) == stands or not store.in_a_table(prepared, fixture_id):
                return False
            made = store.proofs_now(conn, prepared, code_version=code_version()) is not None
        budget.made += made
        return made
    except Exception as exc:
        log.warning("ai.match_stakes.proofs_failed", league=prepared.league_id, season=prepared.season, error=f"{type(exc).__name__}: {exc}"[:200])
        return False
    finally:
        budget.seconds -= time.monotonic() - started


def block(conn: psycopg.Connection[Any], fixture_id: int, home: int, away: int, *, league: int | None, season: int | None,
          competition_season_id: int, at: datetime, budget: Budget | None = None) -> dict[str, Any] | None:
    """The packet's ``match_stakes`` block of a match at ``at``, or None: the competition's regulation is not coded, the season has no
    reading made from it as it stands and there is no ``budget`` to read it now (module), or the reading has nothing to tell of the match."""
    if league is None or season is None:
        return None
    answer = rl.rules_for(int(league), int(season), on=at.date())
    if not isinstance(answer, rl.Coded):
        return None
    asked = {"cs": competition_season_id, "at": at, "fixture": str(fixture_id), "teams": [home, away]}
    with conn.cursor(row_factory=tuple_row) as cur:
        rows = cur.execute(READING_SQL, asked).fetchall()
        if not rows and budget is None:
            return None
        prepared = store.prepare_proofs(conn, int(league), int(season), at=at)
        if prepared is None:
            return None
        stands = prepared.proofs
        if budget is not None and (not rows or rows[0][2] != stands) and _made(conn, prepared, stands, fixture_id, at=at, budget=budget):
            rows = cur.execute(READING_SQL, asked).fetchall()
    if not rows or rows[0][2] != stands:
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
                    "proofs": stands[:PROOFS_KEPT], **part, "names": names}
    return None


__all__ = ["CYCLE_SECONDS", "NAMES_SQL", "PROOFS_KEPT", "READING_SQL", "Budget", "block"]
