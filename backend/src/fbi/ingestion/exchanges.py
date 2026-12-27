"""IA-603 (the owner, 27-dic-2026: «vamos a conectar Kalshi, Polymarket y Smarkets directo»): THE PRICES OF THE EXCHANGES, read straight from them and kept beside
our matches.

A PASS (every ``EVERY_MINUTES``) does two things for each of the three (``fbi.providers.exchanges``), one after the other and apart: what fails in one is not the
others'.

1. LOOK (``LOOK_EVERY``): which matches it has in the next days, and which of ours each one is (``find``). The competition is the exchange's own
   (``config/market/exchanges.yaml``); inside it, the same two sides in the same places, within two hours. One match and no other, or none: a price on another match
   is worse than no price. A match that has moved keeps being the same when the two names say it without a doubt. Measured on 27-dic-2026: 192, 209 and 251 of our
   481 matches of eight days, no one twice.
2. READ: the prices of the matches that are due (``STEPS``: every pass in the last hour, twice a day when a week is left), the nearest first, while there is time.
   Nothing is read once a match has started for them or for us: the last reading is the last before the kick-off.

WHAT IS WRITTEN. ``market.exchange_matches``: the matches of theirs, and ours each one is. ``market.exchange_book``: the last reading of a match, whole, one row a
match and exchange. ``market.exchange_prices``: its main markets each time they moved a cent, append only: that is what they are measured with.
``market.exchange_reads``: a row a pass and exchange, with what was not placed - the names we do not have and the competitions nobody has mapped - so it can be mended
without anybody asking. ``market.odds_snapshots`` is what the page's houses, the picks and the parlays read; nothing of these goes there: whether an exchange knows
more than the houses is to be measured first.

WHAT THE HOUSES SAY. A reading whose result is far from the houses' (``APART``) is kept and is not told: two exchanges and thirty houses do not disagree by twelve
points on a match, and what looks like it is another match, or the sides the wrong way round.

``FBI_EXCHANGES``: ``off`` (the default), ``shadow`` (read and kept; nobody sees them) or ``on`` (readers too: ``GET /matches/{id}/exchanges``). Never raises to the
worker."""

from __future__ import annotations

import os
import time
from collections import Counter, defaultdict
from collections.abc import Awaitable, Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Any, Final, Literal, Protocol

import psycopg
import structlog
import yaml
from psycopg.rows import dict_row
from psycopg.types.json import Json
from pydantic import BaseModel, ConfigDict, Field

from fbi.providers.exchanges.base import (
    BTTS,
    EXCHANGES,
    HANDICAP,
    RESULT,
    TOTAL,
    Exchange,
    ExchangeError,
    ExchangeMatch,
    ExchangeRefusedError,
    Price,
    line_text,
    packed,
)
from fbi.providers.football_data.names import similarity

log = structlog.get_logger(__name__)

SWITCH: Final = "FBI_EXCHANGES"
JOB: Final = "exchange_prices"
EVERY_MINUTES: Final = 15
CONFIG_FILE: Final = Path(__file__).resolve().parents[3] / "config" / "market" / "exchanges.yaml"
Mode = Literal["off", "shadow", "on"]

LOOK_EVERY: Final = timedelta(hours=3)
STEPS: Final = ((timedelta(hours=1), timedelta(minutes=14)), (timedelta(hours=6), timedelta(minutes=55)), (timedelta(hours=24), timedelta(hours=2, minutes=50)),
                (timedelta(hours=72), timedelta(hours=5, minutes=50)))
"""(so long before the kick-off, a reading this old is read again)."""
FAR: Final = timedelta(hours=11, minutes=50)
SECONDS_EACH: Final = 210.0
"""What an exchange has in a pass for its reading: the rest is left for the next one."""
AT_ONCE: Final[Mapping[str, int]] = {"kalshi": 40, "polymarket": 18, "smarkets": 5}

NEAR_KICKOFF: Final = timedelta(hours=2)
MOVED: Final = timedelta(hours=36)
ALIKE: Final = 0.8
SURE: Final = 0.9
HALF_SURE: Final = 0.45

