"""IA-722: what the units rest on, asked of matches nobody had seen (``fbi.research.units_forward``). The three protocols are registered before the first pick with a unit, their numbers are the
code's, the sums are the ones they say, and what may be looked at before the day is how many there are. Pure: the reading is ``tests/integration/test_pick_units_db_ia722.py``."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from typing import Any

import numpy as np
import pytest

from fbi.research import protocol as proto
from fbi.research import units_forward as f

DAY = date(2027, 1, 2)
DRAWS = 300


def prices(n_days: int = 62, each: int = 450, *, slope: float = 1.0, ours: float = 0.0, seed: int = 1) -> list[f.Priced]:
    """Selections whose price is worth ``slope`` of what it pays over the houses, and ``ours`` of what the page sees over them."""
    rng = np.random.default_rng(seed)
    out = []
    for d in range(n_days):
        houses, over, seen = rng.uniform(0.35, 0.72, each), rng.normal(-0.03, 0.03, each), rng.normal(0, 0.03, each)
        odds = (1 + over) / houses
        p = (1 + slope * over + ours * odds * seen) / odds
        won = rng.random(each) < p
        out += [f.Priced(1000 * d + i, DAY + timedelta(days=d), "1X2", float(houses[i] + seen[i]), float(houses[i]), float(odds[i]), bool(won[i])) for i in range(each)]
    return out


def given(n: int, *, each: Any = None, unit: Any = None, said: float = 0.05, per_day: int = 8, seed: int = 2) -> list[f.Given]:
    """Picks whose close says ``said`` of what we saw over the houses."""
    rng = np.random.default_rng(seed)
    out = []
    for i in range(n):
        houses, seen = float(rng.uniform(0.45, 0.65)), float(abs(rng.normal(0.027, 0.02)))
        u = float(rng.choice([1.0, 0.5, 0.25])) if unit is None else unit(i)
        left = float(rng.choice([0.7, -1.0], p=[0.6, 0.4])) if each is None else each(i, u)
        out.append(f.Given(i, DAY + timedelta(days=i // per_day), houses + seen, houses, houses + said * seen + float(rng.normal(0, 0.012)), u, u, left))
    return out


# ── the protocols ────────────────────────────────────────────────────────────────────────

def test_the_three_are_registered_before_the_first_pick_with_a_unit_and_publish_nothing() -> None:
    for key in (f.PRICES, f.REASONS, f.SHARES):
        p = proto.require(key)
        assert key in proto.SA_GATES and p.registered_on == "2027-01-01" and p.seed == f.SEEDS[key] and "Nada se ajusta" in p.split and "Un veredicto" in p.stopping
    assert "no publica nada" in proto.require(f.PRICES).pass_rule and "no publica nada" in proto.require(f.SHARES).pass_rule and "no cambia la unidad" in proto.require(f.REASONS).pass_rule


def test_their_numbers_are_the_ones_of_the_code() -> None:
    def n(x: int) -> str:
        return f"{x:,}".replace(",", ".")

    price, reasons, shares = (proto.require(k) for k in (f.PRICES, f.REASONS, f.SHARES))
    assert n(f.PRICES_ASKED[0]) in price.min_sample and n(f.PRICES_ASKED[1]) in price.min_sample and f"{f.PRICES_DAYS} días" in price.min_sample
    assert f"{f.LOWEST:.2f}".replace(".", ",") in price.data and f"{f.HIGHEST:.2f}".replace(".", ",") in price.data and "tres casas o más" in price.data and f.LEAST_HOUSES == 3
    assert f.PAGE in price.data and "2-ene-2027 a las 05:00 UTC" in price.data
    assert str(f.IN_GENERAL).replace(".", ",") in reasons.pass_rule and [str(x) in reasons.min_sample for x in f.REASONS_ASKED] == [True, True]
    assert f"{f.NOT_WORSE:g} puntos" in shares.pass_rule and [str(x) in shares.min_sample for x in f.SHARES_ASKED] == [True, True]
    assert all(n(f.DRAWS) in p.primary_metric for p in (price, reasons, shares))


# ── the prices ─────────────────────────────────────────────────────────────────────────

def test_the_slope_is_the_one_of_least_squares() -> None:
    rows = prices(12, 200)
    o, h, p, y = (np.array([getattr(r, k) for r in rows]) for k in ("odds", "houses", "page", "profit"))
    x, w = np.c_[np.ones(len(rows)), o * h - 1, o * (p - h)], 1 / (o ** 2 * h * (1 - h))
    by_hand = np.linalg.solve((x.T * w) @ x, (x.T * w) @ y)
    told = f.worth(rows, seed=3, draws=DRAWS)
    assert [told[k]["value"] for k in ("a", "price", "ours")] == pytest.approx(by_hand, abs=0.001)
    assert all(v["low"] < v["value"] < v["high"] for v in told.values())
    assert f.worth(rows, seed=3, draws=DRAWS) == told, "the same draws every time"


@pytest.mark.parametrize(("slope", "verdict"), [(1.0, "pasa"), (-0.9, "no_pasa")])
def test_what_a_price_pays_over_the_houses_passes_or_not(slope: float, verdict: str) -> None:
    told = f.judge_prices(prices(slope=slope), draws=DRAWS)
    assert told["verdict"] == verdict and told["selections"] >= f.PRICES_ASKED[0] and told["days"] == 60 and told["until"] == (DAY + timedelta(days=59)).isoformat()
    assert list(told["by_price"]) == ["1", "0.5", "0.25"] and sum(g["selections"] for g in told["by_price"].values()) == told["selections"]
    if slope > 0:
        assert told["by_price"]["1"]["left"] > told["by_price"]["0.25"]["left"]


def test_the_sample_is_the_same_whenever_it_is_looked_at() -> None:
    rows = prices(70, 450)
    first, later = f.whole_days([r for r in rows if r.day <= DAY + timedelta(days=59)], 25_000), f.whole_days(rows, 25_000)
    assert first is not None and first == later and len(first) == 27_000
    assert f.whole_days([r for r in rows if r.day < DAY + timedelta(days=59)], 25_000) is None, "selections enough, and a day short"
    assert f.whole_days(rows, 50_000) is None and f.judge_prices(rows[:5000])["verdict"] == "sin_muestra"


def test_only_what_a_pick_could_carry_is_asked_of() -> None:
    row = {"fixture_id": 1, "kickoff_at": datetime(2027, 1, 5, 3, 0, tzinfo=UTC), "market_key": "OU", "selection": "Over", "page": 0.6, "houses": 0.55,
           "odds": 1.9, "books": 6, "gh": 2, "ga": 1}
    (one,) = f.priced([row])
    assert one == f.Priced(1, date(2027, 1, 4), "OU", 0.6, 0.55, 1.9, True) and one.over_houses == pytest.approx(0.045) and one.profit == pytest.approx(0.9), "of the day it is in Bogotá"
    assert f.priced([row | c for c in ({"odds": 1.29}, {"odds": 3.01}, {"odds": None}, {"books": 2}, {"houses": 1.0})]) == []
    assert [f.came_true(*x) for x in (("1X2", "Home", 1, 0), ("1X2", "Draw", 1, 1), ("1X2", "Away", 1, 0), ("OU", "Under", 1, 1), ("OU", "Over", 1, 1), ("BTTS", "Yes", 2, 0), ("BTTS", "No", 2, 0))] \
        == [True, True, False, True, False, False, True]


# ── the picks ─────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize(("said", "verdict"), [(0.45, "pasa"), (0.0, "no_pasa"), (-0.3, "no_pasa")])
def test_whether_the_houses_come_to_say_what_we_saw(said: float, verdict: str) -> None:
    told = f.judge_reasons(given(260, said=said), draws=DRAWS)
    assert (told["verdict"], told["picks"]) == (verdict, 200) and told["low"] < told["share"] < told["high"]
    assert f.judge_reasons(given(260, said=said)[:199])["verdict"] == "sin_muestra"


def test_the_share_is_through_the_origin_and_one_without_a_close_is_not_in_it() -> None:
    a, b, c = given(3, per_day=1)
    a, b, c = replace(a, page=0.60, houses=0.50, closing=0.55), replace(b, page=0.52, houses=0.50, closing=0.49), replace(c, closing=None)
    assert f.share([a, b, c], seed=1, draws=50)[0] == pytest.approx((0.10 * 0.05 - 0.02 * 0.01) / (0.10 ** 2 + 0.02 ** 2))


def test_sharing_out_is_held_against_one_unit_for_each() -> None:
    better = f.judge_shares(given(420, each=lambda i, u: {1.0: 0.5, 0.5: 0.1, 0.25: -0.3}[u] + 0.1 * (-1) ** i), draws=DRAWS)
    worse = f.judge_shares(given(420, each=lambda i, u: {1.0: -0.4, 0.5: 0.1, 0.25: 0.5}[u] + 0.1 * (-1) ** i), draws=DRAWS)
    assert (better["verdict"], worse["verdict"], better["picks"]) == ("pasa", "no_pasa", 400) and better["difference"] > 0 > worse["difference"]
    assert f.judge_shares(given(399))["verdict"] == "sin_muestra" and f.judge_shares(given(500), widened=True)["verdict"] == "sin_muestra"


def test_what_decides_is_the_unit_a_pick_is_worth_and_the_falls_are_only_told() -> None:
    """Two picks, one unit each by themselves; the limits left the second without room. And less staked always falls less: the same fall is told had as much been staked."""
    one, two = (replace(g, units=u, weighed=1.0, each=e) for g, u, e in zip(given(2, per_day=1), (1.0, 0.0), (-1.0, 0.8), strict=True))
    told = f.sharing([one, two], seed=1, draws=50)
    assert told["difference"] == 0 and told["given"][0] == pytest.approx(-100 + 10)
    half = f.sharing([replace(one, weighed=0.5, units=0.5), replace(two, weighed=0.5, units=0.25)], seed=1, draws=50)["ways"]
    assert half["one"] == {"staked": 2, "profit": -0.2, "fall": 1, "fall_same_staked": 1}
    assert half["weighed"] == {"staked": 1, "profit": -0.1, "fall": 0.5, "fall_same_staked": 1} and half["units"] == {"staked": 0.75, "profit": -0.3, "fall": 0.5, "fall_same_staked": 1.33}


def test_before_the_day_only_how_many_there_are_is_said() -> None:
    told = f.progress(prices(3, 40), given(25))
    assert told == {f.PRICES: {"selections": 120, "days": 3, "asked": 25_000, "asked_days": 60}, f.REASONS: {"picks": 25, "asked": 200}, f.SHARES: {"picks": 25, "asked": 400}}


def test_a_pick_that_was_not_played_or_has_no_result_is_not_counted() -> None:
    row = {"id": 1, "kickoff_at": datetime(2027, 1, 5, 20, 0, tzinfo=UTC), "page": 0.6, "houses": 0.55, "closing": None, "units": 0.25, "weighed": 0.5, "each": -1.0, "clear": True, "status": "loss"}
    assert f.given([row, row | {"status": "void", "each": 0.0}, row | {"status": None, "each": None}, row | {"houses": None}]) == [
        f.Given(1, date(2027, 1, 5), 0.6, 0.55, None, 0.25, 0.5, -1.0, True)]
