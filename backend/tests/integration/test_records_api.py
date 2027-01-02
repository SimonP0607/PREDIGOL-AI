"""The records API over HTTP: a user saves a pick, builds a parlay, reads the history; the day's
board answers honestly; the shadow preview stays the owner's. Committed in 2033 and removed."""

from __future__ import annotations

import dataclasses
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from fbi.core.clock import FrozenClock, SystemClock, set_clock
from fbi.core.config import reset_cache
from tests.integration.conftest import Seed
from tests.integration.helpers import scalar
from tests.integration.signed_in import SAME_SITE, principal

NOW = datetime(2033, 9, 1, 15, tzinfo=UTC)


@pytest.fixture()
def world(migrated_database: str, seed: Seed) -> Iterator[dict[str, Any]]:
    ids: dict[str, Any] = {"fixtures": [], "teams": []}
    with psycopg.connect(migrated_database, autocommit=True) as conn, conn.cursor() as cur:
        cur.execute("INSERT INTO auth.users (email, display_name, password_hash, timezone) VALUES "
                    "('records-api@test.local', 'Records API', '$argon2id$x', 'America/Bogota') RETURNING id")
        ids["user"] = scalar(cur)
        cur.execute("INSERT INTO core.competitions (provider_league_id, name, type, entity_scope, competition_type, "
                    "is_tracked) VALUES (97501, 'Records League', 'league', 'club', 'domestic_league', true) "
                    "RETURNING id")
        ids["competition"] = scalar(cur)
        cur.execute("INSERT INTO core.competition_seasons (competition_id, season, is_current) VALUES (%s, 2033, true) "
                    "RETURNING id", (ids["competition"],))
        season = scalar(cur)
        for n in range(2):
            teams = []
            for side in (0, 1):
                cur.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (%s, %s) RETURNING id",
                            (975000 + 2 * n + side, f"R{n}-{side}"))
                teams.append(scalar(cur))
            ids["teams"].extend(teams)
            cur.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, "
                        "away_team_id, kickoff_at) VALUES (%s, %s, %s, %s, %s) RETURNING id",
                        (7350100 + n, season, teams[0], teams[1], NOW + timedelta(hours=5 + n)))
            fid = scalar(cur)
            ids["fixtures"].append(fid)
            for sel, odds in (("Home", "2.20"), ("Draw", "3.30"), ("Away", "3.40")):
                cur.execute("INSERT INTO market.market_consensus (fixture_id, market_key, selection, line, as_of, "
                            "devig_method, p_fair, n_bookmakers, overround, best_odds, best_bookmaker_id) VALUES "
                            "(%s, '1X2', %s, 0, %s, 'shin', 0.33, 4, 0.05, %s, %s)",
                            (fid, sel, NOW - timedelta(minutes=20), odds, seed.bookmaker_id))
    mp = pytest.MonkeyPatch()
    mp.setenv("FBI_DATABASE_URL", migrated_database.replace("postgresql://", "postgresql+psycopg://"))
    reset_cache()
    set_clock(FrozenClock(NOW))
    yield ids
    set_clock(SystemClock())
    mp.undo()
    reset_cache()
    with psycopg.connect(migrated_database, autocommit=True) as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM auth.users WHERE id = %s", (ids["user"],))
        cur.execute("DELETE FROM market.market_consensus WHERE fixture_id = ANY(%s)", (ids["fixtures"],))
        cur.execute("DELETE FROM core.fixtures WHERE id = ANY(%s)", (ids["fixtures"],))
        cur.execute("DELETE FROM core.teams WHERE id = ANY(%s)", (ids["teams"],))
        cur.execute("DELETE FROM core.competition_seasons WHERE competition_id = %s", (ids["competition"],))
        cur.execute("DELETE FROM core.competitions WHERE id = %s", (ids["competition"],))


def client_for(user_id: int, role: str = "USER", headers: dict[str, str] | None = None) -> TestClient:
    from fbi.api.app import create_app
    from fbi.api.security import optional_principal

    app = create_app()
    who = dataclasses.replace(principal(role, user_id=user_id), timezone="America/Bogota")
    app.dependency_overrides[optional_principal] = lambda: who
    return TestClient(app, headers=SAME_SITE if headers is None else headers)


