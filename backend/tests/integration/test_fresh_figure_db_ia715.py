"""The shadow version of the page's figure with the prices in force (IA-715), on a real database: the same model and the same calibrator as ``forecast-v1``, with what the houses say now
where they were asked after the last capture; ``forecast-v1`` is written as always, and a failure of the shadow costs it nothing."""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest
from psycopg.types.json import Json

from fbi.core.config import settings
from fbi.forecasting import fresh
from fbi.forecasting import match_forecast as mf
from fbi.market import core_now
from fbi.odds.quote_taxonomy import sync_definitions
from fbi.research import fresh_figure as ff
from tests.integration.conftest import Seed
from tests.integration.helpers import scalar
from tests.integration.test_match_forecast import AT, World, world  # noqa: F401

pytestmark = pytest.mark.integration

NEAR = AT + timedelta(hours=5)
ASKED = AT - timedelta(minutes=20)
CAPTURE = AT - timedelta(hours=2)
BETS = {"1X2": 1, "OU": 5}
NOW: dict[str, dict[str, float]] = {"1X2": {"Home": 0.395, "Draw": 0.285, "Away": 0.320}, "OU": {"Over": 0.465, "Under": 0.535}}
"""What the houses say now, without their margin, as the book of current prices keeps it."""


def asked(db: psycopg.Connection[Any], seed: Seed, fid: int, *, at: datetime = ASKED, houses: int = 3, said: dict[str, dict[str, float]] = NOW) -> None:
    """The book's rows of a match (``fbi.odds.book``): each price by the number the provider knows its house by, and ``p`` where three houses price the whole line."""
    sync_definitions(db, names={})
    ids = [int(r[0]) for r in db.execute("SELECT provider_bookmaker_id FROM market.bookmakers ORDER BY id").fetchall()]
    for n in range(houses - len(ids)):
        ids.append(int(scalar(db.execute("INSERT INTO market.bookmakers (provider_bookmaker_id, name) VALUES (%s, %s) RETURNING provider_bookmaker_id", (88_000 + n, f"Casa {n}")))))
    for market, outcomes in said.items():
        line = 2.5 if market == "OU" else None
        sels = [{"sel": s, "line": line, "odds": {str(b): round(0.95 / p, 2) for b in ids[:houses]}, "p": p if houses >= 3 else None} for s, p in outcomes.items()]
        definition = scalar(db.execute("SELECT id FROM market.market_definitions WHERE provider = 'api-football' AND scope = 'prematch' AND provider_bet_id = %s", (BETS[market],)))
        db.execute("INSERT INTO market.book_current (fixture_id, definition_id, kickoff_at, captured_at, checked_at, in_force_since, payload_hash, builder_version, summary) "
                   "VALUES (%s, %s, %s, %s, %s, %s, %s, 'test', %s)",
                   (fid, definition, NEAR, at, at, at, seed.payload_hash, Json({"v": 1, "books": houses, "main": None, "lines": [{"line": line, "sels": sels}]})))


@pytest.fixture()
def near(world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch) -> int:  # noqa: F811
    """A match of this evening with its model, its champions and the capture of two hours ago."""
    monkeypatch.setenv(fresh.SWITCH, "shadow")
    monkeypatch.setattr(settings.odds, "odds_book", "1")
    monkeypatch.setattr(settings.odds, "odds_book_refresh", "1")
    fid = world.fixture(NEAR)
    world.predict_all(fid, "dixon_coles")
    for market in ("1X2", "OU"):
        world.champion(market, "dixon_coles", "logit2", {"a": 0.0, "b": -0.2, "c": 1.2})
    world.consensus(fid, "1X2", "0", {"Home": 0.50, "Draw": 0.27, "Away": 0.23}, as_of=CAPTURE)
    world.consensus(fid, "OU", "2.5", {"Over": 0.56, "Under": 0.44}, as_of=CAPTURE)
    return fid


def figures(w: World, fid: int, version: str) -> dict[tuple[str, str], dict[str, Any]]:
    return {(r["market_key"], r["selection"]): r for r in w.stored(fid) if r["version"] == version}


