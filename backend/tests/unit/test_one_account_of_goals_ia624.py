"""IA-624: every bet on the goals of a match is read off one account of them, the one that says its result and its total; both teams to score too. Pure:
no database."""

from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import numpy as np
import pytest

from fbi.api.services import forecast as service
from fbi.api.services import reader_lines, transparency
from fbi.forecasting import score_matrix as sm
from fbi.forecasting.figure_base import CALIBRATED_NO_MARKET, CALIBRATED_WITH_MARKET
from fbi.market import reader_lines as rl

EARLY, LATE = datetime(2026, 12, 28, 1, 51, tzinfo=UTC), datetime(2026, 12, 28, 3, 7, tzinfo=UTC)
SELECTIONS = {"1X2": ("Home", "Draw", "Away"), "OU": ("Over", "Under"), "BTTS": ("Yes", "No")}
SWINDON = {"1X2": (0.382, 0.270, 0.348), "OU": (0.537, 0.463), "BTTS": (0.43, 0.57)}
"""Swindon - Exeter on 28 Dec 2026: the price of both teams to score was six hours old, so the page said 43 % beside 54 % for over 2.5."""


def market(key: str, p: tuple[float, ...], *, label: str | None = CALIBRATED_WITH_MARKET, calibration: str = "CALIBRATED", at: datetime = EARLY) -> list[dict[str, Any]]:
    return [{"market_key": key, "line": Decimal("2.5") if key == "OU" else Decimal(0), "family": "X", "selection": s, "model_name": "poisson",
             "calibration": calibration, "basis": "champion" if calibration == "CALIBRATED" else "needs_price", "known_at": at, "data_cutoff_ts": at,
             "p": Decimal(str(v)), "p_lo": Decimal("0.1"), "p_hi": Decimal("0.9"), "p_model": Decimal("0.326"), "figure_label": label}
            for s, v in zip(SELECTIONS[key], p, strict=True)]


def forecast_of(**changed: Any) -> list[dict[str, Any]]:
    out = []
    for key, p in SWINDON.items():
        out += market(key, p, **{"at": LATE if key == "OU" else EARLY, "label": CALIBRATED_NO_MARKET if key == "BTTS" else CALIBRATED_WITH_MARKET,
                                 **changed.get(key, {})})
    return out


def yes_of(rows: list[dict[str, Any]]) -> float:
    return float(next(r["p"] for r in rows if (r["market_key"], r["selection"]) == ("BTTS", "Yes")))


def test_both_teams_to_score_is_read_off_the_goals_that_say_the_result_and_the_total() -> None:
    before = forecast_of()
    after = service.both_from_the_goals(before)
    both = [r for r in after if r["market_key"] == "BTTS"]
    assert [r for r in after if r["market_key"] != "BTTS"] == [r for r in before if r["market_key"] != "BTTS"], "nothing else of the page moves"
    assert 0.55 < yes_of(after) < 0.62 and sum(float(r["p"]) for r in both) == pytest.approx(1.0, abs=2e-6), "with 54 % over 2.5 and an even match, 43 % was not possible"
    assert all((r["calibration"], r["basis"], r["figure_label"], r["known_at"]) == ("CALIBRATED", "champion", CALIBRATED_WITH_MARKET, LATE) for r in both)
    assert all(r["p_lo"] is None and r["p_hi"] is None and r["p_model"] == Decimal("0.326") and r["model_name"] == "poisson" for r in both)


def test_it_is_the_figure_every_other_bet_on_the_goals_belongs_to() -> None:
    told = service.both_from_the_goals(forecast_of())
    lines = reader_lines.ReaderLines(gate=rl.load().every_line(), signed={}, counts={}, stated_base=CALIBRATED_WITH_MARKET, stated={
        (str(r["market_key"]), str(r["selection"]), rl.line_of(r["line"])): (float(r["p"]), r["known_at"]) for r in told})
    with_it = [lines.figure("1X2BTTS", f"{who}/Yes", Decimal(0)) for who in ("Home", "Draw", "Away")]
    assert None not in with_it and sum(f.p for f in with_it if f) == pytest.approx(yes_of(told), abs=1e-5), "whoever wins, both score as often as the page says"
    grid = [lines.whole.goals.exactly(f"{h}:{a}") or 0.0 for h in range(1, 11) for a in range(1, 11)] if lines.whole else []
    assert sum(grid) == pytest.approx(yes_of(told), abs=1e-5)


@pytest.mark.parametrize("own", [0.30, 0.43, 0.60, 0.75])
def test_its_own_price_does_not_move_it(own: float) -> None:
    """The figure of both teams to score came and went with its price, five points or more in 37 matches of 100: now it moves when the match does."""
    for label in (CALIBRATED_WITH_MARKET, CALIBRATED_NO_MARKET):
        rows = [r for r in forecast_of() if r["market_key"] != "BTTS"] + market("BTTS", (own, 1 - own), label=label)
        assert yes_of(service.both_from_the_goals(rows)) == yes_of(service.both_from_the_goals(forecast_of()))
    hidden = [r for r in forecast_of() if r["market_key"] != "BTTS"] + market("BTTS", (own, 1 - own), label="raw", calibration="UNCALIBRATED")
    assert yes_of(service.both_from_the_goals(hidden)) == yes_of(service.both_from_the_goals(forecast_of())), "a match that said nothing of it says it"


