"""The clubs the provider has named and not described to us yet (IA-507).

WHY
---
A match names its two teams by an id and a name. The rest of a club - its country, its crest, the year it was founded, its ground, whether it is a
national side - only comes from ``/teams``, and that endpoint was read for whole seasons when the catalogue was filled (9-oct-2026) and by hand
afterwards. A club that appeared later had none of it: on 22-dec-2026 there were 174, among them a finalist of Colombia's second division, 45 clubs
of the French cup and 13 of Brazil's, drawn with their initials in the place of the crest and listed in the search with no country.

WHAT
----
``describe`` asks ``/teams`` once for each of them, the ones with a match nearest to now first, ``A_DAY`` at most. The daily catalogue refresh runs it
after its own work (``catalogue_refresh``), so a club has its data the night after its first match is listed. One request per club, once: a club that
is described says whether it is a national side, which is what was missing. One the provider answers nothing about stays as it was - unknown is
the honest answer - and is asked again the next day. A refused request stops the round: the rest wait for tomorrow.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Final

import psycopg
from psycopg.rows import tuple_row

from fbi.core.errors import ProviderError
from fbi.core.logging import get_logger
from fbi.ingestion.identity import apply_teams
from fbi.ingestion.ledger import RunCounters, RunLedger
from fbi.providers.api_football.details import iter_teams

log = get_logger(__name__)

A_DAY: Final = 300
"""The most clubs asked in one round. 174 appeared in the eleven weeks to 22-dec-2026: a guard, not a pace."""

UNKNOWN_SQL: Final = """
SELECT t.provider_team_id, t.name
  FROM core.teams t
  LEFT JOIN LATERAL (
       SELECT min(abs(extract(epoch FROM f.kickoff_at - %(at)s))) AS far FROM core.fixtures f WHERE f.home_team_id = t.id OR f.away_team_id = t.id) m
    ON true
 WHERE t.is_national IS NULL
 ORDER BY m.far NULLS LAST, t.id
 LIMIT %(limit)s
"""


async def describe(conn: psycopg.Connection[Any], provider: Any, ledger: RunLedger, run_id: int, counters: RunCounters, *, at: datetime,
                   limit: int = A_DAY) -> str:
    """Ask for the clubs nobody has described and write what the provider says of each. The answer is the ledger's note; '' with none to ask."""
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(UNKNOWN_SQL, {"at": at, "limit": limit})
        unknown = [(int(provider_id), str(name)) for provider_id, name in cur.fetchall()]
    described, silent = 0, []
    for provider_id, name in unknown:
        counters.api_calls += 1
        try:
            raw = await provider.fetch_raw("/teams", {"id": provider_id})
        except ProviderError as exc:
            counters.errors.append(f"/teams id {provider_id}: {exc}")
            break
        counters.payloads_stored += ledger.record_payloads(run_id, [raw])  # indexed before a row refers to it
        teams = [t for t in iter_teams(raw.body) if t.provider_team_id == provider_id]
        if teams:
            apply_teams(conn, teams, payload_hash=raw.payload_hash, fetched_at=ledger.indexed_at(raw.payload_hash) or raw.fetched_at)
            counters.rows_updated += len(teams)
            described += 1
        else:
            silent.append(f"{provider_id} {name}")
        conn.commit()
    if not unknown:
        return ""
    log.info("new_clubs.described", unknown=len(unknown), described=described, silent=len(silent))
    return f"{described} of {len(unknown)} clubs described" + (f"; nothing said of {', '.join(silent[:5])}" if silent else "")


__all__ = ["A_DAY", "describe"]