def test_it_is_the_same_sum_with_what_the_houses_say_now(world: World, seed: Seed, near: int) -> None:  # noqa: F811
    asked(world.db, seed, near)
    report = world.write(near)
    page, now = figures(world, near, mf.VERSION), figures(world, near, fresh.SHADOW_VERSION)
    assert report.fresh is not None and report.fresh_error is None and report.fresh.targets == 1 and set(page) == set(now)
    home, was = now["1X2", "Home"], page["1X2", "Home"]
    assert (home["p_model"], home["calibrator_id"], home["model_version_id"]) == (was["p_model"], was["calibrator_id"], was["model_version_id"])
    assert (was["p_market_used"], was["market_as_of"], home["p_market_used"], home["market_as_of"]) == (Decimal("0.5"), CAPTURE, Decimal("0.395"), ASKED)
    assert home["p"] < was["p"] and now["OU", "Over"]["p"] < page["OU", "Over"]["p"] and float(sum(now["1X2", s]["p"] for s in ("Home", "Draw", "Away"))) == pytest.approx(1, abs=1e-5)
    assert now["BTTS", "Yes"]["p"] == page["BTTS", "Yes"]["p"], "nobody asked about it: as the page's"
    again = world.write(near, AT + timedelta(minutes=30))
    assert again.fresh is not None and again.fresh.markets_written == 0, "nothing moved, nothing is written again"


@pytest.mark.parametrize("case", ["antes de la captura", "dos casas", "después de la pasada"])
def test_it_is_the_capture_s_when_the_prices_of_now_are_not_newer_or_are_of_two_houses(world: World, seed: Seed, near: int, case: str) -> None:  # noqa: F811
    when = {"antes de la captura": CAPTURE - timedelta(hours=1), "después de la pasada": AT + timedelta(minutes=1)}.get(case, ASKED)
    asked(world.db, seed, near, at=when, houses=2 if case == "dos casas" else 3)
    world.write(near)
    page, now = figures(world, near, mf.VERSION), figures(world, near, fresh.SHADOW_VERSION)
    assert set(now) == set(page) and all((now[k]["p"], now[k]["market_as_of"]) == (page[k]["p"], page[k]["market_as_of"]) for k in page), case


def test_it_is_for_the_matches_of_the_next_day_and_only_with_the_switch(world: World, seed: Seed, near: int, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    far = world.fixture(AT + timedelta(hours=30))
    world.predict_all(far, "dixon_coles")
    asked(world.db, seed, near)
    report = world.write([near, far])
    assert report.fresh is not None and report.fresh.targets == 1 and figures(world, far, mf.VERSION) and not figures(world, far, fresh.SHADOW_VERSION)
    monkeypatch.setenv(fresh.SWITCH, "off")
    other = world.fixture(NEAR)
    world.predict_all(other, "dixon_coles")
    assert world.write(other).fresh is None and figures(world, other, mf.VERSION) and not figures(world, other, fresh.SHADOW_VERSION)


def test_a_failure_of_the_shadow_costs_the_page_nothing(world: World, near: int, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    def boom(*a: object, **k: object) -> None:
        raise RuntimeError("boom")

    monkeypatch.setattr(core_now, "best_now", boom)
    report = world.write(near)
    assert report.fresh is None and report.fresh_error is not None and "boom" in report.summary()
    assert figures(world, near, mf.VERSION) and not figures(world, near, fresh.SHADOW_VERSION)


def test_after_the_match_the_last_figure_of_each_before_the_kick_off_is_compared_and_none_of_after(world: World, seed: Seed, near: int) -> None:  # noqa: F811
    world.write(near)
    asked(world.db, seed, near, at=AT + timedelta(hours=3))
    world.write(near, AT + timedelta(hours=3, minutes=5))
    said = figures(world, near, fresh.SHADOW_VERSION)
    page = figures(world, near, mf.VERSION)
    world.write(near, NEAR + timedelta(minutes=5))
    late = figures(world, near, mf.VERSION)["1X2", "Home"]
    assert late["known_at"] > NEAR and late["calibration"] == "UNCALIBRATED", "a row of after the kick-off, that is nobody's figure of before"
    since, until = AT - timedelta(days=1), AT + timedelta(days=1)
    assert ff.read(world.db, since=since, until=until) == [], "it has not been played"
    world.db.execute("UPDATE core.fixtures SET status_group = 'finished', status_short = 'FT' WHERE id = %s", (near,))
    world.db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, settled_at) VALUES (%s, 1, 2, %s)", (near, NEAR + timedelta(hours=2)))
    found = {p.market[0]: p for p in ff.read(world.db, since=since, until=until)}
    assert set(found) == {"1X2", "OU"} and (found["1X2"].outcome, found["OU"].outcome) == ("Away", "Over")
    who = found["1X2"]
    assert who.page["Home"] == pytest.approx(float(page["1X2", "Home"]["p"])) and who.fresh["Away"] == pytest.approx(float(said["1X2", "Away"]["p"]))
    assert who.fell["Home"] == pytest.approx(0.50 - 0.395) and who.gain < 0, "the away side came up, and it won"
    assert ff.progress(list(found.values()))["matches"] == 1 and ff.judge(list(found.values()))["verdict"] == "sin_muestra"
