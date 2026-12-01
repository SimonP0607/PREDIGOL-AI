"""What the basic chronicle of a match is made from, read from the database (``basic-chronicle-inputs-v1``): reading only, as of a moment.

    the documents   each side's season document (``all``) and its document at the venue it plays at in this match (``home`` or ``away``), as
                    ``fbi.stats.reading`` serves them: the ones in force at the moment, never a recomputation
    the rivals      for the matches of each side's series, the third of the league its rival stood in (``fbi.stats.rival_strength``): one run of
                    the Elo ratings of the moment, a match never part of its own past
    the line-ups    the packet's own ``lineups.confirmed`` at the moment; nothing when there is no packet
    the market      the consensus without margin for the three outcomes of 1X2 (``fbi.chronicle.plan_v2_inputs.price_of``): the fair odds only
                    with ``FAIR_PRICE_HOUSES`` houses; the age of the oldest of the three

It writes nothing and stores nothing; nothing here is shown to a reader or read by a decision.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row

from fbi.api.services import reading as reading_service
from fbi.chronicle import basic_chronicle as bc
from fbi.chronicle import plan_v2
from fbi.chronicle import plan_v2_inputs as inputs
from fbi.market import in_force
from fbi.stats import reading, rival_strength

VERSION: Final = "basic-chronicle-inputs-v1"
OUTCOMES: Final = ("Home", "Draw", "Away")


def team_of(conn: psycopg.Connection[Any], *, side: str, name: str, team_id: int, competition_season_id: int, at: datetime,
            strength: rival_strength.LeagueStrength) -> bc.TeamIn:
    season = reading.read(conn, kind="team", entity_id=team_id, competition_season_id=competition_season_id, scope=inputs.SCOPE,
                          context=inputs.ALL, as_of=at)
    venue = reading.read(conn, kind="team", entity_id=team_id, competition_season_id=competition_season_id, scope=inputs.SCOPE, context=side,
                         as_of=at)
    thirds: dict[int, str] = {}
    rows = season.body.get("series") if season.status == "ok" else None
    for r in rows if isinstance(rows, list) else []:
        if not isinstance(r, dict) or not isinstance(r.get("fixture_id"), int) or not isinstance(r.get("kickoff_at"), str):
            continue
        rival = r.get("opponent")
        if not isinstance(rival, dict) or not isinstance(rival.get("id"), int):
            continue
        placed = strength.place(int(rival["id"]), datetime.fromisoformat(r["kickoff_at"]), fixture_id=int(r["fixture_id"]))
        if placed.third is not None:
            thirds[int(r["fixture_id"])] = placed.third
    return bc.TeamIn(side, name, season, venue, thirds)


def market_of(conn: psycopg.Connection[Any], fixture_id: int, *, at: datetime) -> bc.MarketIn | None:
    book = in_force.book(conn, fixture_id)
    found = [inputs.price_of(book, plan_v2.Focus("1X2", o), at=at)[0] for o in OUTCOMES]
    if any(p is None for p in found):
        return None
    prices = [p for p in found if p is not None]
    fair = [p.fair_odds for p in prices]
    ages = [p.age_minutes for p in prices if p.age_minutes is not None]
    home, draw, away = fair if all(f is not None for f in fair) else (None, None, None)
    return bc.MarketIn(min(p.books for p in prices), home, draw, away, max(ages) if ages else None)


def load(conn: psycopg.Connection[Any], fixture_id: int, *, at: datetime) -> bc.Input | None:
    """The input of the chronicle of a match at ``at``, or None for a match that does not exist. Reading only."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(inputs.FIXTURE_SQL, {"f": fixture_id})
        fixture = cur.fetchone()
    if fixture is None:
        return None
    cs = int(fixture["competition_season_id"])
    strength = rival_strength.load(conn, competition_season_id=cs, at=at)
    home = team_of(conn, side="home", name=str(fixture["home_name"]), team_id=int(fixture["home_team_id"]), competition_season_id=cs, at=at,
                   strength=strength)
    away = team_of(conn, side="away", name=str(fixture["away_name"]), team_id=int(fixture["away_team_id"]), competition_season_id=cs, at=at,
                   strength=strength)
    basis = reading_service.reading_basis(conn, fixture_id, at=at)
    block = basis.content.get("lineups") if basis.packet_id is not None else None
    lineups = None if not isinstance(block, dict) or "confirmed" not in block else ("confirmed" if block.get("confirmed") else "unconfirmed")
    return bc.Input(fixture_id, fixture["kickoff_at"], home, away, lineups, market_of(conn, fixture_id, at=at))


__all__ = ["OUTCOMES", "VERSION", "load", "market_of", "team_of"]
