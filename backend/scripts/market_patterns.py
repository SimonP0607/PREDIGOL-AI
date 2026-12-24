"""What matches whose two sides came alike went on to be, by the level of their competition (IA-535, IA-538;
``config/chronicle/market_patterns.yaml``). Read only; 0 provider requests.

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

from fbi.ai import market_form
from fbi.api.services import market_patterns as mp
from fbi.core.config import settings

SINCE = date(2024, 7, 1)
KEYS = ("every", *mp.WAYS)


def counted(rows: Sequence[Mapping[str, Any]]) -> dict[str, dict[int, dict[str, dict[str, int]]]]:
    """The rows of ``MEASURE_SQL`` as {market: {level: {every | many | few: {matches, positive}}}}, the two halves added up. A match
    of a competition with no level (too few matches of its own in the year before) is in no level. Pure."""
    out: dict[str, dict[int, dict[str, dict[str, int]]]] = {
        m: {level: {key: {"matches": 0, "positive": 0} for key in KEYS} for level in market_form.LEVELS} for m in mp.MARKETS}
    for r in rows:
        if r["level"] is None:
            continue
        market, level, way = str(r["market"]), int(r["level"]), str(r["way"])
        for key in ("every", way) if way in mp.WAYS else ("every",):
            out[market][level][key]["matches"] += int(r["matches"])
            out[market][level][key]["positive"] += int(r["yes"])
    return out


def _share(rows: Sequence[Mapping[str, Any]]) -> str:
    n, yes = sum(int(r["matches"]) for r in rows), sum(int(r["yes"]) for r in rows)
    return f"{100 * yes / n:.1f} % of {n}" if n else "no matches"


def halves(rows: Sequence[Mapping[str, Any]]) -> list[str]:
    """Each pattern at each level, in each half of the time counted, next to every match of that level: matches, and of a hundred how
    many were a yes. Pure."""
    lines = []
    for market in mp.MARKETS:
        for level in (*market_form.LEVELS, None):
            mine = [r for r in rows if r["market"] == market and r["level"] == level]
            if not mine:
                continue
            parts = []
            for way in (*mp.WAYS, None):
                both = [_share([r for r in mine if (way is None or r["way"] == way) and bool(r["later"]) is later]) for later in (False, True)]
                parts.append(f"{way or 'every'} {both[0]} and {both[1]}")
            lines.append(f"#   {market} at {'no level' if level is None else level}: " + "; ".join(parts))
    return lines


def body(found: Mapping[str, Mapping[int, Mapping[str, Mapping[str, int]]]], *, since: date, on: date) -> str:
    lines = [f"version: {mp.VERSION}", f"measured_on: {on.isoformat()}", f"since: {since.isoformat()}", f"days: {market_form.DAYS}",
             f"league_min: {market_form.MIN_MATCHES}"]
    for market in mp.MARKETS:
        lines.append(f"{market}:")
        for level in market_form.LEVELS:
            cells = ", ".join(f"{key}: {{matches: {found[market][level][key]['matches']}, positive: {found[market][level][key]['positive']}}}"
                              for key in KEYS)
            lines.append(f"  - {{level: {level}, {cells}}}")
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
                for level in market_form.LEVELS:
                    got = mp.told(market, way, level, on=today, file=file)
                    said += got is not None
                    print(f"  {market} {way} at {level}: " + ("not told" if got is None else
                                                             f"{got.of_100} of 100 over {got.matches} matches; usual {got.usual_of_100} of 100"))
        return 0 if said else 1
    since: date = args.since
    half = datetime.combine(since + (today - since) / 2, time(), tzinfo=UTC)
    with psycopg.connect(settings.database.psycopg_url, row_factory=dict_row, options="-c default_transaction_read_only=on") as conn:
        rows = conn.execute(mp.MEASURE_SQL, {
            "since": since, "until": datetime.now(UTC), "half": half, "n": mp.N, "many": mp.MANY, "few": mp.FEW,
            "days": market_form.DAYS, "league_min": market_form.MIN_MATCHES, "band": market_form.BAND,
            "lowest": market_form.LOWEST, "highest": market_form.HIGHEST}).fetchall()
    print("# each half of the time counted apart (earlier and later):")
    print("\n".join(halves(rows)))
    print(body(counted(rows), since=since, on=today))
    return 0


if __name__ == "__main__":
    sys.exit(main())
