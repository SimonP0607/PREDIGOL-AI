"""What matches whose two sides came alike went on to be (IA-535, ``config/chronicle/market_patterns.yaml``). Read only; 0 provider requests.

    python -m scripts.market_patterns measure                    # counts it again and prints the file's body, with each half apart
    python -m scripts.market_patterns measure --since 2024-07-01
    python -m scripts.market_patterns check                      # the file as the chronicle reads it today: exits 1 when it tells nothing

``measure`` writes nothing: a person reads the two halves - a pattern that holds in one and not in the other is not one - and pastes the
body into the file. The chronicle tells a count for ``fbi.api.services.market_patterns.MAX_AGE_DAYS`` days; ``check`` says how many are left.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime, time
from typing import Any

import psycopg
from psycopg.rows import dict_row

from fbi.api.services import market_patterns as mp
from fbi.core.config import settings

SINCE = date(2024, 7, 1)


def counted(rows: Sequence[Mapping[str, Any]]) -> dict[str, dict[str, dict[str, int]]]:
    """The rows of ``MEASURE_SQL`` as {market: {every | many | few: {matches, yes}}}, the two halves added up. Pure."""
    out: dict[str, dict[str, dict[str, int]]] = {m: {w: {"matches": 0, "positive": 0} for w in ("every", *mp.WAYS)} for m in mp.MARKETS}
    for r in rows:
        market, way = str(r["market"]), str(r["way"])
        for key in ("every", way) if way in mp.WAYS else ("every",):
            out[market][key]["matches"] += int(r["matches"])
            out[market][key]["positive"] += int(r["yes"])
    return out


def halves(rows: Sequence[Mapping[str, Any]]) -> list[str]:
    """Each pattern in each half of the time counted: matches, and of a hundred how many were a yes. Pure."""
    lines = []
    for market in mp.MARKETS:
        for way in ("many", "few", "rest"):
            parts = []
            for later in (False, True):
                mine = [r for r in rows if r["market"] == market and r["way"] == way and bool(r["later"]) is later]
                n, yes = sum(int(r["matches"]) for r in mine), sum(int(r["yes"]) for r in mine)
                parts.append(f"{'later' if later else 'earlier'} half {n} matches, {100 * yes / n:.1f} % yes" if n else "no matches")
            lines.append(f"# {market} {way}: " + "; ".join(parts))
    return lines


def body(found: Mapping[str, Mapping[str, Mapping[str, int]]], *, since: date, on: date) -> str:
    lines = [f"version: {mp.VERSION}", f"measured_on: {on.isoformat()}", f"since: {since.isoformat()}"]
    for market in mp.MARKETS:
        lines.append(f"{market}:")
        for key in ("every", *mp.WAYS):
            lines.append(f"  {key}: {{matches: {found[market][key]['matches']}, positive: {found[market][key]['positive']}}}")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m scripts.market_patterns", description=(__doc__ or "").split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    measure = sub.add_parser("measure")
    measure.add_argument("--since", type=date.fromisoformat, default=SINCE)
    sub.add_parser("check")
    args = ap.parse_args(argv)
    today = datetime.now(UTC).date()
    if args.cmd == "check":
        try:
            file = mp.load()
        except (OSError, ValueError) as exc:
            print(f"the file does not load: {type(exc).__name__}: {exc}"[:300])
            return 1
        left = mp.MAX_AGE_DAYS - (today - file.measured_on).days
        print(f"measured on {file.measured_on}, since {file.since}: told for {left} more days")
        said = 0
        for market in mp.MARKETS:
            for way in mp.WAYS:
                got = mp.told(market, way, on=today, file=file)
                said += got is not None
                print(f"  {market} {way}: " + ("not told" if got is None else
                                              f"{got.of_100} of 100 over {got.matches} matches; usual {got.usual_of_100} of 100"))
        return 0 if said else 1
    since: date = args.since
    half = datetime.combine(since + (today - since) / 2, time(), tzinfo=UTC)
    with psycopg.connect(settings.database.psycopg_url, row_factory=dict_row, options="-c default_transaction_read_only=on") as conn:
        rows = conn.execute(mp.MEASURE_SQL, {"since": since, "until": datetime.now(UTC), "half": half, "n": mp.N, "many": mp.MANY,
                                             "few": mp.FEW}).fetchall()
    print("\n".join(halves(rows)))
    print(body(counted(rows), since=since, on=today))
    return 0


if __name__ == "__main__":
    sys.exit(main())
