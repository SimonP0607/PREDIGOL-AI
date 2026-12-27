"""IA-591 (the owner, 26-dic-2026: «quiero conectar también al sistema… los mercados de predicción como Kalshi y Polymarket, que también traen fútbol»): THE
PRICES OF THE PREDICTION MARKETS AND THE EXCHANGES, read once a day and kept apart.

What a prediction market or an exchange asks for a result is what people pay each other, with a commission of its own, and not a house's price: on
27-dic-2026 Kalshi's three prices of a match added up to 2 % more than a hundred, Pinnacle's to 4 and Bet365's to 7. Whether they say more than the houses
or than PrediGol's own forecast is to be measured before anybody is told anything from them; this module only gathers what that needs.

WHERE FROM: The Odds API (``fbi.providers.the_odds_api``), whose key the owner set; its free plan is 500 credits a month and one call - a competition, ten
venues, the 1X2 - costs one. The competitions and the venues are ``config/market/prediction_markets.yaml``: those Kalshi prices, eleven. One pass a day is
some 340 credits a month, and the client refuses the call that would pass the budget (``TheOddsApiSettings.monthly_credit_budget``, 450): what this
module's own reads cost is their sum (``ReadsStore``).

WHAT IS WRITTEN: ``market.prediction_reads``, a row a call - what it cost, how many matches it brought, which ones PrediGol does not have by those names -
and ``market.prediction_quotes``, a row a match and venue with the three prices. Append only, tables of their own: ``market.odds_snapshots`` is what the
page, the picks and the parlays read, and none of these is there. A match is matched as any second source of prices is
(``fbi.providers.the_odds_api.identity``): the same two sides in the same places, within two hours, one match and no other - or none.

``FBI_PREDICTION_MARKETS``: ``off`` (the default) or ``shadow``. There is no ``on``: showing them is the owner's decision and another change. Never raises
to the worker; no text of the provider is logged, for its address carries the key."""

from __future__ import annotations

import os
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any, Final, Literal

import psycopg
import structlog
import yaml
from psycopg.rows import dict_row
from psycopg.types.json import Json
from pydantic import BaseModel, ConfigDict, Field, model_validator

from fbi.core.errors import ProviderError, QuotaExhaustedError
from fbi.providers.the_odds_api.client import BOOKS_PER_CREDIT, OddsAnswer, TheOddsApiClient
from fbi.providers.the_odds_api.identity import KnownFixture, match_fixture
from fbi.providers.the_odds_api.parse import SharpEvent

log = structlog.get_logger(__name__)

SWITCH: Final = "FBI_PREDICTION_MARKETS"
JOB: Final = "prediction_markets"
HOUR: Final = 10
MINUTE: Final = 37
"""When the pass runs, UTC: before the first kick-off in Europe, so a match is read on its own day."""
CONFIG_FILE: Final = Path(__file__).resolve().parents[3] / "config" / "market" / "prediction_markets.yaml"
Mode = Literal["off", "shadow"]
Kind = Literal["prediction", "exchange", "reference"]
KEPT_UNMATCHED: Final = 40
"""The matches PrediGol does not have by those names that a read keeps: enough to add their aliases."""

FIXTURES_SQL: Final = """
SELECT f.id, f.provider_fixture_id, c.provider_league_id AS league, h.name AS home, a.name AS away, f.kickoff_at
  FROM core.fixtures f
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
  JOIN core.teams h ON h.id = f.home_team_id
  JOIN core.teams a ON a.id = f.away_team_id
 WHERE c.provider_league_id = ANY(%(leagues)s) AND f.status_group = 'scheduled'
   AND f.kickoff_at > %(at)s AND f.kickoff_at < %(until)s
 ORDER BY f.kickoff_at, f.id
"""
READ_TODAY_SQL: Final = "SELECT 1 FROM market.prediction_reads WHERE read_at >= %(day)s AND read_at < %(next)s AND status = 'ok' LIMIT 1"
SPENT_SQL: Final = "SELECT coalesce(sum(credits), 0) FROM market.prediction_reads WHERE to_char(read_at AT TIME ZONE 'UTC', 'YYYY-MM') = %(month)s"
READ_SQL: Final = """
INSERT INTO market.prediction_reads (read_at, sport_key, status, credits, remaining, events, matched, unmatched, error)
VALUES (%(read_at)s, %(sport_key)s, %(status)s, %(credits)s, %(remaining)s, %(events)s, %(matched)s, %(unmatched)s, %(error)s) RETURNING id
"""
QUOTE_SQL: Final = """
INSERT INTO market.prediction_quotes (read_id, fixture_id, event_id, commence_at, home_name, away_name, venue, venue_kind, home, draw, away, quoted_at)
VALUES (%(read_id)s, %(fixture_id)s, %(event_id)s, %(commence_at)s, %(home_name)s, %(away_name)s, %(venue)s, %(venue_kind)s, %(home)s, %(draw)s, %(away)s,
        %(quoted_at)s)
"""


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Competition(_Model):
    sport: str = Field(pattern=r"^soccer_[a-z0-9_]+$")
    league: int
    aliases: dict[str, str] = {}
    """A club as The Odds API writes it -> as PrediGol does, where the two do not look alike."""