APART: Final = Decimal("0.12")
CENT: Final = Decimal("0.01")
MAIN_TOTALS: Final = ("1.5", "2.5", "3.5")
MAIN_HANDICAP: Final = Decimal("1.5")
KEPT_NAMES: Final = 40

FIXTURES_SQL: Final = """
SELECT f.id, f.kickoff_at, c.provider_league_id AS league, h.name AS home, a.name AS away,
       ARRAY(SELECT DISTINCT x.alias FROM core.entity_aliases_live x WHERE x.entity_type = 'team' AND x.entity_id = f.home_team_id) AS home_also,
       ARRAY(SELECT DISTINCT x.alias FROM core.entity_aliases_live x WHERE x.entity_type = 'team' AND x.entity_id = f.away_team_id) AS away_also
  FROM core.fixtures f
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
  JOIN core.teams h ON h.id = f.home_team_id
  JOIN core.teams a ON a.id = f.away_team_id
 WHERE c.provider_league_id = ANY(%(leagues)s) AND f.status_group = 'scheduled' AND f.kickoff_at > %(at)s AND f.kickoff_at < %(until)s
 ORDER BY f.kickoff_at, f.id
"""
LOOKED_SQL: Final = "SELECT max(at) FROM market.exchange_reads WHERE exchange = %(exchange)s AND looked AND status = 'ok'"
SEEN_SQL: Final = """
INSERT INTO market.exchange_matches (exchange, ref, fixture_id, how, competition, home_name, away_name, starts_at, asks, seen_at)
VALUES (%(exchange)s, %(ref)s, %(fixture_id)s, %(how)s, %(competition)s, %(home_name)s, %(away_name)s, %(starts_at)s, %(asks)s, %(at)s)
ON CONFLICT (exchange, ref) DO UPDATE SET fixture_id = coalesce(excluded.fixture_id, exchange_matches.fixture_id),
       how = CASE WHEN excluded.fixture_id IS NULL THEN exchange_matches.how ELSE excluded.how END, competition = excluded.competition,
       home_name = excluded.home_name, away_name = excluded.away_name, starts_at = excluded.starts_at, asks = excluded.asks, seen_at = excluded.seen_at
"""
DUE_SQL: Final = """
SELECT DISTINCT ON (m.fixture_id) m.fixture_id, m.ref, m.competition, m.home_name, m.away_name, m.starts_at, m.asks, f.kickoff_at, b.read_at
  FROM market.exchange_matches m
  JOIN core.fixtures f ON f.id = m.fixture_id
  LEFT JOIN market.exchange_book b ON b.fixture_id = m.fixture_id AND b.exchange = m.exchange
 WHERE m.exchange = %(exchange)s AND f.status_group = 'scheduled' AND f.kickoff_at > %(at)s AND f.kickoff_at < %(until)s AND m.starts_at > %(at)s
 ORDER BY m.fixture_id, m.seen_at DESC, m.ref
"""
HOUSES_SQL: Final = """
SELECT b.fixture_id, s.sel ->> 'sel' AS selection, (s.sel ->> 'p')::numeric AS p
  FROM market.book_current b
  JOIN market.market_definitions d ON d.id = b.definition_id
  CROSS JOIN LATERAL jsonb_array_elements(b.summary -> 'lines' -> 0 -> 'sels') AS s(sel)
 WHERE b.fixture_id = ANY(%(fixtures)s) AND d.provider = 'api-football' AND d.scope = 'prematch' AND d.provider_bet_id = 1 AND s.sel ? 'p'
"""
BEFORE_SQL: Final = "SELECT fixture_id, main FROM market.exchange_book WHERE exchange = %(exchange)s AND fixture_id = ANY(%(fixtures)s)"
BOOK_SQL: Final = """
INSERT INTO market.exchange_book (fixture_id, exchange, ref, kickoff_at, read_at, prices, apart, main, body)
VALUES (%(fixture_id)s, %(exchange)s, %(ref)s, %(kickoff_at)s, %(read_at)s, %(prices)s, %(apart)s, %(main)s, %(body)s)
ON CONFLICT (fixture_id, exchange) DO UPDATE SET ref = excluded.ref, kickoff_at = excluded.kickoff_at, read_at = excluded.read_at, prices = excluded.prices,
       apart = excluded.apart, main = excluded.main, body = excluded.body
"""
MOVED_SQL: Final = """
INSERT INTO market.exchange_prices (fixture_id, exchange, read_at, kickoff_at, main)
VALUES (%(fixture_id)s, %(exchange)s, %(read_at)s, %(kickoff_at)s, %(main)s) ON CONFLICT (fixture_id, exchange, read_at) DO NOTHING
"""
READ_SQL: Final = """
INSERT INTO market.exchange_reads (exchange, at, status, looked, calls, found, placed, read, prices, waiting, unknown, unplaced, error)
VALUES (%(exchange)s, %(at)s, %(status)s, %(looked)s, %(calls)s, %(found)s, %(placed)s, %(read)s, %(prices)s, %(waiting)s, %(unknown)s, %(unplaced)s,
        %(error)s)
"""


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ConfigOf(_Model):
    version: Literal["exchanges/1"]
    ahead_days: int = Field(ge=1, le=14)
    exchanges: dict[Exchange, dict[str, tuple[int, ...]]]
    """The exchange's own name of a competition -> the leagues of API-Football it is; none when the provider does not have it."""


