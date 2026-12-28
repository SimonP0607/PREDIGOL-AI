"""UX-504 on a real database: PrediGol's number under a price (C-14, Mercados) is the one the page of the match states. The marks read ``forecast-v1``
alone, so since the stable seal reaches readers (IA-404, 17-dec-2026) Mercados said nothing of PrediGol where the page gave its forecast: in 49 of the
next 50 matches with a price, on 25-dec-2026."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from typing import Any, cast

import pytest

from fbi.api.cache import clear as clear_cache
from fbi.api.contracts.intelligence.base import Missing
from fbi.api.services import forecast as forecast_service
from fbi.api.services import market_probs, match_intelligence
from fbi.odds.quote_current import CurrentBook, CurrentQuote
from fbi.outcomecal.store import Stored
from tests.integration.conftest import Seed
from tests.integration.test_match_list_marks_ia231 import forecast
from tests.integration.test_pick_states import NOW, World, client, data, world  # noqa: F401  (``world`` is the fixture)

pytestmark = pytest.mark.integration
OWN = {"Home": "0.610000", "Draw": "0.220000", "Away": "0.170000"}
SEAL = {"Home": "0.437340", "Draw": "0.271054", "Away": "0.291606"}
MARKETS: tuple[tuple[int, str, str, str, tuple[str, ...]], ...] = (
    (1, "result", "one_x_two", "1X2", ("Home", "Draw", "Away")), (5, "goals", "over_under", "OU", ("Over", "Under")),
    (8, "goals", "yes_no", "BTTS", ("Yes", "No")))


def quotes(fixture_id: int) -> CurrentBook:
    at = NOW - timedelta(hours=1)
    return CurrentBook(fixture_id=fixture_id, kickoff_at=NOW + timedelta(hours=8), in_force=cast(Any, None), quotes=tuple(
        CurrentQuote(bookmaker_id=n, bookmaker=f"Casa {n}", bet_id=bet, family=family, period="FT", subject="match", kind=kind, has_line=key == "OU",
                     market_key=key, provider_name="", selection=s, line=Decimal("2.5") if key == "OU" else Decimal(0),
                     odds=Decimal("2.9") if key == "1X2" else Decimal("1.9"), captured_at=at, since=at)
        for bet, family, kind, key, sels in MARKETS for s in sels for n in (1, 2, 3)))


def goals(w: World, seed: Seed, name: str, market: str, p: dict[str, str]) -> None:
    """A set with no price at all, as the worker writes it: the model's own number."""
    for s, x in p.items():
        w.db.execute("INSERT INTO models.match_forecasts (version, known_at, fixture_id, family, market_key, selection, line, model_name, model_version_id, "
                     "data_cutoff_ts, p_model, p, calibration, basis, input_hash, code_version, figure_label) VALUES ('forecast-v1', %s, %s, 'GOALS', %s, "
                     "%s, %s, 'poisson', %s, %s, %s, %s, 'UNCALIBRATED', 'needs_price', 'ux504', 'ux504', 'raw')",
                     (NOW - timedelta(hours=2), w.fixtures[name], market, s, Decimal("2.5") if market == "OU" else Decimal(0), seed.model_version_id,
                      NOW - timedelta(days=1), Decimal(x), Decimal(x)))


@pytest.fixture()
def marks(world: World, monkeypatch: pytest.MonkeyPatch):  # noqa: F811
    monkeypatch.setattr(market_probs, "book_in_force", lambda conn, fixture_id, **_: quotes(fixture_id))
    monkeypatch.setenv(forecast_service.SEAL_SWITCH, "on")
    monkeypatch.setenv("FBI_MARKET_PROBS", "1")

    def read(name: str, *, private: bool = False, field: str = "model") -> dict[tuple[str, str], tuple[float, str] | None]:
        clear_cache()
        answer = market_probs.build(world.db, world.fixtures[name], at=NOW, shadow=private)
        return {(m.unit, s.selection): None if isinstance(p := getattr(s, field), Missing) else (p.value, p.calibration)
                for m in answer.markets.items for s in m.selections}
    return read


def page(w: World, name: str) -> dict[tuple[str, str], tuple[float, str]]:
    clear_cache()
    body = forecast_service.match_forecast(w.db, w.fixtures[name], preview=False, at=NOW).data
    assert body is not None
    return {(m.market, o.selection): (float(o.probability), "calibrada") for m in body.forecast.data for o in m.outcomes}


def said(found: dict[Any, Any]) -> dict[Any, Any]:
    return {k: v for k, v in found.items() if v is not None}


