"""The prices of corners, cards and shots that ``counts-ahead-v1`` chooses a day before a match (IA-598, ``fbi.picks.counts_ahead``). Read only.

    python -m scripts.ia_counts_ahead ahead [--hours 60] [--json]     # what it chooses today, of the matches still to be played
    python -m scripts.ia_counts_ahead progress                        # how many matches of the protocol have one: how many, never how they go
    python -m scripts.ia_counts_ahead look [--json]                   # one of the two looks the protocol allows; it refuses until its sample is there

It is measured by the preregistered protocol SA-IA598-COUNTS (``fbi.research.protocol``): matches from 29 Dec 2026 on, a look at 450 of them and another
at 900, and nothing in between. The figures are the ones production stated before each price came (``models.match_forecasts``, append-only) and the
prices the ones of each answer of the provider (``market.odds_quotes``, append-only), so whoever runs it later reads the same.

The connection is READ ONLY with a 95-second statement timeout; nothing is written. Exit 0 when it ran, 1 when the protocol does not allow the look yet, 2
when it cannot.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import sys
from bisect import bisect_right
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row

from fbi.api.repositories import Conn
from fbi.core.config import settings
from fbi.core.errors import InvalidDistributionError, InvalidOddsError
from fbi.domain.market_probability import DevigMethod, devig
from fbi.domain.odds import DecimalOdds
from fbi.families import versus
from fbi.picks import counts_ahead as rule
from fbi.picks.count_settlement import settle_numbers
from fbi.picks.settlement import Status
from fbi.research import protocol
from scripts.ia_reader_lines_score import graded_units

OK, NOT_YET, CANNOT = 0, 1, 2
PROTOCOL: Final = "SA-IA598-COUNTS"
SINCE: Final = datetime(2026, 12, 29, 5, tzinfo=UTC)
"""The first kick-off the protocol reads: midnight in Bogotá of the day after it was registered."""
LOOKS: Final = ((450, 14, 2.80), (900, 28, 1.98))
"""(matches, days in Bogotá, what the difference over its error has to reach) of each of the two looks."""
SETTLED_AFTER: Final = timedelta(hours=30)
"""The cards of a match are settled a day after it."""
DRAWS: Final = 2000
BOGOTA: Final = timedelta(hours=-5)
READ_ONLY: Final = "-c default_transaction_read_only=on -c statement_timeout=95000 -c TimeZone=UTC"
KINDS: Final = ("over_under", "one_x_two")
CHUNK: Final = 100

_MATCHES: Final = """
SELECT f.id, f.kickoff_at, c.name AS competition, h.name AS home, a.name AS away FROM core.fixtures f
  JOIN core.competition_seasons s ON s.id = f.competition_season_id JOIN core.competitions c ON c.id = s.competition_id
  JOIN core.teams h ON h.id = f.home_team_id JOIN core.teams a ON a.id = f.away_team_id
 WHERE c.is_tracked AND f.status_group = %(status)s AND f.kickoff_at >= %(since)s AND f.kickoff_at < %(until)s ORDER BY f.kickoff_at, f.id
"""
QUOTES_SQL: Final = """
SELECT q.fixture_id, q.captured_at, d.market_key, d.kind, q.bookmaker_id, q.selection, q.line, q.odds_decimal
  FROM core.fixtures x JOIN market.odds_quotes q ON q.fixture_id = x.id JOIN market.market_definitions d ON d.id = q.definition_id
 WHERE x.id = ANY(%(ids)s::bigint[]) AND d.scope = 'prematch' AND d.market_key = ANY(%(units)s::text[]) AND d.kind = ANY(%(kinds)s::text[])
   AND q.captured_at >= %(from)s AND q.captured_at > x.kickoff_at - %(earliest)s::interval AND q.captured_at <= x.kickoff_at - %(latest)s::interval
"""
CLOSE_SQL: Final = """
WITH last AS (
  SELECT x.id AS fixture_id, q.definition_id, max(q.captured_at) AS at
    FROM core.fixtures x JOIN market.odds_quotes q ON q.fixture_id = x.id JOIN market.market_definitions d ON d.id = q.definition_id
   WHERE x.id = ANY(%(ids)s::bigint[]) AND d.scope = 'prematch' AND d.market_key = ANY(%(units)s::text[]) AND d.kind = ANY(%(kinds)s::text[])
     AND q.captured_at >= %(from)s AND q.captured_at <= x.kickoff_at GROUP BY 1, 2)
SELECT q.fixture_id, last.at AS captured_at, d.market_key, d.kind, q.bookmaker_id, q.selection, q.line, q.odds_decimal
  FROM last JOIN market.odds_quotes q ON q.fixture_id = last.fixture_id AND q.definition_id = last.definition_id AND q.captured_at = last.at
  JOIN market.market_definitions d ON d.id = last.definition_id
