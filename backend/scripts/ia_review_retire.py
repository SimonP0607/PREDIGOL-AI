"""The AD-D11 comparison of the conditioned retirement of ``review-v2`` (IA-398), from the command line. READ ONLY.

    python -m scripts.ia_review_retire          # the protocol's reading now: the sample while the window is open, the verdict once closed

The window and the population are the signed protocol's (``fbi.ai.review_retirement_readers``): the four weeks after the owner's signature
of AD-D11. While the window is open it prints how many pairs and days there are and no verdict; after it closes, the comparison
(``fbi.ai.review_retirement.compare``): the paired difference against the close, its 95 % interval by whole Bogotá days, and NO_INFERIOR,
INFERIOR or INSUFICIENTE. A verdict switches nothing: each step of ``FBI_REVIEW_V2`` is the owner's, signed.

Exit status: 0 read (whatever the verdict); 1 no signature of AD-D11 in force; 2 the database could not be read.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Final

import psycopg

from fbi.ai import review_retirement_readers as readers

OK, NO, CANNOT = 0, 1, 2
READ_ONLY: Final = "-c default_transaction_read_only=on -c TimeZone=UTC -c statement_timeout=120000"


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="ia_review_retire", description=(__doc__ or "").split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dsn", help="the database (default: the worker's own)")
    return ap


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    from fbi.core.config import settings as platform

    try:
        with psycopg.connect(args.dsn or platform.database.psycopg_url, options=READ_ONLY) as conn:
            doc = readers.report(conn, at=datetime.now(UTC))
            conn.rollback()
    except psycopg.Error as exc:
        sys.stderr.write(f"database: {type(exc).__name__}\n")
        return CANNOT
    sys.stdout.write(json.dumps(doc, indent=1, default=str, ensure_ascii=False) + "\n")
    return NO if doc["status"] == "sin_firma" else OK


if __name__ == "__main__":
    raise SystemExit(main())