@lru_cache(maxsize=1)
def config() -> ConfigOf:
    return ConfigOf.model_validate(yaml.safe_load(CONFIG_FILE.read_text(encoding="utf-8")))


def mode(env: Mapping[str, str] | None = None) -> Mode:
    said = (os.environ if env is None else env).get(SWITCH, "off").strip().lower()
    return "on" if said == "on" else "shadow" if said == "shadow" else "off"


class Reader(Protocol):
    """What the pass needs of an exchange (``fbi.providers.exchanges``: ``Kalshi``, ``Polymarket``, ``Smarkets``)."""

    async def matches(self, *, since: datetime, until: datetime) -> list[ExchangeMatch]: ...

    async def read(self, wanted: Sequence[ExchangeMatch]) -> dict[str, list[Price]]: ...


# ── which match of ours ─────────────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class Known:
    """A match of ours, with every name its two teams go by."""

    id: int
    league: int
    kickoff_at: datetime
    home: tuple[str, ...]
    away: tuple[str, ...]


How = Literal["names", "half", "moved"]


def _alike(names: Iterable[str], said: Sequence[str]) -> float:
    """How alike two teams are by the names they go by, at the best of them."""
    best = 0.0
    for name in names:
        for one in said:
            best = max(best, similarity(name, one))
            if best >= 1.0:
                return best
    return best


def find(match: ExchangeMatch, ours: Sequence[Known]) -> tuple[Known, How] | None:
    """The match of ours it is, among those of its competition, and how it is known; None for none, or for more than one. Pure.

    ``names``: the two teams, within two hours. ``half``: one of them without a doubt and the other so so, at that same hour: a team plays one match at a time.
    ``moved``: the two without a doubt, within a day and a half - a kick-off they or we have not moved yet."""
    home, away = (match.home, *match.also[:1]), (match.away, *match.also[1:2])
    near: list[tuple[Known, float, float]] = []
    far: list[Known] = []
    for k in ours:
        gap = abs(k.kickoff_at - match.starts_at)
        if gap <= NEAR_KICKOFF:
            near.append((k, _alike(k.home, home), _alike(k.away, away)))
        elif gap <= MOVED:
            far.append(k)
    whole = [k for k, h, a in near if min(h, a) >= ALIKE]
    if whole:
        return (whole[0], "names") if len(whole) == 1 else None
    half = [k for k, h, a in near if max(h, a) >= SURE and min(h, a) >= HALF_SURE]
    if half:
        return (half[0], "half") if len(half) == 1 else None
    moved = [k for k in far if _alike(k.home, home) >= SURE and _alike(k.away, away) >= SURE]
    return (moved[0], "moved") if len(moved) == 1 else None