"""
FIGURES_SQL: Final = """
SELECT m.fixture_id, m.market_key, m.line, m.selection, m.p::float8 AS p, m.known_at
  FROM core.fixtures x JOIN models.match_forecasts m ON m.fixture_id = x.id
 WHERE x.id = ANY(%(ids)s::bigint[]) AND m.version = %(version)s AND m.market_key = ANY(%(units)s::text[]) AND m.known_at <= x.kickoff_at - %(latest)s::interval
 ORDER BY m.known_at
"""
OUTCOMES_SQL: Final = "SELECT o.* FROM market.fixture_outcomes o WHERE o.fixture_id = ANY(%(ids)s::bigint[])"

Key = tuple[str, Decimal, str]
"""(market, line, selection)"""


@dataclass(frozen=True, slots=True)
class Priced:
    """One selection at one answer of the provider: the houses' chance without their margin, how many price the whole line, and their prices."""

    fair: float
    houses: int
    odds: tuple[float, ...]
    """From the best down."""


def answers(rows: Iterable[Mapping[str, Any]]) -> dict[int, dict[datetime, dict[Key, Priced]]]:
    """Match -> when the answer came -> what it priced. A house counts with a whole line and a margin that is one (``versus.complete_books``)."""
    quotes, when = [], {}
    for r in rows:
        ref = r["captured_at"].isoformat()
        when[ref] = r["captured_at"]
        quotes.append(versus.Quote(ref, int(r["fixture_id"]), int(r["bookmaker_id"]), str(r["market_key"]), str(r["kind"]), str(r["selection"]),
                                   Decimal(r["line"]), float(r["odds_decimal"])))
    fair: dict[tuple[int, str, Key], list[float]] = defaultdict(list)
    odds: dict[tuple[int, str, Key], list[float]] = defaultdict(list)
    for book in versus.complete_books(quotes):
        try:
            found = devig({m.selection: DecimalOdds(Decimal(str(m.odds))) for m in book.quotes}, DevigMethod.SHIN)
        except (InvalidOddsError, InvalidDistributionError):
            continue
        for m in book.quotes:
            k = (book.fixture_id, book.ref, (book.key, book.line, m.selection))
            fair[k].append(float(found[m.selection].probability.value))
            odds[k].append(m.odds)
    out: dict[int, dict[datetime, dict[Key, Priced]]] = defaultdict(lambda: defaultdict(dict))
    for (fixture, ref, key), ps in fair.items():
        out[fixture][when[ref]][key] = Priced(sum(ps) / len(ps), len(ps), tuple(sorted(odds[(fixture, ref, key)], reverse=True)))
    return out


def figures(rows: Iterable[Mapping[str, Any]]) -> dict[int, dict[Key, list[tuple[datetime, float]]]]:
    """Match -> selection -> what PrediGol stated of it, the oldest first."""
    out: dict[int, dict[Key, list[tuple[datetime, float]]]] = defaultdict(lambda: defaultdict(list))
    for r in rows:
        out[int(r["fixture_id"])][(str(r["market_key"]), Decimal(r["line"]).normalize() + 0, str(r["selection"]))].append((r["known_at"], float(r["p"])))
    return out


def as_of(stated: Sequence[tuple[datetime, float]], at: datetime) -> float | None:
    """The newest figure known when a price came; None when there was none yet."""
    i = bisect_right([t for t, _ in stated], at)
    return stated[i - 1][1] if i else None


def offers(priced: Mapping[datetime, Mapping[Key, Priced]], stated: Mapping[Key, Sequence[tuple[datetime, float]]]) -> list[rule.Offer]:
    out = []
    for at, prices in priced.items():
        for (unit, line, selection), q in prices.items():
            if not rule.comparable(unit, line, selection):
                continue
            ours = as_of(stated.get((unit, line.normalize() + 0, selection), ()), at)
            if ours is not None:
                out.append(rule.Offer(unit, line, selection, ours, q.fair, q.houses, q.odds[0], q.odds[1] if len(q.odds) > 1 else None, at))
    return out


@dataclass(frozen=True, slots=True)
class Chosen:
    fixture: int
    kickoff_at: datetime
    match: str
    offer: rule.Offer


