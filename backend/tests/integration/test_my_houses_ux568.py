"""«Mis casas y mercados» (UX-568) over the real application and a migrated database, on the matches and the real answers of the odds explorer's tests.

* The board, asked with ``houses=true``, gives what every house pays for the line shown and what the markets pay for it after their fee; without it, as before.
* ``/odds/houses``: which houses and markets have each match still to start between two instants.
* Checking a parlay says what each house and each market pays for each leg, on the five and on the catalogue.
* A pick says the same of its one selection, to whom may see the pick and until its match starts.
* The markets a reader uses are kept beside their houses, in their order, and nobody clears them by accident."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest
from psycopg.types.json import Json

from fbi.api.cache import clear as clear_cache
from fbi.api.switches import EXCHANGES, MY_BOOKS
from fbi.core.clock import FrozenClock, set_clock
from fbi.core.config import reset_cache
from fbi.customer import favorites, privacy
from fbi.providers.exchanges.base import KNOWN_AS, Asked, Price, both, packed, result
from tests.integration import test_my_books_be132 as books_kept
from tests.integration import test_odds_explorer_api as explorer
from tests.integration.conftest import Seed
from tests.integration.helpers import scalar
from tests.integration.test_my_books_be132 import OTHER, READER, code
from tests.integration.test_odds_explorer_api import KO, NOW, World, board, client, get
from tests.integration.test_pick_states import PICK_COLS

pytestmark = pytest.mark.integration

world = explorer.world
kept_world = books_kept.world


@pytest.fixture(autouse=True)
def _clean() -> Iterator[None]:
    clear_cache()
    yield
    clear_cache()


def who_wins(home: str, draw: str, away: str) -> list[Price]:
    out: list[Price] = []
    for side, ask in (("Home", home), ("Draw", draw), ("Away", away)):
        out += result(Asked(Decimal(ask), Decimal(ask) - Decimal("0.02"), Decimal(900), Decimal(900)), "FT", side)
    return out


def trade(world: World, name: str, exchange: str, prices: list[Price], *, read_ago: timedelta = timedelta(minutes=10), apart: str | None = "0.02") -> None:
    body = packed(prices)
    world.db.execute("INSERT INTO market.exchange_book (fixture_id, exchange, ref, kickoff_at, read_at, prices, apart, main, body) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                     (world.fixtures[name], exchange, f"{exchange}-{name}", KO[name], NOW - read_ago, len(body["rows"]), apart, Json({}), Json(body)))


def row(page: dict[str, Any], world: World, name: str) -> dict[str, Any]:
    return next(r for r in page["rows"] if r["fixture_id"] == world.fixtures[name])


# ── Cuotas ──────────────────────────────────────────────────────────────────────────────────


def test_the_board_gives_what_every_house_pays_only_when_it_is_asked(world: World) -> None:
    c = client(world.db)
    plain = board(c)
    assert plain["exchanges"] == [] and all(r["books"] is None and r["exchanges"] is None for r in plain["rows"])
    page = board(c, houses=True)
    a = row(page, world, "A")
    assert len(a["books"]) == 10 and a["exchanges"] == []
    for n, selection in enumerate(a["selections"]):
        paid = {b["bookmaker_id"]: Decimal(b["odds"][n]) for b in a["books"] if b["odds"][n]}
        assert max(paid.values()) == Decimal(selection["best_odds"]) == paid[selection["bookmaker_id"]], "the best of them is the best the page shows"
    assert {b["bookmaker_id"] for r in page["rows"] for b in r["books"]} <= {b["id"] for b in page["bookmakers"]}, "every house has its name"
    assert [r["selections"] for r in page["rows"]] == [r["selections"] for r in plain["rows"]], "nothing else changes"


def test_a_market_is_beside_the_houses_after_its_fee_and_never_in_the_best_price(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    trade(world, "A", "kalshi", who_wins("0.50", "0.27", "0.26") + both(Asked(Decimal("0.52"), Decimal("0.50"), Decimal(900), Decimal(900)), "goals.total", "FT", "Over", "Under", line=Decimal("2.5")))
    trade(world, "B", "smarkets", who_wins("0.50", "0.27", "0.26"), read_ago=timedelta(days=2))
    trade(world, "C", "polymarket", who_wins("0.50", "0.27", "0.26"), apart="0.31")
    c = client(world.db)
    assert board(c, houses=True)["exchanges"] == [], "while they are off, nothing of them"
    monkeypatch.setenv(EXCHANGES, "on")
    clear_cache()
    page = board(c, houses=True)
    assert row(page, world, "A")["exchanges"] == [{"exchange": "kalshi", "odds": ["1.93", "3.52", "3.65"]}]
    assert row(page, world, "B")["exchanges"] == [], "its reading is two days old: here nothing would say so"
    assert row(page, world, "C")["exchanges"] == [], "far from the houses: another match, or its sides the wrong way round"
    assert page["exchanges"] == [{"key": "kalshi", "name": "Kalshi"}]
    assert row(page, world, "A")["selections"] == row(board(c), world, "A")["selections"]
    goals = row(board(c, houses=True, market="goals.total", line="2.5"), world, "A")
    assert [e["exchange"] for e in goals["exchanges"]] == ["kalshi"] and len(goals["exchanges"][0]["odds"]) == len(goals["selections"]) == 2
    other = row(board(c, houses=True, market="goals.total", line="1.5"), world, "A")
    assert other["exchanges"] == [], "it has the line of 2.5 alone"
    monkeypatch.setenv("FBI_EXCHANGE_KALSHI", "off")
    clear_cache()
    assert board(c, houses=True)["exchanges"] == []


# ── Partidos ────────────────────────────────────────────────────────────────────────────────


def test_which_houses_and_markets_have_each_match_of_a_day(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    trade(world, "A", "polymarket", who_wins("0.50", "0.27", "0.26"))
    monkeypatch.setenv(EXCHANGES, "on")
    c = client(world.db)
    window: dict[str, Any] = {"kickoff_after": (NOW - timedelta(hours=9)).isoformat(), "kickoff_before": (NOW + timedelta(hours=15)).isoformat()}
    said = get(c, "/api/v1/odds/houses", **window)["data"]
    by = {m["fixture_id"]: m for m in said["matches"]}
    assert set(by) == {world.fixtures["A"], world.fixtures["B"]}, "C starts after the window, D days later"
    a = by[world.fixtures["A"]]
    assert a["bookmakers"] == sorted(b["bookmaker_id"] for b in row(board(c, houses=True), world, "A")["books"]) and a["exchanges"] == ["polymarket"]
    assert by[world.fixtures["B"]]["exchanges"] == []
    assert {b["id"] for b in said["bookmakers"]} == {b for m in said["matches"] for b in m["bookmakers"]} and all(b["name"] for b in said["bookmakers"])
    assert said["exchanges"] == [{"key": "polymarket", "name": "Polymarket"}]
    later = get(c, "/api/v1/odds/houses", kickoff_after=(KO["A"] + timedelta(minutes=1)).isoformat(), kickoff_before=window["kickoff_before"])["data"]
    assert [m["fixture_id"] for m in later["matches"]] == [world.fixtures["B"]]
    # tomorrow, asked today: its first match starts with the day, and what was read ten minutes ago is not late for being asked about tomorrow
    first = get(c, "/api/v1/odds/houses", kickoff_after=KO["A"].isoformat(), kickoff_before=window["kickoff_before"])["data"]
    assert [(m["fixture_id"], m["exchanges"]) for m in first["matches"] if m["fixture_id"] == world.fixtures["A"]] == [(world.fixtures["A"], ["polymarket"])]
    nothing = get(c, "/api/v1/odds/houses", kickoff_after=(NOW - timedelta(days=9)).isoformat(), kickoff_before=(NOW - timedelta(days=8)).isoformat())
    assert nothing["status"] == "empty" and nothing["data"]["matches"] == [], "a day that is over"
    for before in (NOW - timedelta(hours=10), NOW + timedelta(days=9)):
        get(c, "/api/v1/odds/houses", status=422, kickoff_after=window["kickoff_after"], kickoff_before=before.isoformat())


# ── Mi parlay ───────────────────────────────────────────────────────────────────────────────


def test_a_parlay_says_what_each_house_and_each_market_pays_for_each_leg(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_ODDS_BOOK", "1")
    monkeypatch.setenv("FBI_ODDS_BOOK_REFRESH", "1")
    monkeypatch.setenv(EXCHANGES, "on")
    reset_cache()
    trade(world, "A", "kalshi", who_wins("0.50", "0.27", "0.26"))
    c = client(world.db)
    page = board(c, houses=True)
    ids = {int(p): int(i) for p, i in world.db.execute("SELECT provider_bookmaker_id, id FROM market.bookmakers").fetchall()}
    a, last = row(page, world, "A"), row(page, world, "C")
    body = {"legs": [{"fixture_id": world.fixtures["A"], "market_key": "1X2", "selection": "Home", "line": "0"},
                     {"fixture_id": world.fixtures["C"], "market_key": "1X2", "selection": "Draw", "line": "0"}]}
    r = c.post("/api/v1/me/parlays/validate", json=body)
    assert r.status_code == 200, r.text
    said = r.json()["data"]
    want = {ids[b["bookmaker_id"]]: [b["odds"][0], None] for b in a["books"]}
    for b in last["books"]:
        want.setdefault(ids[b["bookmaker_id"]], [None, None])[1] = b["odds"][1]
    got = {h["bookmaker_id"]: h["odds"] for h in said["houses"]}
    assert {k: [None if o is None else Decimal(o) for o in v] for k, v in got.items()} == {k: [None if o is None else Decimal(o) for o in v] for k, v in want.items()}
    assert [h["name"].lower() for h in said["houses"]] == sorted(h["name"].lower() for h in said["houses"])
    assert said["exchanges"] == [{"key": "kalshi", "name": "Kalshi", "odds": ["1.93", None]}]
    reset_cache()


# ── un pick ─────────────────────────────────────────────────────────────────────────────────


def a_pick(world: World, seed: Seed, name: str, status: str) -> int:
    """A pick of «Away» in a match of the explorer, as the pipeline leaves it."""
    known = NOW - timedelta(days=1)
    prediction = scalar(world.db.execute(
        "INSERT INTO models.predictions (fixture_id, model_version_id, market_key, selection, p_raw, p_calibrated, p_lo, p_hi, feature_set_hash, data_cutoff_ts) "
        "VALUES (%s, %s, '1X2', 'Away', 0.50, 0.50, 0.45, 0.55, 'b3', %s) RETURNING id", (world.fixtures[name], seed.model_version_id, known)))
    candidate = scalar(world.db.execute(
        "INSERT INTO picks.pick_candidates (run_id, fixture_id, prediction_id, market_key, selection, bookmaker_id, market_odds, p_calibrated, p_market_fair, edge, "
        "price_edge, ev, ev_adjusted, decision) VALUES (%s, %s, %s, '1X2', 'Away', %s, 2.30, 0.50, 0.43, 0.07, 0.08, 0.15, 0.10, 'selected') RETURNING id",
        (seed.run_id, world.fixtures[name], prediction, seed.bookmaker_id)))
    pick = scalar(world.db.execute(
        f"INSERT INTO picks.picks ({PICK_COLS}) VALUES (%s, %s, '1X2', 'Away', %s, 'b3', %s, 'shadow-rule-v2', 'b3', %s, 2.30, %s, 0.50, 0.50, 0.45, 0.55, 0.43, 2.0, "
        "0.07, 0.08, 0.15, 0.10, 0.11, 1, '{}') RETURNING id",
        (candidate, world.fixtures[name], seed.model_version_id, known, seed.bookmaker_id, known)))
    if status != "shadow":
        world.db.execute("UPDATE picks.picks SET status = %s, qualification = '{\"qualified\": true}'::jsonb WHERE id = %s", (status, pick))
    return int(pick)


def test_what_each_house_and_each_market_pays_now_for_a_pick(world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_ODDS_BOOK", "1")
    monkeypatch.setenv("FBI_ODDS_BOOK_REFRESH", "1")
    monkeypatch.setenv(EXCHANGES, "on")
    reset_cache()
    trade(world, "A", "kalshi", who_wins("0.50", "0.27", "0.26"))
    pick, hidden = a_pick(world, seed, "A", "qualified"), a_pick(world, seed, "C", "shadow")
    c = client(world.db)
    said = get(c, f"/api/v1/picks/{pick}/houses")["data"]
    ids = {int(p): int(i) for p, i in world.db.execute("SELECT provider_bookmaker_id, id FROM market.bookmakers").fetchall()}
    want = {ids[b["bookmaker_id"]]: Decimal(b["odds"][2]) for b in row(board(c, houses=True), world, "A")["books"] if b["odds"][2]}
    assert {h["bookmaker_id"]: Decimal(h["odds"]) for h in said["houses"]} == want and all(h["name"] for h in said["houses"])
    assert said["exchanges"] == [{"key": "kalshi", "name": "Kalshi", "odds": "3.65"}] and said["pick_id"] == pick
    # as its explanation: a pick a reader may not see is not found, and only the owner asks for the preview
    for reader, params, status in ((c, {}, 404), (c, {"preview": "shadow"}, 403), (client(world.db, "SUPER_ADMIN"), {"preview": "shadow"}, 200)):
        get(reader, f"/api/v1/picks/{hidden}/houses", status=status, **params)
    get(c, "/api/v1/picks/999999999/houses", status=404)
    # once its match starts, nothing can be bought at those prices
    clear_cache()
    set_clock(FrozenClock(KO["A"] + timedelta(minutes=1)))
    after = get(c, f"/api/v1/picks/{pick}/houses")
    assert after["status"] == "empty" and after["data"] == {"pick_id": pick, "houses": [], "exchanges": []}
    reset_cache()


# ── Perfil ──────────────────────────────────────────────────────────────────────────────────


def test_the_list_of_markets_is_the_one_prices_are_read_from() -> None:
    assert {k: name for k, (name, _) in KNOWN_AS.items()} == favorites.EXCHANGES


def test_the_markets_a_reader_uses_are_kept_beside_their_houses(kept_world: books_kept.World, migrated_database: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(MY_BOOKS, "1")
    monkeypatch.setenv(EXCHANGES, "on")
    reader = books_kept.client(READER)

    def save(**body: Any) -> Any:
        return reader.put("/api/v1/me/favorites", json={"leagues": [], "teams": [], **body})

    options = reader.get("/api/v1/me/favorites/options").json()
    assert options["exchanges"] == [{"key": k, "name": n, "kind": kind} for k, (n, kind) in KNOWN_AS.items()]
    assert all(b["licensed"] is False for b in options["bookmakers"] if b["id"] in kept_world.houses.values()), "none of the invented ones is in Coljuegos' list"
    saved = save(exchanges=["smarkets", "kalshi"], bookmakers=[kept_world.houses["uno"]], catalog_markets=[])
    assert saved.status_code == 200, saved.text
    assert [e["key"] for e in saved.json()["exchanges"]] == ["smarkets", "kalshi"] and saved.json()["catalog_markets"] == [], "in the reader's order, and not a market to read"
    assert [e["key"] for e in save(bookmakers=[]).json()["exchanges"]] == ["smarkets", "kalshi"], "a save that leaves them out keeps them"
    assert save(exchanges=["betfair"]).status_code == 422
    monkeypatch.setenv("FBI_EXCHANGE_KALSHI", "off")
    refused = save(exchanges=["kalshi", "smarkets", "polymarket"])
    assert refused.status_code == 200, "one already kept never blocks a save"
    assert [e["key"] for e in refused.json()["exchanges"]] == ["smarkets", "polymarket"], "and it is not named while it is left out"
    assert [e["key"] for e in save(exchanges=["polymarket"]).json()["exchanges"]] == ["polymarket"]
    monkeypatch.setenv("FBI_EXCHANGE_KALSHI", "on")
    assert [e["key"] for e in reader.get("/api/v1/me/favorites").json()["exchanges"]] == ["kalshi", "polymarket"], "the one the page did not name was not taken away"
    other = books_kept.client(OTHER)
    monkeypatch.setenv("FBI_EXCHANGE_KALSHI", "off")
    r = other.put("/api/v1/me/favorites", json={"leagues": [], "teams": [], "exchanges": ["kalshi"]})
    assert r.status_code == 422 and code(r) == "unknown_exchange", "a new one has to be one that is shown"
    monkeypatch.setenv(EXCHANGES, "off")
    assert reader.get("/api/v1/me/favorites").json()["exchanges"] == [] == reader.get("/api/v1/me/favorites/options").json()["exchanges"]
    assert save(exchanges=[]).status_code == 200
    monkeypatch.setenv(EXCHANGES, "on")
    monkeypatch.setenv("FBI_EXCHANGE_KALSHI", "on")
    assert len(reader.get("/api/v1/me/favorites").json()["exchanges"]) == 2, "with the markets off a save leaves them as they are"
    with psycopg.connect(migrated_database) as conn:
        document = privacy.export(conn, kept_world.users[READER])
    assert [(x["kind"], x["name"]) for x in document["favorites"]] == [("catalog", "Kalshi"), ("catalog", "Polymarket")]
    assert save(exchanges=[]).json()["exchanges"] == []
