"""What the prediction markets and the exchanges say of a match, beside the houses and PrediGol's own forecast (IA-591). Read only; 0 provider requests.

    python -m scripts.ia_prediction_markets coverage --days 7     # what the daily reads brought: matches, venues, margins, credits, clubs with no match
    python -m scripts.ia_prediction_markets score --days 21       # the finished matches: who was nearer to what happened

``score`` takes, of each finished match, the last read before its kick-off and puts beside it what was known AT THAT MOMENT: the houses' prices (the
median of their fair probabilities) and the forecast a reader saw (``forecast.stated_rows``). Every price loses its margin the way the platform does it
(Shin); one that adds up to a hundred or less, as an exchange's may, is only made to add up. Each source is compared with the houses on the matches the
two have, with the interval of the difference resampling whole days: a source is nearer than the houses when the interval is all below zero, and until then
nobody says so.

The connection is READ ONLY with a 95-second statement timeout; nothing is written. Exit 0 when it ran, 2 when there is nothing to read."""

from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any, Final

import numpy as np
import psycopg
from psycopg.rows import dict_row

from fbi.api.services import forecast as forecast_service
from fbi.core.config import settings
from fbi.core.errors import DomainError
from fbi.domain.market_probability import DevigMethod, devig
from fbi.domain.odds import DecimalOdds
from scripts.lab_pm_common import block_bootstrap_mean

OK, NOTHING = 0, 2
READ_ONLY: Final = "-c default_transaction_read_only=on -c statement_timeout=95000 -c TimeZone=UTC"
SIDES: Final = ("home", "draw", "away")
HOUSES: Final = "houses"
PREDIGOL: Final = "predigol"
SEED: Final = 591
REPLICATES: Final = 5000
MIN_TOLD: Final = 30
"""Under so many matches a comparison is not printed: it would say nothing."""

READS_SQL: Final = """
SELECT sport_key, count(*) FILTER (WHERE status = 'ok') AS reads, count(*) FILTER (WHERE status <> 'ok') AS failed, sum(credits) AS credits,
       sum(events) AS events, sum(matched) AS matched, min(remaining) AS remaining,
       (SELECT jsonb_agg(DISTINCT u) FROM market.prediction_reads x, jsonb_array_elements_text(x.unmatched) u
         WHERE x.sport_key = r.sport_key AND x.read_at >= %(since)s) AS unmatched
  FROM market.prediction_reads r WHERE read_at >= %(since)s GROUP BY 1 ORDER BY 1
"""
QUOTES_SQL: Final = """
SELECT r.sport_key, q.venue, q.venue_kind, q.fixture_id, q.home, q.draw, q.away
  FROM market.prediction_quotes q JOIN market.prediction_reads r ON r.id = q.read_id WHERE r.read_at >= %(since)s
"""
LAST_SQL: Final = """
WITH last AS (
    SELECT q.fixture_id, max(r.read_at) AS read_at
      FROM market.prediction_quotes q JOIN market.prediction_reads r ON r.id = q.read_id JOIN core.fixtures f ON f.id = q.fixture_id
     WHERE f.status_group = 'finished' AND f.kickoff_at >= %(since)s AND f.kickoff_at < %(until)s AND r.read_at < f.kickoff_at
     GROUP BY 1)
SELECT l.fixture_id, l.read_at, f.kickoff_at, c.name AS competition, x.ft_goals_home AS gh, x.ft_goals_away AS ga,
       jsonb_agg(jsonb_build_object('venue', q.venue, 'home', q.home::text, 'draw', q.draw::text, 'away', q.away::text)) AS quotes,
       (SELECT jsonb_agg(jsonb_build_object('house', h.bookmaker_id, 'selection', h.selection, 'odds', h.odds_decimal::text))
          FROM (SELECT DISTINCT ON (o.bookmaker_id, o.selection) o.bookmaker_id, o.selection, o.odds_decimal
                  FROM market.odds_snapshots o
                 WHERE o.fixture_id = l.fixture_id AND o.source = 'prematch' AND o.market_key = '1X2' AND o.captured_at <= l.read_at
                   AND o.captured_at > l.read_at - interval '36 hours'
                 ORDER BY o.bookmaker_id, o.selection, o.captured_at DESC) h) AS houses
  FROM last l
  JOIN core.fixtures f ON f.id = l.fixture_id
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id JOIN core.competitions c ON c.id = cs.competition_id
  JOIN core.fixture_results x ON x.fixture_id = f.id AND x.ft_goals_home IS NOT NULL AND x.ft_goals_away IS NOT NULL
  JOIN market.prediction_quotes q ON q.fixture_id = l.fixture_id
  JOIN market.prediction_reads r ON r.id = q.read_id AND r.read_at = l.read_at
 GROUP BY 1, 2, 3, 4, 5, 6 ORDER BY 3, 1
"""

Three = dict[str, float]


def fair(prices: Mapping[str, Any]) -> Three | None:
    """The three probabilities of three prices without their margin; None when one is missing or is no price. Pure."""
    try:
        odds = {s: DecimalOdds(Decimal(str(prices[s]))) for s in SIDES}
    except (KeyError, ArithmeticError, DomainError):
        return None
    raw = {s: 1 / float(o.value) for s, o in odds.items()}
    total = sum(raw.values())
    if total <= 1:  # what is asked in an exchange may add up to a hundred or less: there is no margin to take out
        return {s: p / total for s, p in raw.items()}
    return {s: float(p.probability) for s, p in devig(odds, DevigMethod.SHIN).items()}


def margin(prices: Mapping[str, Any]) -> float | None:
    """What three prices add up to over a hundred, as a share. Pure."""
    try:
        return sum(1 / float(prices[s]) for s in SIDES) - 1
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return None


