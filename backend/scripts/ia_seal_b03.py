"""AD-B03 v2 (IA-403): the stable seal judged on the figure a reader sees in the days before a match. Reading only.

    python -m scripts.ia_seal_b03                       # the measurement now, as JSON (verdict per market); writes nothing
    python -m scripts.ia_seal_b03 --out /tmp/b03.json   # the same, also saved to a file

The protocol is ``fbi.research.protocol.B03_V2`` and the measurement ``fbi.research.seal_b03``. The connection is read-only. A verdict
turns nothing on: PASA lets the owner sign (AD-K07) that a reader sees the seal's figure of that market.

Exit status: 0 measured, 2 usage error.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

import psycopg

from fbi.core.config import settings
from fbi.intel import day_priority
from fbi.research import seal_b03

READ_ONLY: Final = "-c TimeZone=UTC -c default_transaction_read_only=on -c statement_timeout=600000"


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="ia_seal_b03", description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--out", help="also write the report here")
    args = ap.parse_args(argv)
    at = datetime.now(UTC).replace(microsecond=0)
    with psycopg.connect(settings.database.psycopg_url, options=READ_ONLY) as conn:
        rows = seal_b03.read(conn, until=at)
    priority = {league for group in (1, 2, 3) for league in day_priority.GROUPS[group]}
    out = seal_b03.report(rows, measured_at=at, priority=priority)
    text = json.dumps(out, ensure_ascii=False, indent=1, default=str)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    sys.stdout.write(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