@dataclass(slots=True)
class Looked:
    """What an exchange has and which of ours each match is."""

    placed: dict[str, tuple[ExchangeMatch, Known, How]] = field(default_factory=dict)
    matches: list[ExchangeMatch] = field(default_factory=list)
    unknown: Counter[str] = field(default_factory=Counter)
    """The competitions that are not in the configuration: each one is to be mapped by hand."""
    unplaced: list[str] = field(default_factory=list)
    """The matches of a league we follow that are not one of ours by those names."""


def place(matches: Sequence[ExchangeMatch], ours: Sequence[Known], competitions: Mapping[str, Sequence[int]]) -> Looked:
    """Each match of the exchange with the one of ours it is. Two of theirs for one of ours: the surer one, then the nearer in time. Pure."""
    by: dict[int, list[Known]] = defaultdict(list)
    for k in ours:
        by[k.league].append(k)
    out = Looked(matches=list(matches))
    best: dict[int, tuple[int, timedelta, str]] = {}
    for m in matches:
        leagues = competitions.get(m.competition)
        if leagues is None:
            out.unknown[m.competition] += 1
            continue
        mine = [k for league in leagues for k in by.get(league, ())]
        if not mine:
            continue
        found = find(m, mine)
        if found is None:
            out.unplaced.append(f"{m.starts_at:%Y-%m-%d %H:%M} {m.competition}: {m.home} - {m.away}"[:160])
            continue
        known, how = found
        rank = (("names", "half", "moved").index(how), abs(known.kickoff_at - m.starts_at), m.ref)
        if known.id in best and best[known.id] <= rank:
            continue
        if known.id in best:
            out.placed.pop(best[known.id][2])
        best[known.id] = rank
        out.placed[m.ref] = (m, known, how)
    return out


# ── when, and what of it ────────────────────────────────────────────────────────────────────


def due(read_at: datetime | None, kickoff_at: datetime, at: datetime) -> bool:
    """Whether a match is to be read now. Pure."""
    if read_at is None:
        return True
    left = kickoff_at - at
    return at - read_at >= next((old for ahead, old in STEPS if left <= ahead), FAR)


def main_of(prices: Iterable[Price]) -> dict[str, list[str | None]]:
    """The markets an exchange is measured by - the result, three lines of goals, both teams to score and the handicaps up to a goal and a half -: the ask and the
    bid of each selection. Pure."""
    out: dict[str, list[str | None]] = {}
    for p in prices:
        line = line_text(p.line)
        kept = p.period == "FT" and p.ask is not None and (p.market in (RESULT, BTTS) or (p.market == TOTAL and line in MAIN_TOTALS) or (
            p.market == HANDICAP and p.line is not None and abs(p.line) <= MAIN_HANDICAP))
        if kept:
            out[f"{p.market}|{line}|{p.selection}"] = [str(p.ask), None if p.bid is None else str(p.bid)]
    return out


def moved(before: Mapping[str, Sequence[str | None]] | None, now: Mapping[str, Sequence[str | None]]) -> bool:
    """Whether anything of the main markets is another price: a cent, or a selection that came or went. Pure."""
    if before is None:
        return bool(now)
    if set(before) != set(now):
        return True
    return any((a is None) != (b is None) or (a is not None and b is not None and abs(Decimal(a) - Decimal(b)) >= CENT)
               for key, sides in now.items() for a, b in zip(before[key], sides, strict=True))


def apart(prices: Iterable[Price], houses: Mapping[str, Decimal]) -> Decimal | None:
    """How far its result is from the houses', at its widest; None when one of the two does not say it whole. Pure."""
    said = {p.selection: (p.ask if p.bid is None else (p.ask + p.bid) / 2) for p in prices if p.market == RESULT and p.period == "FT" and p.ask is not None}
    if len(houses) != 3 or set(said) != set(houses):
        return None
    return max(abs(said[s] - houses[s]) for s in said).quantize(Decimal("0.0001"))


