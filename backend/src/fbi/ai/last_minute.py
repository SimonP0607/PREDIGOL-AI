"""The packet of a match about to start follows who plays it (IA-650).

WHY. A match's packet - what its chronicle and its analysis are written from - is built again every hour, and the cycle that builds it leaves out the matches
that start within ten minutes. The official squads reach PrediGol at a median of 19 minutes before kick-off (167 matches of 25 to 30 Dec 2026; the provider has
them 24 minutes before): 137 of those 167 matches had no packet built after them, so the chronicle a reader opened at the hour of the match, and the one the
match kept from then on, had been written without knowing who played. In 35 of 171 it still told as out or in doubt somebody the squad had decided about, with
the line-ups on the next tab.

WHAT. Before the chronicle's job looks at its matches (every ten minutes), the packet of each match of the next ``NEAR`` hours is built again when something of who
plays it came in after it: an official squad, or a change of the provider's list of absences. The same builder with the same options as the cycle's
(``fbi.ai.cycle._free``), so the only thing that changes is when. Database only: no model, no search. The job then finds the new story and writes it in the same
run - first of all its matches (``fbi.narrative.job.priority``) and without waiting the two hours between two chronicles of a match.

It never stops who called it: a match that fails is counted, told and left to the next cycle."""

from __future__ import annotations

import time
from collections import Counter
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any, Final

import psycopg
import structlog
from psycopg.rows import tuple_row

from fbi.ai import gates, match_stakes_store, source_record
from fbi.ai.collectors import collect_provider
from fbi.ai.config import AiSettings
from fbi.ai.packet import PacketBuilder, last_built, store_packet

log = structlog.get_logger(__name__)

NEAR: Final = timedelta(hours=3)
"""How close a match has to be: before that, an hour is soon enough."""
SECONDS: Final = 90.0
"""What one run may take: a packet takes two or three seconds, and forty matches of a Saturday have their squads at the same minute. The rest goes in the next."""

BEHIND_SQL: Final = """
SELECT f.id, k.as_of, greatest(squad.seen, listed.seen) AS entered
  FROM core.fixtures f
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
  CROSS JOIN LATERAL (SELECT p.as_of FROM ai.match_packets p WHERE p.fixture_id = f.id ORDER BY p.as_of DESC, p.id DESC LIMIT 1) k
  CROSS JOIN LATERAL (SELECT max(coalesce(l.first_seen_at, l.fetched_at)) AS seen FROM core.fixture_lineups l WHERE l.fixture_id = f.id) squad
  CROSS JOIN LATERAL (SELECT max(o.observed_at) AS seen FROM core.player_availability_obs o WHERE o.fixture_id = f.id AND o.observed_at <= %(at)s) listed
 WHERE c.is_tracked AND f.status_group = 'scheduled' AND f.kickoff_at > %(at)s AND f.kickoff_at <= %(until)s
   AND greatest(squad.seen, listed.seen) > k.as_of AND greatest(squad.seen, listed.seen) <= %(at)s
 ORDER BY f.kickoff_at, f.id
"""
"""The matches about to start whose newest packet is from before what is known of who plays, the nearest first."""


def follow(conn: psycopg.Connection[Any], settings: AiSettings, *, at: datetime, clock: Callable[[], float] = time.monotonic, seconds: float = SECONDS) -> Counter[str]:
    """Build the packets that fell behind. How many were built, how many failed and how many are left for the next run."""
    counts: Counter[str] = Counter()
    began = clock()
    try:
        with conn.transaction(), conn.cursor(row_factory=tuple_row) as cur:
            cur.execute(BEHIND_SQL, {"at": at, "until": at + NEAR})
            behind = [int(fid) for fid, as_of, entered in cur.fetchall() if (last_built(int(fid), as_of) or as_of) < entered]
        if not behind:
            return counts
        with conn.transaction():
            failing = source_record.failing(conn, at=at)
            builder = PacketBuilder(conn, typed_evidence=gates.research_mode(conn, settings) == "on", proofs=match_stakes_store.Budget())
    except psycopg.Error as exc:
        log.error("ai.last_minute.unread", error=f"{type(exc).__name__}: {exc}"[:200])
        counts["packets_behind_unread"] += 1
        return counts
    for fid in behind:
        if clock() - began > seconds:
            counts["packets_behind_left"] += 1
            continue
        try:
            with conn.transaction():
                collect_provider(conn, fid, at=at, failing=failing)
                packet = builder.build(fid, at=at)
                if packet is not None:
                    store_packet(conn, packet, built_at=at)
                    counts["packets_brought_up"] += 1
        except Exception as exc:  # one match must never stop the others, nor the chronicles
            counts["packets_behind_failed"] += 1
            log.error("ai.last_minute.failed", fixture_id=fid, error=f"{type(exc).__name__}: {exc}"[:200])
    return counts
