"""IA-591 in a real database: a day's pass asks for each competition with a match of PrediGol's in the next days, writes what it cost and the prices of each
venue on the match they are of, never twice in a day and never past the month's budget; the two tables take no change; and the comparison reads them beside
the houses and what happened. No network: the provider is a transport of the test's.

The transaction is rolled back."""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import psycopg
import pytest
from psycopg.rows import dict_row
from pydantic import SecretStr
from scripts import ia_prediction_markets as tool

from fbi.core.clock import FrozenClock, SystemClock, set_clock
from fbi.ingestion import prediction_markets as pm
from fbi.providers.the_odds_api.client import TheOddsApiClient
from fbi.providers.the_odds_api.settings import TheOddsApiSettings
from tests.integration.conftest import Seed
from tests.integration.helpers import scalar

pytestmark = pytest.mark.integration

AT = datetime(2031, 5, 4, 10, 37, tzinfo=UTC)
CFG = pm.ConfigOf.model_validate({
    "version": "prediction-markets/1", "ahead_days": 8, "venues": {"prediction": ["kalshi"], "exchange": ["smarkets"], "reference": ["pinnacle"]},
    "competitions": [{"sport": "soccer_spl", "league": 995910, "aliases": {"Hearts": "Heart of Midlothian"}}, {"sport": "soccer_epl", "league": 995911},
                     {"sport": "soccer_italy_serie_a", "league": 995912}]})


@pytest.fixture(autouse=True)
def clock() -> Iterator[None]:
    """The month the client counts its budget in is the clock's."""
    set_clock(FrozenClock(AT))
    yield
    set_clock(SystemClock())