class ConfigOf(_Model):
    version: Literal["prediction-markets/1"]
    ahead_days: int = Field(ge=1, le=14)
    venues: dict[Kind, tuple[str, ...]]
    competitions: tuple[Competition, ...]

    @model_validator(mode="after")
    def _one_credit(self) -> ConfigOf:
        named = self.asked
        if not named or len(named) != len(set(named)) or len(named) > BOOKS_PER_CREDIT:
            raise ValueError(f"the venues are asked for in one call of one credit: from one to {BOOKS_PER_CREDIT}, each once")
        for what in ([c.sport for c in self.competitions], [c.league for c in self.competitions]):
            if len(what) != len(set(what)):
                raise ValueError("a competition twice")
        return self

    @property
    def asked(self) -> tuple[str, ...]:
        return tuple(v for vs in self.venues.values() for v in vs)

    def kind_of(self, venue: str) -> Kind | None:
        return next((kind for kind, vs in self.venues.items() if venue in vs), None)


@lru_cache(maxsize=1)
def config() -> ConfigOf:
    return ConfigOf.model_validate(yaml.safe_load(CONFIG_FILE.read_text(encoding="utf-8")))


def mode(env: Mapping[str, str] | None = None) -> Mode:
    return "shadow" if (os.environ if env is None else env).get(SWITCH, "off").strip().lower() == "shadow" else "off"


class ReadsStore:
    """The credits a UTC month has cost, as the reads themselves keep them (``fbi.providers.the_odds_api.client.CreditStore``)."""

    def __init__(self, conn: psycopg.Connection[Any]) -> None:
        self._conn = conn

    def spent(self, month: str) -> int:
        row = self._conn.execute(SPENT_SQL, {"month": month}).fetchone()
        assert row is not None
        return int(next(iter(row.values())) if isinstance(row, Mapping) else row[0])

    def add(self, month: str, credits: int) -> None:
        """Nothing to do: the row of the read says it, written before the next call is made."""


@dataclass(slots=True)
class Report:
    skipped: str | None = None
    counts: Counter[str] = field(default_factory=Counter)

    def as_log(self) -> dict[str, Any]:
        return {**({} if self.skipped is None else {"skipped": self.skipped}), **dict(sorted(self.counts.items()))}


def fixtures_of(conn: psycopg.Connection[Any], leagues: Sequence[int], *, at: datetime, days: int) -> dict[int, list[dict[str, Any]]]:
    """The matches of those competitions still to be played in the next days, by league."""
    out: dict[int, list[dict[str, Any]]] = {}
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(FIXTURES_SQL, {"leagues": list(leagues), "at": at, "until": at + timedelta(days=days)})
        for r in cur.fetchall():
            out.setdefault(int(r["league"]), []).append(r)
    return out


def matched(event: SharpEvent, fixtures: Sequence[Mapping[str, Any]], aliases: Mapping[str, str]) -> int | None:
    """The match of PrediGol an event is, among those of its competition - by the names it comes with and, failing that, by their aliases - or None. Pure."""
    known = [KnownFixture(int(f["id"]), str(f["home"]), str(f["away"]), f["kickoff_at"]) for f in fixtures]
    also = replace(event, home_team=aliases.get(event.home_team, event.home_team), away_team=aliases.get(event.away_team, event.away_team))
    for named in (event, also):
        found = match_fixture(named, known).fixture
        if found is not None:
            return found.provider_fixture_id
    return None