# ── the pass ────────────────────────────────────────────────────────────────────────────────


@dataclass(slots=True)
class Report:
    """What a pass did, by exchange."""

    by: dict[str, dict[str, Any]] = field(default_factory=dict)

    @property
    def prices(self) -> int:
        return sum(int(r["prices"]) for r in self.by.values())

    @property
    def failed(self) -> list[str]:
        return [e for e, r in self.by.items() if r["status"] != "ok"]

    def as_log(self) -> dict[str, Any]:
        return {f"{e}_{k}": r[k] for e, r in self.by.items() for k in ("status", "found", "placed", "read", "prices", "waiting") if r[k] not in (None, 0)}


def known_of(conn: psycopg.Connection[Any], leagues: Iterable[int], *, at: datetime, until: datetime) -> list[Known]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(FIXTURES_SQL, {"leagues": sorted(set(leagues)), "at": at, "until": until})
        return [Known(int(r["id"]), int(r["league"]), r["kickoff_at"], tuple(dict.fromkeys([r["home"], *r["home_also"]])),
                      tuple(dict.fromkeys([r["away"], *r["away_also"]]))) for r in cur.fetchall()]


def _due(conn: psycopg.Connection[Any], exchange: Exchange, *, at: datetime, until: datetime) -> list[tuple[ExchangeMatch, int, datetime]]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(DUE_SQL, {"exchange": exchange, "at": at, "until": until})
        rows = [r for r in cur.fetchall() if due(r["read_at"], r["kickoff_at"], at)]
    rows.sort(key=lambda r: (r["kickoff_at"], r["fixture_id"]))
    return [(ExchangeMatch(exchange, r["ref"], r["competition"], r["home_name"], r["away_name"], r["starts_at"], r["asks"]), int(r["fixture_id"]), r["kickoff_at"])
            for r in rows]


def keep(conn: psycopg.Connection[Any], exchange: Exchange, readings: Sequence[tuple[str, int, datetime, Sequence[Price]]], *, at: datetime) -> int:
    """The readings of some matches - (ref, match, kick-off, prices) - written together; how many prices they hold."""
    if not readings:
        return 0
    fixtures = [f for _, f, _, _ in readings]
    houses: dict[int, dict[str, Decimal]] = defaultdict(dict)
    with conn.transaction(), conn.cursor(row_factory=dict_row) as cur:
        cur.execute(HOUSES_SQL, {"fixtures": fixtures})
        for r in cur.fetchall():
            houses[int(r["fixture_id"])][str(r["selection"])] = r["p"]
        cur.execute(BEFORE_SQL, {"exchange": exchange, "fixtures": fixtures})
        before = {int(r["fixture_id"]): r["main"] for r in cur.fetchall()}
        total = 0
        for ref, fixture, kickoff_at, prices in readings:
            main, body = main_of(prices), packed(prices)
            total += len(body["rows"])
            row = {"fixture_id": fixture, "exchange": exchange, "ref": ref, "kickoff_at": kickoff_at, "read_at": at, "prices": len(body["rows"]),
                   "apart": apart(prices, houses.get(fixture, {})), "main": Json(main), "body": Json(body)}
            cur.execute(BOOK_SQL, row)
            if moved(before.get(fixture), main):
                cur.execute(MOVED_SQL, row)
    return total