def test_the_contract_of_the_match_states_what_its_page_does(world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    """IA-592 (UX, 25-dic-2026): C-01 read ``forecast-v1`` alone too, so the day it opens it would have said nothing where the page gives the seal's."""
    monkeypatch.setenv(forecast_service.SEAL_SWITCH, "on")
    forecast(world, seed, "A", SEAL, version=forecast_service.SEAL_VERSION)
    rows = match_intelligence.read(world.db, world.fixtures["A"], at=NOW).forecast_rows
    stated = {(str(r["market_key"]), str(r["selection"])): float(r["p"]) for r in rows if r["calibration"] == forecast_service.CALIBRATED}
    assert stated == {k: p for k, (p, _) in page(world, "A").items()} == {("1X2", s): float(p) for s, p in SEAL.items()}


def test_where_the_page_states_the_seal_the_marks_do_too(world: World, seed: Seed, marks: Any,  # noqa: F811
                                                         monkeypatch: pytest.MonkeyPatch) -> None:
    forecast(world, seed, "A", OWN, calibration="UNCALIBRATED")
    forecast(world, seed, "A", SEAL, version=forecast_service.SEAL_VERSION)
    assert said(marks("A")) == page(world, "A") == {("1X2", s): (float(p), "calibrada") for s, p in SEAL.items()}
    assert said(marks("A", private=True, field="model_shadow"))[("1X2", "Home")] == (0.61, "sin_calibrar"), "the owner keeps the model's own number"
    monkeypatch.setenv(forecast_service.SEAL_SWITCH, "off")
    assert said(marks("A")) == page(world, "A") == {}, "without the seal, neither says a number that is not calibrated (IA-394)"


def test_a_set_of_its_own_that_is_calibrated_stays_first(world: World, seed: Seed, marks: Any) -> None:  # noqa: F811
    forecast(world, seed, "A", OWN)
    forecast(world, seed, "A", SEAL, version=forecast_service.SEAL_VERSION)
    assert said(marks("A")) == page(world, "A") == {("1X2", s): (float(p), "calibrada") for s, p in OWN.items()}


def test_the_goals_without_a_price_are_the_ones_the_page_states(world: World, seed: Seed, marks: Any,  # noqa: F811
                                                                monkeypatch: pytest.MonkeyPatch) -> None:
    goals(world, seed, "A", "OU", {"Over": "0.620000", "Under": "0.380000"})
    goals(world, seed, "A", "BTTS", {"Yes": "0.560000", "No": "0.440000"})
    fits = {("OU", Decimal("2.5")): Stored(1, "OU", 2.5, {"Over": (0.02, 0.46)}, NOW), ("BTTS", Decimal(0)): Stored(2, "BTTS", 0, {"Yes": (0.01, 0.6)}, NOW)}
    monkeypatch.setattr(forecast_service, "_nomarket_champions", lambda conn, fixture_id, rows, at: fits)
    assert said(marks("A")) == page(world, "A") == {}
    monkeypatch.setenv(forecast_service.NOMARKET_SWITCH, "on")
    shown = page(world, "A")
    assert set(shown) == {("OU", "Over"), ("OU", "Under"), ("BTTS", "Yes"), ("BTTS", "No")} and said(marks("A")) == shown
    answer = market_probs.build(world.db, world.fixtures["A"], at=NOW)
    assert {s.figure_base for m in answer.markets.items if m.unit in ("OU", "BTTS") for s in m.selections} == {"calibrated_no_market"}


def test_what_readers_may_not_see_is_not_in_the_marks(world: World, seed: Seed, marks: Any, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    forecast(world, seed, "A", SEAL, version=forecast_service.SEAL_VERSION)
    assert ("1X2", "Home") in said(marks("A")), "the seal alone is enough: the page states it"
    monkeypatch.setenv(forecast_service.USERS_SWITCH, "0")
    assert said(marks("A")) == {}


def test_the_route_of_a_reader_says_them_without_an_interval(world: World, seed: Seed, marks: Any) -> None:  # noqa: F811
    forecast(world, seed, "A", OWN, calibration="UNCALIBRATED")
    forecast(world, seed, "A", SEAL, version=forecast_service.SEAL_VERSION)
    clear_cache()
    body = data(client(world.db), f"/api/v1/matches/{world.fixtures['A']}/market-probs")
    market = next(m for m in body["markets"]["items"] if m["unit"] == "1X2")
    assert {s["selection"]: s["model"]["pct"] for s in market["selections"]} == {"Home": 44, "Draw": 27, "Away": 29}
    assert all(s["model"]["interval_pct"] == {"missing_reason": "sin_datos"} and "model_shadow" not in s for s in market["selections"])