def match(db: psycopg.Connection[Any], league: int, home: str, away: str, kickoff: datetime) -> int:
    comp = db.execute("SELECT id FROM core.competitions WHERE provider_league_id = %s", (league,)).fetchone()
    comp_id = comp[0] if comp else scalar(db.execute(
        "INSERT INTO core.competitions (provider_league_id, name, type, entity_scope, competition_type, is_tracked) VALUES (%s, %s, 'league', 'club', "
        "'domestic_league', true) RETURNING id", (league, f"L{league}")))
    season = db.execute("SELECT id FROM core.competition_seasons WHERE competition_id = %s", (comp_id,)).fetchone()
    season_id = season[0] if season else scalar(db.execute("INSERT INTO core.competition_seasons (competition_id, season) VALUES (%s, 2031) RETURNING id", (comp_id,)))
    ids = []
    for name in (home, away):
        n = int(scalar(db.execute("SELECT coalesce(max(provider_team_id), 0) + 1 FROM core.teams")))
        ids.append(scalar(db.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (%s, %s) RETURNING id", (max(n, 9959100), name))))
    n = int(scalar(db.execute("SELECT coalesce(max(provider_fixture_id), 0) + 1 FROM core.fixtures")))
    return int(scalar(db.execute(
        "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, status_short, status_group) "
        "VALUES (%s, %s, %s, %s, %s, 'NS', 'scheduled') RETURNING id", (n, season_id, *ids, kickoff))))


def event(home: str, away: str, at: datetime, **venues: tuple[float, float, float]) -> dict[str, Any]:
    return {"id": f"{home}-{away}", "sport_key": "x", "commence_time": at.isoformat().replace("+00:00", "Z"), "home_team": home, "away_team": away,
            "bookmakers": [{"key": k, "markets": [{"key": "h2h", "last_update": "2031-05-04T10:30:00Z", "outcomes": [
                {"name": home, "price": p[0]}, {"name": "Draw", "price": p[1]}, {"name": away, "price": p[2]}]}]} for k, p in venues.items()]}


class Provider:
    """What the test's provider answers for each competition, and what it was asked."""

    def __init__(self, answers: dict[str, list[dict[str, Any]] | int]) -> None:
        self.answers, self.asked = answers, []  # type: ignore[var-annotated]

    def __call__(self, request: httpx.Request) -> httpx.Response:
        sport = request.url.path.split("/")[3]
        self.asked.append(sport)
        found = self.answers[sport]
        if isinstance(found, int):
            return httpx.Response(found)
        return httpx.Response(200, content=json.dumps(found), headers={"x-requests-last": "1" if found else "0", "x-requests-remaining": "400"})


def client(db: psycopg.Connection[Any], provider: Provider, **settings: Any) -> TheOddsApiClient:
    found = TheOddsApiSettings(_env_file=None, key=SecretStr("k3y"), **settings)  # type: ignore[call-arg]
    return TheOddsApiClient(found, store=pm.ReadsStore(db), http=httpx.AsyncClient(base_url="https://api.the-odds-api.com", transport=httpx.MockTransport(provider)))


async def test_a_days_pass_writes_each_venues_prices_on_the_match_they_are_of(db: psycopg.Connection[Any], seed: Seed) -> None:
    ko = AT + timedelta(hours=2)
    hearts = match(db, 995910, "Heart of Midlothian", "Hibernian", ko)
    leeds = match(db, 995911, "Leeds", "Burnley", ko + timedelta(days=2))
    match(db, 995912, "Milan", "Inter", ko + timedelta(days=9))  # out of the days looked at: its competition is not asked for
    provider = Provider({
        "soccer_spl": [event("Hearts", "Hibernian", ko, kalshi=(2.0, 3.4, 3.9), smarkets=(2.02, 3.5, 4.0), bet365=(1.9, 3.3, 3.8)),
                       event("Celtic", "Rangers", ko + timedelta(days=1), kalshi=(1.8, 3.6, 4.4))],
        "soccer_epl": [event("Leeds United", "Burnley", ko + timedelta(days=2), kalshi=(1.7, 3.8, 5.0), pinnacle=(1.72, 3.75, 5.1))]})
    done = await pm.run_pass(db, client(db, provider), at=AT, cfg=CFG)
    assert provider.asked == ["soccer_spl", "soccer_epl"] and done.skipped is None
    assert dict(done.counts) == {"calls": 2, "events": 3, "matched": 2, "unmatched": 1, "quotes": 5, "credits": 2, "no_match_soon": 1}
    with db.cursor(row_factory=dict_row) as cur:
        quotes = cur.execute("SELECT fixture_id, venue, venue_kind, home::float AS home, home_name FROM market.prediction_quotes ORDER BY id").fetchall()
        reads = cur.execute("SELECT sport_key, status, credits, remaining, events, matched, unmatched FROM market.prediction_reads ORDER BY id").fetchall()
    assert [(q["fixture_id"], q["venue"], q["venue_kind"], q["home"]) for q in quotes] == [
        (hearts, "kalshi", "prediction", 2.0), (hearts, "smarkets", "exchange", 2.02), (None, "kalshi", "prediction", 1.8), (leeds, "kalshi", "prediction", 1.7),
        (leeds, "pinnacle", "reference", 1.72)], "a venue nobody asked for is not kept"
    assert [(r["sport_key"], r["credits"], r["remaining"], r["events"], r["matched"]) for r in reads] == [("soccer_spl", 1, 400, 2, 1), ("soccer_epl", 1, 400, 1, 1)]
    assert reads[0]["unmatched"] == ["2031-05-05 12:37 Celtic - Rangers"], "the names to add an alias for"
    again = await pm.run_pass(db, client(db, provider), at=AT + timedelta(hours=3), cfg=CFG)
    assert again.skipped == "read_today" and len(provider.asked) == 2, "a worker that starts again does not pay for the day twice"
    tomorrow = await pm.run_pass(db, client(db, provider), at=AT + timedelta(days=1), cfg=CFG)
    assert tomorrow.skipped is None and pm.ReadsStore(db).spent("2031-05") == 2 + tomorrow.counts["credits"] and pm.ReadsStore(db).spent("2031-06") == 0


async def test_a_call_that_fails_leaves_its_row_and_a_spent_budget_stops_the_pass(db: psycopg.Connection[Any], seed: Seed) -> None:
    for league, names in ((995910, ("Hearts", "Hibernian")), (995911, ("Leeds", "Burnley")), (995912, ("Milan", "Inter"))):
        match(db, league, *names, AT + timedelta(days=1))
    provider = Provider({"soccer_spl": 500, "soccer_epl": [event("Leeds", "Burnley", AT + timedelta(days=1), kalshi=(1.7, 3.8, 5.0))], "soccer_italy_serie_a": []})
    done = await pm.run_pass(db, client(db, provider, monthly_credit_budget=1), at=AT, cfg=CFG)
    assert provider.asked == ["soccer_spl", "soccer_epl"] and done.skipped == "budget", "one credit spent: the third is not asked for"
    rows = db.execute("SELECT sport_key, status, credits, error FROM market.prediction_reads ORDER BY id").fetchall()
    assert [r[:3] for r in rows] == [("soccer_spl", "failed", 0), ("soccer_epl", "ok", 1), ("soccer_italy_serie_a", "refused", 0)]
    assert rows[0][3] == "ProviderError: The Odds API: HTTP 500" and "budget" in rows[2][3] and all("k3y" not in str(r) and "http" not in str(r[3]).lower().replace(
        "http 500", "") for r in rows)


async def test_the_tables_take_no_change(db: psycopg.Connection[Any], seed: Seed) -> None:
    fid = match(db, 995910, "Hearts", "Hibernian", AT + timedelta(days=1))
    await pm.run_pass(db, client(db, Provider({"soccer_spl": [event("Hearts", "Hibernian", AT + timedelta(days=1), kalshi=(2.0, 3.4, 3.9))]})), at=AT, cfg=CFG)
    assert scalar(db.execute("SELECT count(*) FROM market.prediction_quotes WHERE fixture_id = %s", (fid,))) == 1
    for sql in ("UPDATE market.prediction_quotes SET home = 9", "DELETE FROM market.prediction_quotes", "UPDATE market.prediction_reads SET credits = 0",
                "DELETE FROM market.prediction_reads"):
        with pytest.raises(psycopg.errors.CheckViolation, match="append-only"), db.transaction():
            db.execute(sql)


async def test_the_comparison_reads_the_last_prices_before_kick_off_beside_the_houses_of_that_moment(db: psycopg.Connection[Any], seed: Seed) -> None:
    ko = AT + timedelta(days=1, hours=2)
    fid = match(db, 995910, "Hearts", "Hibernian", ko)
    for i, home in enumerate((2.0, 1.5)):  # the read of the day before and the one of the day
        provider = Provider({"soccer_spl": [event("Hearts", "Hibernian", ko, kalshi=(home, 3.6, 5.0))]})
        await pm.run_pass(db, client(db, provider), at=AT + timedelta(days=i), cfg=CFG)
    for k in range(3):
        house = scalar(db.execute("INSERT INTO market.bookmakers (provider_bookmaker_id, name) VALUES (%s, %s) RETURNING id", (995910 + k, f"H{k}")))
        for selection, odds in (("Home", 1.6), ("Draw", 3.7), ("Away", 4.6)):
            for at, o in ((AT + timedelta(hours=20), odds), (AT + timedelta(days=1, hours=1), 9.0)):  # the second after the read: not known then
                db.execute("INSERT INTO market.odds_snapshots (fixture_id, bookmaker_id, market_key, selection, line, odds_decimal, source, captured_at, minutes_to_ko, "
                           "payload_hash) VALUES (%s, %s, '1X2', %s, 0, %s, 'prematch', %s, 100, %s)", (fid, house, selection, o, at, seed.payload_hash))
    db.execute("UPDATE core.fixtures SET status_group = 'finished', status_short = 'FT' WHERE id = %s", (fid,))
    db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, ft_goals_home, ft_goals_away) VALUES (%s, 2, 1, 2, 1)", (fid,))
    with db.cursor(row_factory=dict_row) as cur:
        (row,) = cur.execute(tool.LAST_SQL, {"since": AT, "until": ko + timedelta(days=1)}).fetchall()
        reads = cur.execute(tool.READS_SQL, {"since": AT}).fetchall()
        quotes = cur.execute(tool.QUOTES_SQL, {"since": AT}).fetchall()
    assert row["read_at"] == AT + timedelta(days=1) and [q["home"] for q in row["quotes"]] == ["1.500"], "the last read before kick-off"
    houses = tool.consensus(row["houses"])
    assert houses is not None and 0.5 < houses["home"] < 0.62 and tool.result(row["gh"], row["ga"]) == "home"
    assert [(r["sport_key"], r["reads"], r["matched"]) for r in reads] == [("soccer_spl", 2, 2)] and len(quotes) == 2
