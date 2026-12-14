"""The readers' chronicle's units for the value sheet (IA-387, ``fbi.ai.value_sheet``, line ``cronica_lectores``). Reading only, and
imported only by the owner's script (``scripts/ia_value_sheet.py``): never by the cycle, the packet, the decision or any module of
Intelligence - plan UX, A11: Intelligence never reads the readers' AI (``tests/unit/test_user_layer_isolation.py`` holds it, as it holds
the cost panel's reader of the readers' ledger, ``fbi.ai.envelopes_readers``)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Final

import psycopg

READERS_SQL: Final = """
SELECT count(*) AS answers, count(*) FILTER (WHERE status = 'ok') AS accepted
  FROM ai.user_narratives
 WHERE provider IS NOT NULL AND status IN ('ok', 'rejected', 'invalid_output', 'failed')
   AND created_at >= %(since)s AND created_at < %(until)s
"""
"""Each answer the model gave to the readers' chronicle (a row with its provider, as ``fbi.narrative.job`` stores it: accepted, rejected by
the checks, an invalid answer or a failed call) and, useful, the accepted ones. Not the rows no model wrote: the repass of a shown
chronicle and one carried to a new table (``model = 'recheck'``, no provider, IA-340 and IA-353), nor the basic chronicle (written by the
code, ``template``). Every version the model writes for the readers counts (v3 today; the v4 in shadow wrote here until 5-dic-2026), as
every one of their calls is the line's cost. From 7 to 14-dic-2026: 1,194 answers, 1,116 accepted, US$ 4.51 in their rows."""


def readers_counts(conn: psycopg.Connection[Any], *, since: datetime, until: datetime) -> tuple[int, int]:
    """(answers, accepted) in ``[since, until)``. In a savepoint of its own: a statement that fails gives (0, 0), as the sheet's other
    readers do (``fbi.ai.value_sheet_readers.counts``)."""
    try:
        with conn.transaction(), conn.cursor() as cur:
            cur.execute(READERS_SQL, {"since": since, "until": until})
            row = cur.fetchone() or (0, 0)
            return int(row[0] or 0), int(row[1] or 0)
    except psycopg.Error:
        return 0, 0


__all__ = ["READERS_SQL", "readers_counts"]
