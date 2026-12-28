"""IA-617 (AD-B15): ``outcome-cal-v2``, the figures with no price corrected with the level of each league (``fbi.outcomecal.levels``, its pure part), and
the leagues where a figure is not said (``leagues.json``)."""

from __future__ import annotations

import json
import math
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

import numpy as np
import pytest
from scripts import ia_league_levels as measure

from fbi.api.services import forecast as service
from fbi.market import reader_lines as rl
from fbi.outcomecal import levels, store
from fbi.research import protocol

KNOWN = datetime(2026, 12, 28, 5, 0, tzinfo=UTC)
FEW, MANY = 11, 22
"""Two leagues: one of few goals and one of many."""
SEEN = {FEW: {"Over": 60, "Under": 140}, MANY: {"Over": 130, "Under": 70}}


def test_the_level_of_a_league_is_its_own_frequency_held_by_sixty_matches_of_every_league() -> None:
    found = levels.levels_of("OU", SEEN)
    every = 190 / 400
    share = (60 + levels.PRIOR * every) / (200 + levels.PRIOR)
    assert found.of(FEW) == pytest.approx((math.log(share / (1 - share)),))
    assert found.of(99) == found.every == pytest.approx((math.log(every / (1 - every)),)), "a league never seen has the level of all of them"
    with pytest.raises(ValueError, match="never happened"):
        levels.levels_of("BTTS", {FEW: {"Yes": 10, "No": 0}})


def test_a_figure_is_the_model_s_or_the_league_s_when_the_weights_say_so_and_always_adds_up_to_one() -> None:
    elo, goals = {"Home": 0.5, "Draw": 0.3, "Away": 0.2}, {"Home": 0.6, "Draw": 0.25, "Away": 0.15}
    level = levels.log_odds("1X2", {"Home": 0.44, "Draw": 0.28, "Away": 0.28})
    own = [levels.log_odds("1X2", elo), levels.log_odds("1X2", goals)]
    assert levels.told("1X2") == ("Home", "Away") and levels.told("OU") == ("Over",) and levels.told("BTTS") == ("Yes",)
    assert levels.say("1X2", levels.Weights((0.0, 0.0), 1.0, (1.0, 0.0)), level, own) == pytest.approx(elo)
    assert levels.say("1X2", levels.Weights((0.0, 0.0), 1.0, (0.0, 1.0)), level, own) == pytest.approx(goals)
    assert levels.say("1X2", levels.Weights((0.0, 0.0), 1.0, (0.0, 0.0)), level, own) == pytest.approx({"Home": 0.44, "Draw": 0.28, "Away": 0.28})
    said = levels.say("1X2", levels.Weights((-0.3, -0.1), 1.7, (0.6, 0.4)), level, own)
    assert sum(said.values()) == pytest.approx(1.0) and list(said) == ["Home", "Draw", "Away"]


def test_the_fit_finds_the_weights_that_made_the_results() -> None:
    rng = np.random.default_rng(7)
    n = 60_000
    level = rng.normal(0.0, 0.3, (n, 2))
    models = [level + rng.normal(0.0, 0.8, (n, 2)), level + rng.normal(0.0, 0.8, (n, 2))]
    s = np.array([0.1, -0.2]) + 1.1 * level + 0.5 * (models[0] - level) + 0.3 * (models[1] - level)
    e = np.exp(np.column_stack([np.zeros(n), s]))
    p = e / e.sum(axis=1, keepdims=True)
    happened = (rng.random(n)[:, None] > p.cumsum(axis=1)).sum(axis=1).astype(np.int64)
    w = levels.fit_weights(level, models, happened)
    assert w.shift == pytest.approx((0.1, -0.2), abs=0.04) and w.level == pytest.approx(1.1, abs=0.06)
    assert w.models == pytest.approx((0.5, 0.3), abs=0.03)


def matches(n_days: int, a_day: int) -> list[levels.Match]:
    rng = np.random.default_rng(3)
    out = []
    for d in range(n_days):
        for k in range(a_day):
            league = FEW if k % 2 else MANY
            share = SEEN[league]["Over"] / 200
            x = math.log(share / (1 - share)) + float(rng.normal(0.0, 0.5))
            out.append(levels.Match(1000 * d + k, league, date(2026, 12, 1 + d), ((x,),), "Over" if rng.random() < share else "Under"))
    return out