@pytest.mark.parametrize("rows", [
    forecast_of(OU={"label": CALIBRATED_NO_MARKET}),
    forecast_of(**{"1X2": {"label": CALIBRATED_NO_MARKET}}),
    forecast_of(OU={"calibration": "UNCALIBRATED", "label": "raw"}),
    [r for r in forecast_of() if r["market_key"] != "OU"],
    [r for r in forecast_of() if r["selection"] != "Draw"],
    [r for r in forecast_of() if r["market_key"] != "BTTS"],
    market("1X2", (0.01, 0.98, 0.01)) + market("OU", (0.99, 0.01)) + market("BTTS", (0.5, 0.5)),
    [],
], ids=["the total has no price", "the result has none", "the total is not calibrated", "no total", "no draw", "nothing to say of both", "no goals say them", "nothing"])
def test_a_match_without_both_of_them_keeps_its_own_figure(rows: list[dict[str, Any]]) -> None:
    """Where no house has a price both teams to score is put right with the level of its league (IA-617): that figure stays."""
    assert service.both_from_the_goals(rows) == rows


def test_the_page_says_it_only_with_the_switch_of_the_lines(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(service, "fetch_all", lambda conn, sql, params: forecast_of())
    monkeypatch.setattr(service, "seal_for_readers", lambda: False)
    monkeypatch.setattr(service, "nomarket_for_readers", lambda: False)
    monkeypatch.setattr(service, "reader_lines_on", lambda: False)
    assert service.stated_rows(None, 23968, at=LATE) == forecast_of()  # type: ignore[arg-type]
    monkeypatch.setattr(service, "reader_lines_on", lambda: True)
    assert service.stated_rows(None, 23968, at=LATE) == service.both_from_the_goals(forecast_of()) != forecast_of()  # type: ignore[arg-type]


# ── many matches at once ─────────────────────────────────────────────────────────────────────────────────────────────

RNG = np.random.default_rng(624)


def many(n: int) -> np.ndarray[Any, Any]:
    """Calibrated forecasts: what a matrix says, put right a little on its own in the result and in the total."""
    out = []
    for _ in range(n):
        rows = sm.market_rows(sm.derive(sm.build(sm.Params(float(RNG.uniform(0.6, 2.4)), float(RNG.uniform(0.5, 2.0)), float(RNG.uniform(-0.1, 0.05)), "dixon_coles"))))
        result = np.clip(np.array(rows[:3]) + RNG.normal(0, 0.012, 3), 0.02, None)
        out.append([*(result / result.sum()), float(np.clip(rows[3] + RNG.normal(0, 0.015), 0.05, 0.95))])
    return np.array(out)


def test_many_matches_at_once_are_said_as_each_one_is() -> None:
    figures, home_by = many(60), (-0.195, -0.252)
    at_once = sm.both_score_many(figures, home_by=home_by)
    for f, p in zip(figures, at_once, strict=True):
        one = reader_lines.whole_match({(m, s, rl.line_of(line)): (float(v), EARLY) for (m, s, line), v in zip(reader_lines.STATED, [*f, 1 - f[3]], strict=True)}, home_by=home_by)
        assert (one is None) == math.isnan(p) and (one is None or p == pytest.approx(one.goals.both_score("Yes"), abs=1e-5))
    assert np.isnan(sm.both_score_many(np.array([[0.01, 0.98, 0.01, 0.99]]))).all(), "no goals say it"
    assert sm.both_score_many(np.zeros((0, 4))).shape == (0,)


def test_the_scoreboard_grades_what_the_page_says() -> None:
    def played(fixture: int, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [{**r, "fixture_id": fixture, "kickoff_at": LATE + timedelta(days=1), "home": 2, "away": 1} for r in rows]

    whole, short = played(1, forecast_of()), played(2, forecast_of(OU={"calibration": "UNCALIBRATED", "label": "raw"}))
    told = transparency.both_as_told([*whole, *short])
    assert yes_of(told[:7]) == pytest.approx(yes_of(service.both_from_the_goals(forecast_of())), abs=2e-6) and told[7:] == short
    assert [r["p"] for r in told[:5]] == [r["p"] for r in whole[:5]] and transparency.both_as_told(short) == short
    assert sum(float(r["p"]) for r in told[:7] if r["market_key"] == "BTTS") == pytest.approx(1.0, abs=2e-6)


# ── the matrix of some of the markets ────────────────────────────────────────────────────────────────────────────────

def test_a_matrix_can_be_asked_to_say_the_first_markets_alone() -> None:
    said = {(m, s, line): v for (m, sels, line) in sm.STATED_MARKETS for s, v in zip(sels, SWINDON[m], strict=True)}
    assert sm.nearest(said) is None or sm.stating(sm.build(sm.nearest(said).params), said) is None, "no goals say the three"  # type: ignore[union-attr]
    near = sm.nearest(said, markets=sm.RESULT_AND_TOTAL)
    assert near is not None and near.residual < 1e-6
    matrix = sm.stating(sm.build(near.params), said, home_by=(-0.2, -0.25), markets=sm.RESULT_AND_TOTAL)
    assert matrix is not None
    prices = sm.derive(matrix)
    for (m, s, line), v in said.items():
        if m != "BTTS":
            assert prices[(m, s, line)].win == pytest.approx(v, abs=1e-8), (m, s)
    with pytest.raises(ValueError, match="first markets"):
        sm.nearest(said, markets=(sm.STATED_MARKETS[1],))
    without = {k: v for k, v in said.items() if k[0] != "BTTS"}
    assert sm.nearest(without) is None and sm.nearest(without, markets=sm.RESULT_AND_TOTAL) is not None, "only what is asked has to be there"


def test_what_was_measured_of_both_teams_to_score_is_in_the_file() -> None:
    """5,221 matches with the result and the total calibrated, up to 25 Dec 2026."""
    gate = rl.load()
    error, matches = gate.error("BTTS", Decimal(0), "Yes") or (1.0, 0)
    assert gate.allows("BTTS", Decimal(0)) and matches >= rl.LIMITS["matches"] and error <= rl.LIMITS["bands"]