def consensus(quotes: Iterable[Mapping[str, Any]]) -> Three | None:
    """The houses together: the median of their fair probabilities, made to add up to one; None with fewer than three houses. ``quotes``: a house, a
    selection (``Home``, ``Draw``, ``Away``) and its price. Pure."""
    by: dict[Any, dict[str, Any]] = defaultdict(dict)
    for q in quotes:
        by[q["house"]][str(q["selection"]).lower()] = q["odds"]
    each = [f for prices in by.values() if (f := fair(prices)) is not None]
    if len(each) < 3:
        return None
    middle = {s: statistics.median(f[s] for f in each) for s in SIDES}
    total = sum(middle.values())
    return {s: p / total for s, p in middle.items()}


def losses(p: Three, happened: str) -> tuple[float, float]:
    """(log loss, Brier over the three outcomes) of three probabilities, given what happened. Pure."""
    return -math.log(max(p[happened], 1e-6)), sum((p[s] - (s == happened)) ** 2 for s in SIDES)


def result(gh: int, ga: int) -> str:
    return "home" if gh > ga else "away" if ga > gh else "draw"


def compared(rows: Sequence[Mapping[str, Any]], against: str = HOUSES) -> list[dict[str, Any]]:
    """Each source against ``against`` on the matches both have. ``rows``: a match with its ``day``, what ``happened`` and ``p`` {source: three
    probabilities}. The differences are the source's loss less the other's: below zero, nearer to what happened. Pure."""
    out: list[dict[str, Any]] = []
    for source in sorted({s for r in rows for s in r["p"]} - {against}):
        both = [r for r in rows if source in r["p"] and against in r["p"]]
        if len(both) < MIN_TOLD:
            out.append({"source": source, "matches": len(both), "told": False})
            continue
        mine, other = ([losses(r["p"][s], r["happened"]) for r in both] for s in (source, against))
        day_of: list[date] = [r["day"] for r in both]
        days = np.array([d.toordinal() for d in day_of], dtype=np.int64)
        said: dict[str, Any] = {"source": source, "matches": len(both), "told": True, "against": against}
        for i, name in enumerate(("log_loss", "brier")):
            gap, lo, hi = block_bootstrap_mean(np.array([m[i] - o[i] for m, o in zip(mine, other, strict=True)]), days, reps=REPLICATES, seed=SEED)
            said[name] = {"source": round(statistics.fmean(m[i] for m in mine), 4), "against": round(statistics.fmean(o[i] for o in other), 4),
                          "gap": round(gap, 4), "low": round(lo, 4), "high": round(hi, 4)}
        out.append(said)
    return out


def _predigol(conn: psycopg.Connection[Any], fixture_id: int, *, at: datetime) -> Three | None:
    """The forecast of the result a reader saw at that moment, or None."""
    rows = [r for r in forecast_service.stated_rows(conn, fixture_id, at=at)
            if r["market_key"] == "1X2" and r["calibration"] == forecast_service.CALIBRATED and r["p"] is not None]
    found = {str(r["selection"]).lower(): float(r["p"]) for r in rows}
    return found if set(found) == set(SIDES) else None


def _coverage(conn: psycopg.Connection[Any], since: datetime) -> dict[str, Any]:
    reads = conn.execute(READS_SQL, {"since": since}).fetchall()
    quotes = conn.execute(QUOTES_SQL, {"since": since}).fetchall()
    venues: dict[str, dict[str, Any]] = {}
    for q in quotes:
        v = venues.setdefault(str(q["venue"]), {"kind": q["venue_kind"], "quotes": 0, "matches": set(), "competitions": set(), "margins": []})
        v["quotes"] += 1
        v["competitions"].add(q["sport_key"])
        if q["fixture_id"] is not None:
            v["matches"].add(q["fixture_id"])
        if (m := margin(q)) is not None:
            v["margins"].append(m)
    return {"competitions": [dict(r) for r in reads],
            "venues": {name: {"kind": v["kind"], "quotes": v["quotes"], "matches": len(v["matches"]), "competitions": len(v["competitions"]),
                              "margin_pct": round(100 * statistics.median(v["margins"]), 1) if v["margins"] else None} for name, v in sorted(venues.items())}}


def _score(conn: psycopg.Connection[Any], since: datetime, until: datetime) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    for r in conn.execute(LAST_SQL, {"since": since, "until": until}).fetchall():
        p: dict[str, Three] = {q["venue"]: f for q in r["quotes"] if (f := fair(q)) is not None}
        if (houses := consensus(r["houses"] or [])) is not None:
            p[HOUSES] = houses
        if (own := _predigol(conn, int(r["fixture_id"]), at=r["read_at"])) is not None:
            p[PREDIGOL] = own
        rows.append({"day": r["kickoff_at"].astimezone(UTC).date(), "happened": result(int(r["gh"]), int(r["ga"])), "p": p})
    return {"matches": len(rows), "against_the_houses": compared(rows), "against_predigol": compared(rows, against=PREDIGOL)}


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m scripts.ia_prediction_markets", description=(__doc__ or "").split("\n")[0])
    ap.add_argument("cmd", choices=("coverage", "score"))
    ap.add_argument("--days", type=int, default=14)
    args = ap.parse_args(argv)
    now = datetime.now(UTC)
    since = now - timedelta(days=args.days)
    with psycopg.connect(settings.database.psycopg_url, row_factory=dict_row, options=READ_ONLY) as conn:
        out = _coverage(conn, since) if args.cmd == "coverage" else _score(conn, since, now)
    print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
    return OK if out.get("competitions") or out.get("matches") else NOTHING


if __name__ == "__main__":
    sys.exit(main())