def chosen(conn: Conn, *, status: str, since: datetime, until: datetime) -> tuple[int, list[Chosen]]:
    """(matches read, the offer of each one that has one)."""
    matches = conn.execute(_MATCHES, {"status": status, "since": since, "until": until}).fetchall()
    out = []
    for i in range(0, len(matches), CHUNK):
        part = matches[i:i + CHUNK]
        asked = {"ids": [m["id"] for m in part], "units": list(rule.UNITS), "kinds": list(KINDS), "from": part[0]["kickoff_at"] - rule.EARLIEST,
                 "earliest": rule.EARLIEST, "latest": rule.LATEST, "version": rule.FIGURES}
        priced, stated = answers(conn.execute(QUOTES_SQL, asked).fetchall()), figures(conn.execute(FIGURES_SQL, asked).fetchall())
        for m in part:
            best = rule.first(offers(priced.get(m["id"], {}), stated.get(m["id"], {})), m["kickoff_at"])
            if best is not None:
                out.append(Chosen(int(m["id"]), m["kickoff_at"], f"{m['home']} - {m['away']} ({m['competition']})", best))
    return len(matches), out


@dataclass(frozen=True, slots=True)
class Graded:
    """One chosen match once it was played."""

    day: date
    """In Bogotá."""
    unit: str
    won: bool
    theirs: float
    odds: float
    second: float | None
    close: float | None
    """The houses' chance without their margin at the last answer before the kick-off."""


def graded(conn: Conn, picks: Sequence[Chosen]) -> list[Graded]:
    units = graded_units()
    out = []
    for i in range(0, len(picks), CHUNK):
        part = picks[i:i + CHUNK]
        asked = {"ids": [c.fixture for c in part], "units": list(rule.UNITS), "kinds": list(KINDS), "from": part[0].kickoff_at - rule.EARLIEST}
        outcomes = {r["fixture_id"]: r for r in conn.execute(OUTCOMES_SQL, asked).fetchall()}
        closing = answers(conn.execute(CLOSE_SQL, asked).fetchall())
        for c in part:
            o = c.offer
            spec, settles = units[o.unit]
            status = settle_numbers(settles, spec.kind, spec.subject, o.selection, o.line, outcomes[c.fixture]) if c.fixture in outcomes else None
            if status not in (Status.WIN, Status.LOSS):
                continue
            last = [q for prices in closing.get(c.fixture, {}).values() for k, q in prices.items() if k == (o.unit, o.line, o.selection) and q.houses >= rule.HOUSES]
            out.append(Graded((c.kickoff_at + BOGOTA).date(), o.unit, status == Status.WIN, o.theirs, o.odds, o.second, last[0].fair if last else None))
    return out


def by_day(values: Sequence[tuple[date, float]]) -> tuple[float, float]:
    """The mean and its error: the matches of one day share the day."""
    mean = sum(v for _, v in values) / len(values)
    days: dict[date, float] = defaultdict(float)
    for d, v in values:
        days[d] += v - mean
    return mean, math.sqrt(sum(x * x for x in days.values())) / len(values)


def interval(values: Sequence[tuple[date, float]], *, seed: int) -> tuple[float, float]:
    """95 % by drawing whole days again."""
    days: dict[date, list[float]] = defaultdict(list)
    for d, v in values:
        days[d].append(v)
    draw, keys, means = random.Random(seed), sorted(days), []
    for _ in range(DRAWS):
        taken = [v for d in draw.choices(keys, k=len(keys)) for v in days[d]]
        means.append(sum(taken) / len(taken))
    means.sort()
    return means[int(0.025 * DRAWS)], means[int(0.975 * DRAWS) - 1]


def look_of(rows: Sequence[Graded]) -> tuple[int, float] | None:
    """(which look, what it has to reach) for so many matches; None while the first is not due."""
    days = len({r.day for r in rows})
    due = [(i + 1, reach) for i, (matches, least, reach) in enumerate(LOOKS) if len(rows) >= matches and days >= least]
    return due[-1] if due else None


def reading(rows: Sequence[Graded], *, look: int, reach: float) -> dict[str, Any]:
    """The numbers of the protocol and its verdict. The first look reads the first 450 matches and the second the first 900: neither grows with waiting."""
    rows = sorted(rows, key=lambda r: r.day)[:LOOKS[look - 1][0]]
    seed = protocol.require(PROTOCOL).seed
    ahead = [(r.day, float(r.won) - r.theirs) for r in rows]
    d, error = by_day(ahead)
    best = by_day([(r.day, r.odds - 1 if r.won else -1.0) for r in rows])
    second = [(r.day, r.second - 1 if r.won else -1.0) for r in rows if r.second is not None]
    closing = [(r.day, r.odds * r.close - 1) for r in rows if r.close is not None]
    value = by_day(closing) if closing else (0.0, 0.0)
    passes = error > 0 and d / error >= reach and best[0] > 0 and value[0] > 0
    fails = d < 0 if look < len(LOOKS) else not passes
    return {"look": look, "matches": len(rows), "days": len({r.day for r in rows}), "won": sum(r.won for r in rows) / len(rows),
            "houses_said": sum(r.theirs for r in rows) / len(rows), "difference": d, "error": error, "z": d / error if error else 0.0, "reach": reach,
            "interval": interval(ahead, seed=seed), "yield_best": best, "yield_second": by_day(second) if second else None, "value_at_close": value,
            "verdict": "PASA" if passes else "NO PASA" if fails else "SIGUE", "by_unit": _by_unit(rows), "stamp": protocol.stamp(PROTOCOL)}


