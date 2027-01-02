"""IA-405, IA-722: the picks with the unit each was given with (``stake-v2``), beside one fixed unit for each - for the owner. Reading only.

    python -m scripts.ia_owner_stakes            # the report as the owner's chat gets it, printed here (writes nothing, sends nothing)

The same text the worker's ``owner_stakes_weekly`` sends to the owner's Telegram (``fbi.ops.owner_stakes``). Exit status: 0.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Final

import psycopg

from fbi.core.config import settings
from fbi.ops import owner_stakes

READ_ONLY: Final = "-c TimeZone=UTC -c default_transaction_read_only=on -c statement_timeout=120000"


def main(argv: Sequence[str] | None = None) -> int:
    at = datetime.now(UTC)
    with psycopg.connect(settings.database.psycopg_url, options=READ_ONLY) as conn:
        lines = owner_stakes.load(conn, until=at.astimezone(owner_stakes.TZ).date())
    title, text, _ = owner_stakes.report(lines, at=at)
    sys.stdout.write(f"{title}\n\n{text}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