def test_a_day_below_the_minimum_fits_nothing_and_a_league_of_few_goals_is_said_few() -> None:
    t = store.target("OU", 2.5, store.VERSION_LEVELS)
    at = levels.levels_of("OU", SEEN)
    assert levels.fit_one(t, matches(5, 40), at, known_at=KNOWN).weights is None, "200 matches: outcome-cal-v1's minimum is 500"
    assert levels.fit_one(t, matches(2, 400), at, known_at=KNOWN).weights is None, "two days: the minimum is 3"
    fitted = levels.fit_one(t, matches(10, 200), at, known_at=KNOWN)
    assert fitted.weights is not None and set(fitted.params()) == {"shift", "level", "models", "every", "levels"}
    even = [levels.log_odds("OU", {"Over": 0.5, "Under": 0.5})]
    few, many = (levels.say("OU", fitted.weights, at.of(c), even)["Over"] for c in (FEW, MANY))
    assert few < 0.42 < 0.55 < many, "the model says 50 in both; what it says beyond the level taught nothing here"


def test_the_leagues_kept_quiet_are_the_ones_the_rule_finds(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(levels, "off", levels.measured_off)
    found = json.loads(levels.FILE.read_text(encoding="utf-8"))
    assert found["limits"] == dict(rl.LEAGUE_LIMITS) and found["window"] == ["2025-12-28", "2026-12-27"]
    assert {q["version"] for q in found["quiet"]} == set(store.BY_VERSION)
    for q in found["quiet"]:
        store.target(q["market"], q["line"], q["version"])
        assert any(rl.out_of_step(q["matches"], o["happened"] / o["said"], o["error"] / o["said"]) for o in q["outcomes"].values()), q
        assert levels.quiet(q["version"], q["market"], q["line"], q["competition"])
    assert not levels.quiet(store.VERSION_LEVELS, "OU", 2.5, -1)


def test_a_league_is_what_its_sheet_says_it_is() -> None:
    """IA-619: who wins is said with no price only in the matches of a league."""
    assert levels.LEAGUES_ONLY == {"1X2"} <= set(levels.MODELS)
    premier_league, tunisia, minas_gerais, reserves = 39, 202, 629, 702
    assert all(levels.is_league(i) for i in (premier_league, tunisia, minas_gerais, reserves))
    copa_del_rey, league_cup, champions_league, qsl_cup, friendlies, nations_league, no_sheet = 143, 48, 2, 677, 667, 5, 999_999
    assert not any(levels.is_league(i) for i in (copa_del_rey, league_cup, champions_league, qsl_cup, friendlies, nations_league, no_sheet))


def test_its_markets_are_the_ones_a_reader_may_get_with_no_price_and_its_protocol_is_registered() -> None:
    assert {(t.market, Decimal(str(t.line))) for t in store.TARGETS_LEVELS} == set(service.NOMARKET_LEVELS)
    assert {t.stamp["protocol"] for t in store.TARGETS_LEVELS} == {"AD-B15"} and set(levels.MODELS) == {t.market for t in store.TARGETS_LEVELS}
    assert protocol.require("AD-B15").registered_on == "2026-12-28"
    with pytest.raises(KeyError):
        store.target("1X2", 0.0)


def bound(models: tuple[levels.Vector, ...] = ()) -> levels.Bound:
    weights = levels.Weights((-0.4, -0.1), 1.8, (0.64, 0.39))
    at = levels.Levels({FEW: levels.log_odds("1X2", {"Home": 0.6, "Draw": 0.23, "Away": 0.17})}, (0.4, 0.0))
    return levels.Bound(levels.Stored(1, "1X2", 0.0, weights, at, KNOWN), FEW, models)


def rows(model: str = "elo_ologit") -> list[dict[str, Any]]:
    p = {"Home": "0.45", "Draw": "0.28", "Away": "0.27"}
    return [{"market_key": "1X2", "line": Decimal("0"), "selection": s, "model_name": model, "calibration": "UNCALIBRATED", "basis": "needs_price",
             "p": Decimal(v), "p_lo": Decimal("0.1"), "p_hi": Decimal("0.9"), "p_model": Decimal(v)} for s, v in p.items()]


def test_who_wins_with_no_price_takes_the_place_of_the_model_s_number() -> None:
    goals = {"Home": 0.62, "Draw": 0.22, "Away": 0.16}
    b = bound((levels.log_odds("1X2", goals),))
    out = service.with_outcome_cal(rows(), {("1X2", Decimal("0")): b})
    assert {(r["calibration"], r["basis"], r["figure_label"], r["p_lo"], r["p_hi"]) for r in out} == {
        ("CALIBRATED", "champion", "calibrated_no_market", None, None)}
    said = {r["selection"]: float(r["p"]) for r in out}
    assert said == pytest.approx(b.apply({"Home": 0.45, "Draw": 0.28, "Away": 0.27}), abs=1e-6) and sum(said.values()) == pytest.approx(1.0, abs=1e-5)
    assert said["Home"] > 0.55, "a league where the home side wins six in ten"
    other = rows("dixon_coles")
    assert service.with_outcome_cal(other, {("1X2", Decimal("0")): b}) == other, "it corrects the Elo's reading and no other"


# -- the measurement -----------------------------------------------------------------------------------------------------------------------------------


def row(fid: int, league: int, home: int, away: int, when: datetime) -> np.ndarray[Any, np.dtype[np.int64]]:
    return np.array([fid, int(when.timestamp()), league, 2026, 1, 2, home, away, -1, -1, 0], dtype=np.int64)


def test_the_weeks_open_on_monday_and_a_match_counts_as_it_ended_at_ninety_minutes() -> None:
    weeks = list(measure.mondays(date(2025, 12, 28), date(2026, 1, 5), lead=1))
    assert [datetime.fromtimestamp(w, UTC).date() for w in weeks] == [date(2025, 12, 15), date(2025, 12, 22), date(2025, 12, 29), date(2026, 1, 5)]
    r = row(1, FEW, 2, 1, KNOWN)
    assert [measure.outcome_of(m, r) for m in measure.MARKETS] == ["Over", "Yes", "Home"]
    cut = int(KNOWN.timestamp())
    played = np.stack([row(1, FEW, 2, 1, datetime(2026, 12, 20, tzinfo=UTC)), row(2, FEW, 0, 0, datetime(2026, 12, 28, 3, tzinfo=UTC)),
                       row(3, MANY, 4, 0, datetime(2023, 1, 1, tzinfo=UTC))])
    assert measure.seen_by(played, "OU", cut) == {FEW: {"Over": 1}}, "neither a match just begun nor one of years ago"


def test_a_league_off_what_was_said_is_told_apart_and_the_verdict_asks_for_the_three_conditions() -> None:
    said = measure.Said("OU")
    start = datetime(2026, 1, 1, 18, tzinfo=UTC)
    for i in range(400):
        league = FEW if i % 2 else MANY
        over = i % 20 < 5 if league == FEW else i % 20 < 12
        when = datetime.fromtimestamp(start.timestamp() + 86400 * (i // 10), UTC)
        good = 0.2 if league == FEW else 0.6
        said.add(row(i, league, 3 if over else 0, 0, when), {"raw": {"Over": 0.5, "Under": 0.5}, "v1": {"Over": 0.5, "Under": 0.5},
                                                              "v2": {"Over": good, "Under": 1 - good}, "level": {"Over": good, "Under": 1 - good}})
    off = {c: v["off"] for c, v in measure.by_league(said, "v1").items()}
    assert off[FEW] is True and not any(v["off"] for v in measure.by_league(said, "v2").values())
    found = measure.verdict(said, first_batch={FEW}, seed=1)
    assert found["PASA"] is True and found["all"]["leagues_off_v2"] == [0, 2] and found["all"]["against_today"][2] < 0
    alone = said.within({FEW})
    assert len(alone.rows) == 200 and {int(r[measure.COMP]) for r in alone.rows} == {FEW}
    assert set(alone.figures) == set(said.figures) and {p["Over"] for p in alone.figures["v2"]} == {0.2}
    said.figures["v2"] = list(said.figures["v1"])
    assert measure.verdict(said, first_batch={FEW}, seed=1)["PASA"] is False