def quotes(event: SharpEvent, fixture_id: int | None, cfg: ConfigOf) -> list[dict[str, Any]]:
    """An event's prices as rows, one a venue asked for. Pure."""
    return [{"fixture_id": fixture_id, "event_id": event.event_id, "commence_at": event.commence_at, "home_name": event.home_team[:120],
             "away_name": event.away_team[:120], "venue": p.bookmaker, "venue_kind": kind, "home": p.home.value, "draw": p.draw.value, "away": p.away.value,
             "quoted_at": p.last_update} for p in event.prices if (kind := cfg.kind_of(p.bookmaker)) is not None]


def store(conn: psycopg.Connection[Any], answer: OddsAnswer, competition: Competition, fixtures: Sequence[Mapping[str, Any]], *, cfg: ConfigOf,
          at: datetime) -> Counter[str]:
    """One call, written whole or not at all."""
    placed = [(e, matched(e, fixtures, competition.aliases)) for e in answer.events]
    horizon = at + timedelta(days=cfg.ahead_days)
    missing = [f"{e.commence_at:%Y-%m-%d %H:%M} {e.home_team} - {e.away_team}" for e, f in placed if f is None and at < e.commence_at < horizon]
    rows = [q for e, f in placed for q in quotes(e, f, cfg)]
    with conn.transaction():
        got = conn.execute(READ_SQL, {"read_at": at, "sport_key": competition.sport, "status": "ok", "credits": answer.credits_charged,
                                      "remaining": answer.remaining, "events": len(answer.events), "matched": sum(f is not None for _, f in placed),
                                      "unmatched": Json(missing[:KEPT_UNMATCHED]), "error": None}).fetchone()
        assert got is not None
        read_id = next(iter(got.values())) if isinstance(got, Mapping) else got[0]
        with conn.cursor() as cur:
            cur.executemany(QUOTE_SQL, [{**q, "read_id": read_id} for q in rows])
    return Counter(events=len(placed), matched=sum(f is not None for _, f in placed), unmatched=len(missing), quotes=len(rows),
                   credits=answer.credits_charged)


def _failed(conn: psycopg.Connection[Any], competition: Competition, exc: Exception, *, at: datetime) -> None:
    """A call that brought nothing, with why in our own words: no text of the provider's, whose address carries the key."""
    status = "refused" if isinstance(exc, QuotaExhaustedError) else "failed"
    with conn.transaction():
        conn.execute(READ_SQL, {"read_at": at, "sport_key": competition.sport, "status": status, "credits": 0, "remaining": None, "events": 0, "matched": 0,
                                "unmatched": Json([]), "error": f"{type(exc).__name__}: {exc}"[:200]})


async def run_pass(conn: psycopg.Connection[Any], client: TheOddsApiClient, *, at: datetime, cfg: ConfigOf | None = None) -> Report:
    """The pass of a day: a call for each competition with a match of ours in the next days, once a day whatever the worker restarts. A competition that
    fails is written down and the rest go on; a budget that is spent stops them all."""
    cfg = cfg or config()
    out = Report()
    day = at.astimezone(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    if conn.execute(READ_TODAY_SQL, {"day": day, "next": day + timedelta(days=1)}).fetchone() is not None:
        out.skipped = "read_today"
        return out
    known = fixtures_of(conn, [c.league for c in cfg.competitions], at=at, days=cfg.ahead_days)
    for competition in cfg.competitions:
        fixtures = known.get(competition.league)
        if not fixtures:
            out.counts["no_match_soon"] += 1
            continue
        try:
            answer = await client.fetch_h2h(competition.sport, bookmakers=cfg.asked)
        except ProviderError as exc:
            _failed(conn, competition, exc, at=at)
            out.counts["failed"] += 1
            log.warning("prediction_markets.call_failed", sport=competition.sport, error=type(exc).__name__)
            if isinstance(exc, QuotaExhaustedError):
                out.skipped = "budget"
                break
            continue
        out.counts["calls"] += 1
        out.counts += store(conn, answer, competition, fixtures, cfg=cfg, at=at)
    return out


__all__ = [
    "CONFIG_FILE",
    "HOUR",
    "JOB",
    "MINUTE",
    "SWITCH",
    "Competition",
    "ConfigOf",
    "ReadsStore",
    "Report",
    "config",
    "fixtures_of",
    "matched",
    "mode",
    "quotes",
    "run_pass",
    "store",
]
