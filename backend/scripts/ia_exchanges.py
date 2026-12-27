"""What Kalshi, Polymarket and Smarkets bring, and whether they say more than the houses and than PrediGol (IA-603). Read only; it asks nobody anything.

    python -m scripts.ia_exchanges coverage --days 2     # the passes: matches found, placed and read, the competitions nobody mapped, the names we do not have
    python -m scripts.ia_exchanges score --days 21       # the finished matches: who was nearer to what happened

``score`` takes the last reading before the kick-off (``market.exchange_book``) and puts beside it what was known AT THAT MOMENT: the houses (the median of their
fair probabilities) and the forecast a reader saw. An exchange's probability is the middle of its ask and its bid, made to add up to one; one whose result is far from
the houses' (``fbi.ingestion.exchanges.APART``) is another match and is left out. The comparison is the one of ``scripts.ia_prediction_markets``: on the matches the two
have, with the interval of the difference resampling whole days; an exchange is nearer than the houses when the interval is all below zero, and until then nobody says so.

The connection is READ ONLY with a 95-second statement timeout; nothing is written. Exit 0 when it ran, 2 when there is nothing to read."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime, timedelta
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row

from fbi.core.config import settings
from fbi.ingestion.exchanges import APART
from scripts.ia_prediction_markets import (
    HOUSES,
    NOTHING,
    OK,
    PREDIGOL,
    READ_ONLY,
    Three,
    _predigol,
    compared,
    consensus,
    result,
)

SELECTIONS: Final[Mapping[str, str]] = {"home": "result.1x2||Home", "draw": "result.1x2||Draw", "away": "result.1x2||Away"}

READS_SQL: Final = """
SELECT exchange, count(*) AS passes, count(*) FILTER (WHERE status <> 'ok') AS not_read, max(at) AS last, sum(calls) AS calls, sum(read) AS read, sum(prices) AS prices,
       (array_agg(found ORDER BY at DESC) FILTER (WHERE looked))[1] AS found, (array_agg(placed ORDER BY at DESC) FILTER (WHERE looked))[1] AS placed,
       (array_agg(waiting ORDER BY at DESC))[1] AS waiting, (array_agg(unknown ORDER BY at DESC) FILTER (WHERE looked))[1] AS unknown,
       (array_agg(unplaced ORDER BY at DESC) FILTER (WHERE looked))[1] AS unplaced, (array_agg(error ORDER BY at DESC) FILTER (WHERE error IS NOT NULL))[1] AS error
  FROM market.exchange_reads WHERE at >= %(since)s GROUP BY 1 ORDER BY 1
"""
BOOK_SQL: Final = """
SELECT b.exchange, count(*) AS matches, round(avg(b.prices)) AS prices, percentile_cont(0.5) WITHIN GROUP (ORDER BY b.apart) AS apart, count(b.apart) AS with_houses,
       count(*) FILTER (WHERE b.apart > %(apart)s) AS far, count(DISTINCT c.id) AS competitions
  FROM market.exchange_book b JOIN core.fixtures f ON f.id = b.fixture_id JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id WHERE b.read_at >= %(since)s GROUP BY 1 ORDER BY 1
"""
LAST_SQL: Final = """
SELECT b.fixture_id, f.kickoff_at, x.ft_goals_home AS gh, x.ft_goals_away AS ga, max(b.read_at) AS read_at, jsonb_object_agg(b.exchange, b.main) AS said,
       (SELECT jsonb_agg(jsonb_build_object('house', h.bookmaker_id, 'selection', h.selection, 'odds', h.odds_decimal::text))
          FROM (SELECT DISTINCT ON (o.bookmaker_id, o.selection) o.bookmaker_id, o.selection, o.odds_decimal
                  FROM market.odds_snapshots o
                 WHERE o.fixture_id = b.fixture_id AND o.source = 'prematch' AND o.market_key = '1X2' AND o.captured_at < f.kickoff_at
                   AND o.captured_at > f.kickoff_at - interval '36 hours'
                 ORDER BY o.bookmaker_id, o.selection, o.captured_at DESC) h) AS houses
  FROM market.exchange_book b JOIN core.fixtures f ON f.id = b.fixture_id
  JOIN core.fixture_results x ON x.fixture_id = f.id AND x.ft_goals_home IS NOT NULL AND x.ft_goals_away IS NOT NULL
 WHERE f.status_group = 'finished' AND f.kickoff_at >= %(since)s AND f.kickoff_at < %(until)s AND (b.apart IS NULL OR b.apart <= %(apart)s)
   AND b.read_at > f.kickoff_at - interval '3 hours'
 GROUP BY 1, 2, 3, 4 ORDER BY 2, 1
"""


def three(main: Mapping[str, Sequence[str | None]]) -> Three | None:
    """The three probabilities of an exchange's main markets: the middle of the two sides of each, made to add up to one. None without the three. Pure."""
    said: Three = {}
    for side, key in SELECTIONS.items():
        ask, bid = main.get(key) or (None, None)
        if ask is None or bid is None:
            return None
        said[side] = (float(ask) + float(bid)) / 2
    total = sum(said.values())
    return {s: p / total for s, p in said.items()} if total > 0 else None


def _score(conn: psycopg.Connection[Any], since: datetime, until: datetime) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    for r in conn.execute(LAST_SQL, {"since": since, "until": until, "apart": APART}).fetchall():
        p: dict[str, Three] = {e: f for e, main in r["said"].items() if (f := three(main)) is not None}
        if (houses := consensus(r["houses"] or [])) is not None:
            p[HOUSES] = houses
        if (own := _predigol(conn, int(r["fixture_id"]), at=r["read_at"])) is not None:
            p[PREDIGOL] = own
        rows.append({"day": r["kickoff_at"].astimezone(UTC).date(), "happened": result(int(r["gh"]), int(r["ga"])), "p": p})
    return {"matches": len(rows), "against_the_houses": compared(rows), "against_predigol": compared(rows, against=PREDIGOL)}


def _coverage(conn: psycopg.Connection[Any], since: datetime) -> dict[str, Any]:
    return {"passes": [dict(r) for r in conn.execute(READS_SQL, {"since": since}).fetchall()],
            "book": [dict(r) for r in conn.execute(BOOK_SQL, {"since": since, "apart": APART}).fetchall()]}


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m scripts.ia_exchanges", description=(__doc__ or "").split("\n")[0])
    ap.add_argument("cmd", choices=("coverage", "score"))
    ap.add_argument("--days", type=int, default=2)
    args = ap.parse_args(argv)
    now = datetime.now(UTC)
    since = now - timedelta(days=args.days)
    with psycopg.connect(settings.database.psycopg_url, row_factory=dict_row, options=READ_ONLY) as conn:
        out = _coverage(conn, since) if args.cmd == "coverage" else _score(conn, since, now)
    print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
    return OK if out.get("passes") or out.get("matches") else NOTHING


if __name__ == "__main__":
    sys.exit(main())