async def _one(conn: psycopg.Connection[Any], exchange: Exchange, reader: Reader, cfg: ConfigOf, *, at: datetime, clock: Callable[[], float]) -> dict[str, Any]:
    out: dict[str, Any] = {"exchange": exchange, "at": at, "status": "ok", "looked": False, "calls": 0, "found": 0, "placed": 0, "read": 0, "prices": 0, "waiting": 0,
                           "unknown": {}, "unplaced": [], "error": None}
    started = clock()
    until = at + timedelta(days=cfg.ahead_days)
    mine = cfg.exchanges[exchange]
    try:
        last = conn.execute(LOOKED_SQL, {"exchange": exchange}).fetchone()
        seen_at = None if last is None else next(iter(last.values())) if isinstance(last, Mapping) else last[0]
        fresh: dict[str, list[Price]] = {}
        if seen_at is None or at - seen_at >= LOOK_EVERY - timedelta(minutes=1):
            everything = getattr(reader, "everything", None)
            if everything is not None:
                found = await everything(since=at, until=until)
                matches, fresh = [m for m, _ in found.values()], {ref: prices for ref, (_, prices) in found.items()}
            else:
                matches = await reader.matches(since=at, until=until)
            ours = known_of(conn, (league for leagues in mine.values() for league in leagues), at=at, until=until)
            looked = place(matches, ours, mine)
            with conn.transaction(), conn.cursor() as cur:
                cur.executemany(SEEN_SQL, [_seen(m, looked, at) for m in looked.matches])
            out |= {"looked": True, "found": len(matches), "placed": len(looked.placed), "unknown": dict(sorted(looked.unknown.items())),
                    "unplaced": looked.unplaced[:KEPT_NAMES]}
        waiting = _due(conn, exchange, at=at, until=until)
        ready = [(m.ref, f, k, fresh[m.ref]) for m, f, k in waiting if m.ref in fresh]
        out["prices"] += keep(conn, exchange, ready, at=at)
        out["read"] += len(ready)
        waiting = [w for w in waiting if w[0].ref not in fresh]
        lot = AT_ONCE[exchange]
        while waiting and clock() - started < SECONDS_EACH:
            now, waiting = waiting[:lot], waiting[lot:]
            prices = await reader.read([m for m, _, _ in now])
            ready = [(m.ref, f, k, prices[m.ref]) for m, f, k in now if m.ref in prices]
            out["prices"] += keep(conn, exchange, ready, at=at)
            out["read"] += len(ready)
            out["waiting"] += len(now) - len(ready)
        out["waiting"] += len(waiting)
    except ExchangeRefusedError as exc:
        out |= {"status": "refused", "error": str(exc)[:200]}
    except ExchangeError as exc:
        out |= {"status": "failed", "error": str(exc)[:200]}
    out["calls"] = int(getattr(getattr(reader, "_http", None), "calls", 0))
    return out


def _seen(m: ExchangeMatch, looked: Looked, at: datetime) -> dict[str, Any]:
    placed = looked.placed.get(m.ref)
    return {"exchange": m.exchange, "ref": m.ref, "fixture_id": None if placed is None else placed[1].id, "how": None if placed is None else placed[2],
            "competition": m.competition, "home_name": m.home[:160], "away_name": m.away[:160], "starts_at": m.starts_at, "asks": Json(dict(m.asks)), "at": at}


Open = Callable[[Exchange], Any]
"""An exchange, opened: what is used in ``async with`` and gives its reader."""


async def run_pass(conn: psycopg.Connection[Any], opened: Open, *, at: datetime, cfg: ConfigOf | None = None, only: Sequence[Exchange] = EXCHANGES,
                   clock: Callable[[], float] = time.monotonic, between: Callable[[], Awaitable[None]] | None = None) -> Report:
    """A pass of the three, one after the other. What one of them does not answer is written down and the others go on."""
    cfg = cfg or config()
    out = Report()
    for exchange in only:
        if exchange not in cfg.exchanges:
            continue
        async with opened(exchange) as reader:
            row = await _one(conn, exchange, reader, cfg, at=at, clock=clock)
        with conn.transaction():
            conn.execute(READ_SQL, {**row, "unknown": Json(row["unknown"]), "unplaced": Json(row["unplaced"])})
        out.by[exchange] = row
        if row["status"] != "ok":
            log.warning("exchange_prices.not_read", exchange=exchange, status=row["status"], error=row["error"])
        if between is not None:
            await between()
    return out


__all__ = [
    "CONFIG_FILE", "EVERY_MINUTES", "JOB", "SWITCH", "ConfigOf", "Known", "Looked", "Report", "apart", "config", "due", "find", "keep", "known_of", "main_of", "mode",
    "moved", "place", "run_pass",
]