def test_a_user_saves_builds_and_reads_back(world: dict[str, Any]) -> None:
    c = client_for(world["user"])
    f1, f2 = world["fixtures"]
    res = c.post("/api/v1/me/picks", json={"fixture_id": f1, "market_key": "1X2", "selection": "Home",
                                           "user_odds": "2.25"})
    assert res.status_code == 201, res.text
    saved_id = res.json()["data"]["id"]
    assert c.post("/api/v1/me/picks", json={"fixture_id": f1, "market_key": "1X2",
                                            "selection": "Home"}).status_code == 409
    assert c.post("/api/v1/me/picks", json={"fixture_id": f1, "market_key": "1X2",
                                            "selection": "home"}).status_code == 422
    listed = c.get("/api/v1/me/picks").json()["data"]
    assert [p["id"] for p in listed] == [saved_id]
    assert listed[0]["snapshot"]["price"]["odds"] == "2.200" and listed[0]["user_odds"] == "2.250"

    check = c.post("/api/v1/me/parlays/validate", json={"legs": [
        {"fixture_id": f1, "market_key": "1X2", "selection": "Home"},
        {"fixture_id": f1, "market_key": "1X2", "selection": "Draw"}]}).json()["data"]
    assert check["ok"] is False and check["errors"] == [{"code": "contradictory_same_match", "leg": 2, "with": 1}]
    built = c.post("/api/v1/me/parlays", json={"name": "Dos", "legs": [
        {"fixture_id": f1, "market_key": "1X2", "selection": "Home"},
        {"fixture_id": f2, "market_key": "1X2", "selection": "Away"}]})
    assert built.status_code == 201 and built.json()["data"]["combined_odds"] == "7.480"
    parlays = c.get("/api/v1/me/parlays").json()["data"]
    assert len(parlays) == 1 and parlays[0]["status"] == "READY" and len(parlays[0]["legs"]) == 2

    hist = c.get("/api/v1/me/history", params={"period": "today"}).json()
    assert hist["data"]["groups"]["my_picks"]["pending"] == 1
    assert hist["data"]["groups"]["my_parlays"]["total"] == 1
    assert hist["data"]["timezone"] == "America/Bogota"

    board = c.get("/api/v1/daily").json()
    assert board["data"]["source"] == "qualified" and board["data"]["evaluation_mode"] is False
    assert c.get("/api/v1/daily", params={"preview": "shadow"}).status_code == 403
    assert c.get("/api/v1/me/history", params={"preview": "shadow"}).status_code == 403

    assert c.patch(f"/api/v1/me/picks/{saved_id}", json={"user_odds": "2.40"}).status_code == 204
    assert c.get("/api/v1/me/picks").json()["data"][0]["user_odds"] == "2.400"
    assert c.patch(f"/api/v1/me/picks/{saved_id}", json={"user_odds": "0.9"}).status_code == 422
    assert c.delete(f"/api/v1/me/picks/{saved_id}").status_code == 204
    assert c.get("/api/v1/me/picks").json()["data"] == []

    parlay_id = parlays[0]["id"]
    assert client_for(999999).delete(f"/api/v1/me/parlays/{parlay_id}").status_code == 422, "not theirs"
    assert c.delete(f"/api/v1/me/parlays/{parlay_id}").status_code == 204
    assert c.get("/api/v1/me/parlays").json()["data"] == []


def test_after_kickoff_a_pick_and_a_parlay_are_history(world: dict[str, Any]) -> None:
    c = client_for(world["user"])
    f1, f2 = world["fixtures"]
    saved = c.post("/api/v1/me/picks", json={"fixture_id": f1, "market_key": "1X2", "selection": "Away"})
    built = c.post("/api/v1/me/parlays", json={"legs": [
        {"fixture_id": f1, "market_key": "1X2", "selection": "Draw"},
        {"fixture_id": f2, "market_key": "1X2", "selection": "Draw"}]})
    assert saved.status_code == 201 and built.status_code == 201
    set_clock(FrozenClock(NOW + timedelta(hours=5, minutes=1)))  # f1 has kicked off
    later = client_for(world["user"])
    pick_id, parlay_id = saved.json()["data"]["id"], built.json()["data"]["id"]
    assert later.patch(f"/api/v1/me/picks/{pick_id}", json={"user_odds": "3.10"}).status_code == 422
    assert later.delete(f"/api/v1/me/picks/{pick_id}").status_code == 422
    assert later.delete(f"/api/v1/me/parlays/{parlay_id}").status_code == 422