def _by_unit(rows: Sequence[Graded]) -> dict[str, dict[str, float | int]]:
    out: dict[str, list[Graded]] = defaultdict(list)
    for r in rows:
        out[r.unit].append(r)
    return {u: {"matches": len(rs), "difference": round(sum(float(r.won) - r.theirs for r in rs) / len(rs), 4)} for u, rs in sorted(out.items())}


def _pct(x: float) -> str:
    return f"{100 * x:.1f}".replace(".", ",") + " %"


def table_ahead(picks: Sequence[Chosen]) -> str:
    out = [f"{'inicio (Bogotá)':16} {'cuota':>6} {'la segunda':>10} {'nuestra':>8} {'casas':>8} {'juntas':>8} {'casas que cotizan':>18}  qué"]
    for c in sorted(picks, key=lambda c: -c.offer.worth):
        o = c.offer
        out.append(f"{(c.kickoff_at + BOGOTA):%d-%m %H:%M}      {o.odds:>6.2f} {'-' if o.second is None else f'{o.second:.2f}':>10} {_pct(o.ours):>8} {_pct(o.theirs):>8} "
                   f"{_pct(o.together):>8} {o.houses:>18}  {o.unit} {o.selection} {o.line.normalize() + 0:f} · {c.match}")
    return "\n".join(out)


def main(argv: Sequence[str] | None = None, *, now: datetime | None = None) -> int:
    ap = argparse.ArgumentParser(prog="ia_counts_ahead", description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("command", choices=("ahead", "progress", "look"))
    ap.add_argument("--hours", type=float, default=60.0, help="with ahead: the matches of the next HOURS hours (default 60)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--dsn", default=None)
    args = ap.parse_args(argv)
    moment = now or datetime.now(UTC)
    protocol.require(PROTOCOL)
    try:
        with psycopg.connect(args.dsn or settings.database.psycopg_url, options=READ_ONLY, row_factory=dict_row, autocommit=True) as conn:
            if args.command == "ahead":
                read, picks = chosen(conn, status="scheduled", since=moment, until=moment + timedelta(hours=args.hours))
                if args.json:
                    print(json.dumps([{"fixture": c.fixture, "kickoff_at": c.kickoff_at.isoformat(), "match": c.match, "unit": c.offer.unit, "line": float(c.offer.line),
                                       "selection": c.offer.selection, "odds": c.offer.odds, "second": c.offer.second, "houses": c.offer.houses,
                                       "ours": round(c.offer.ours, 4), "theirs": round(c.offer.theirs, 4), "together": round(c.offer.together, 4),
                                       "worth": round(c.offer.worth, 4), "captured_at": c.offer.captured_at.isoformat()} for c in picks], ensure_ascii=False))
                else:
                    print(f"Partidos por jugar: {read} · con una cuota elegida: {len(picks)}\n{table_ahead(picks)}")
                return OK
            read, picks = chosen(conn, status="finished", since=SINCE, until=moment - SETTLED_AFTER)
            rows = graded(conn, picks)
    except psycopg.Error as exc:
        print(f"no se pudo leer: {type(exc).__name__}", file=sys.stderr)
        return CANNOT
    days = len({r.day for r in rows})
    if args.command == "progress":
        print(f"Partidos terminados desde el 29-dic: {read} · con una cuota elegida y su recuento: {len(rows)} en {days} días. Primera mirada: "
              f"{LOOKS[0][0]} en {LOOKS[0][1]} días; segunda: {LOOKS[1][0]} en {LOOKS[1][1]}.")
        return OK
    due = look_of(rows)
    if due is None:
        print(f"todavía no: {len(rows)} partidos en {days} días, y la primera mirada pide {LOOKS[0][0]} en {LOOKS[0][1]}", file=sys.stderr)
        return NOT_YET
    found = reading(rows, look=due[0], reach=due[1])
    if args.json:
        print(json.dumps(found, ensure_ascii=False))
        return OK
    print(f"Mirada {found['look']}: {found['matches']} partidos en {found['days']} días. Acertó {_pct(found['won'])} donde las casas decían {_pct(found['houses_said'])}: "
          f"{100 * found['difference']:+.1f} puntos, error {100 * found['error']:.1f}, z {found['z']:.2f} (pide {found['reach']:.2f}).\n"
          f"Rendimiento a la mejor cuota {_pct(found['yield_best'][0])}; valor al cierre {_pct(found['value_at_close'][0])}. {found['verdict']}")
    return OK


if __name__ == "__main__":
    raise SystemExit(main())