def test_a_leg_at_an_outlier_price_is_refused(world: dict[str, Any], migrated_database: str, seed: Seed) -> None:
    """Plan Cuotas, ola 0 (E2): a best price more than 25% above its fair price (the value gate's ``max_price_edge``; «atípico»
    on the Cuotas page) is one book's stale or mistaken quote, so the server refuses it as a leg - judged on the newest
    consensus, whatever odds the request brings - and takes the leg again once the price comes back."""
    c = client_for(world["user"])
    f1, f2 = world["fixtures"]
    legs = [{"fixture_id": f1, "market_key": "1X2", "selection": "Home"},
            {"fixture_id": f2, "market_key": "1X2", "selection": "Away", "odds": "3.40"}]

    def priced(odds: str, minutes_ago: int) -> None:
        with psycopg.connect(migrated_database, autocommit=True) as conn:
            conn.execute("INSERT INTO market.market_consensus (fixture_id, market_key, selection, line, as_of, devig_method, "
                         "p_fair, n_bookmakers, overround, best_odds, best_bookmaker_id) VALUES "
                         "(%s, '1X2', 'Away', 0, %s, 'shin', 0.33, 4, 0.05, %s, %s)",
                         (f2, NOW - timedelta(minutes=minutes_ago), odds, seed.bookmaker_id))

    priced("4.00", 10)  # 4.00 x 0.33 - 1 = +32 %: past the 25 % an honest price reaches
    check = c.post("/api/v1/me/parlays/validate", json={"legs": legs}).json()["data"]
    assert check["ok"] is False and check["errors"] == [{"code": "outlier_price", "leg": 2}]
    assert check["legs"][1]["price"]["odds"] == "4.000", "the leg still says which price was refused"
    built = c.post("/api/v1/me/parlays", json={"legs": legs})
    assert built.status_code == 422 and built.json()["error"]["code"] == "invalid_parlay", built.text
    assert "outlier_price" in built.json()["error"]["message"]
    assert c.get("/api/v1/me/parlays").json()["data"] == [], "nothing stored"

    priced("3.75", 5)  # 3.75 x 0.33 - 1 = +23.75 %: high, but under the limit
    check = c.post("/api/v1/me/parlays/validate", json={"legs": legs}).json()["data"]
    assert check["ok"] is True and check["errors"] == []
    assert c.post("/api/v1/me/parlays", json={"legs": legs}).status_code == 201


def test_a_selection_already_in_others_of_the_open_parlays_is_told(world: dict[str, Any], migrated_database: str) -> None:
    """IA-729. If it fails all of them are lost at once: told from two others on, once - the one in the most of them -, to the one whose parlays they are and only while they are open."""
    c = client_for(world["user"])
    f1, f2 = world["fixtures"]
    home, draw, away = ({"fixture_id": f1, "market_key": "1X2", "selection": x} for x in ("Home", "Draw", "Away"))
    over = {"fixture_id": f2, "market_key": "1X2", "selection": "Home"}

    def told(*legs: dict[str, Any], by: TestClient = c) -> list[dict[str, Any]]:
        answer = by.post("/api/v1/me/parlays/validate", json={"legs": list(legs)}).json()["data"]
        assert answer["ok"] is True, answer["errors"]
        return [w for w in answer["warnings"] if w["code"] == "repeated_selection"]

    def build(*legs: dict[str, Any]) -> int:
        made = c.post("/api/v1/me/parlays", json={"legs": list(legs)})
        assert made.status_code == 201 and "repeated_selection" not in made.text, "what is kept of a parlay is of the parlay alone"
        return int(made.json()["data"]["id"])

    first = build(home, over)
    assert told(home, over) == [], "one other is not worth a word"
    build(home, over)
    build(draw, over)
    assert told(away, over) == [{"code": "repeated_selection", "leg": 2, "parlays": 3}]
    assert told(home, over) == [{"code": "repeated_selection", "leg": 2, "parlays": 3}], "one line: the selection in the most of them, and not the home win that is in two"
    assert told(home, over, by=client_for(999999)) == []
    with psycopg.connect(migrated_database, autocommit=True) as conn:
        conn.execute("UPDATE picks.user_parlays SET status = 'LOST', profit_units = -1, settled_at = now() WHERE id = %s", (first,))
    assert told(home, over) == [{"code": "repeated_selection", "leg": 2, "parlays": 2}], "one that ended has nothing left to lose"


def test_writes_need_the_same_site_header_and_touch_only_the_users_own(world: dict[str, Any]) -> None:
    bare = client_for(world["user"], headers={})
    f1 = world["fixtures"][0]
    assert bare.post("/api/v1/me/picks", json={"fixture_id": f1, "market_key": "1X2",
                                               "selection": "Home"}).status_code == 403
    owner = client_for(world["user"])
    saved = owner.post("/api/v1/me/picks", json={"fixture_id": f1, "market_key": "1X2", "selection": "Draw"})
    other = client_for(999999)
    assert other.delete(f"/api/v1/me/picks/{saved.json()['data']['id']}").status_code == 422
    assert other.get("/api/v1/me/picks").json()["data"] == []


def _corner_book(quotes_at: datetime) -> Any:
    from decimal import Decimal
    from types import SimpleNamespace

    from fbi.odds.quote_current import CurrentQuote

    def q(book: int, sel: str) -> CurrentQuote:
        return CurrentQuote(bookmaker_id=book, bookmaker=f"Casa {book}", bet_id=45, family="corners", period="FT",
                            subject="match", kind="over_under", has_line=True, market_key=None,
                            provider_name="Corners Over Under", selection=sel, line=Decimal("9.5"),
                            odds=Decimal("1.90"), captured_at=quotes_at, since=quotes_at)

    return SimpleNamespace(quotes=[q(b, s) for b in (1, 2, 3) for s in ("Over", "Under")])


def test_a_catalogue_market_goes_in_a_parlay_only_with_its_switch(world: dict[str, Any],
                                                                  monkeypatch: pytest.MonkeyPatch) -> None:
    """Plan EA, EA-501: a corners leg is refused while FBI_PARLAY_MARKETS_V2 is off and taken, with its rule, once on."""
    f1, f2 = world["fixtures"]
    monkeypatch.setattr("fbi.market.in_force.book", lambda conn, fid: _corner_book(NOW - timedelta(minutes=10)))
    legs = [{"fixture_id": f1, "market_key": "1X2", "selection": "Home"},
            {"fixture_id": f2, "market_key": "corners_over_under.FT.match", "selection": "Over", "line": "9.5"}]
    c = client_for(world["user"])
    off = c.post("/api/v1/me/parlays/validate", json={"legs": legs}).json()["data"]
    assert off["ok"] is False and off["errors"][0]["code"] == "invalid_selection"
    monkeypatch.setenv("FBI_PARLAY_MARKETS_V2", "on")
    reset_cache()
    bare = c.post("/api/v1/me/parlays/validate", json={"legs": legs}).json()["data"]
    assert bare["ok"] is False, "a season without corners recorded never takes a corners leg (decision of 19-nov-2026)"
    from types import SimpleNamespace
    monkeypatch.setattr("fbi.market.settle_coverage.SeasonCoverage.of_fixture",
                        classmethod(lambda cls, conn, fid: SimpleNamespace(covered=lambda rule: True)))
    on = c.post("/api/v1/me/parlays/validate", json={"legs": legs}).json()["data"]
    assert on["ok"] is True, on
    built = c.post("/api/v1/me/parlays", json={"name": "Córners", "legs": legs})
    assert built.status_code == 201, built.text
    assert built.json()["data"]["combined_odds"] == "4.180"
    assert c.post("/api/v1/me/parlays/validate", json={"legs": [
        legs[0], {**legs[1], "line": "9.25"}]}).json()["data"]["ok"] is False
