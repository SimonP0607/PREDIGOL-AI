"""The page's figure with the prices of now, in shadow (IA-715): of each market, the prices in force when they were asked after the last capture and say every outcome; otherwise the
capture's. ``off`` unless the switch says ``shadow``, and there is no way to publish it from here."""

from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest

from fbi.forecasting import fresh, market_view
from fbi.research import fresh_figure as ff
from fbi.research import protocol

T1 = datetime(2027, 1, 1, 12, 0, tzinfo=UTC)
T2 = T1 + timedelta(hours=1)
WHO, GOALS = (7, "1X2", Decimal(0)), (7, "OU", Decimal("2.5"))
CAPTURED = {WHO: {"Home": (0.74, T1), "Draw": (0.17, T1), "Away": (0.09, T1)}, GOALS: {"Over": (0.56, T1), "Under": (0.44, T1)}}
NOW = {"Home": (0.72, T2), "Draw": (0.18, T2), "Away": (0.10, T2)}


def test_each_market_is_of_the_newest_of_the_two_and_taken_whole() -> None:
    said = fresh.newest(CAPTURED, {WHO: NOW})
    assert said[WHO] == NOW and said[GOALS] == CAPTURED[GOALS], "the goals were not asked again"
    half = {k: v for k, v in NOW.items() if k != "Draw"}
    assert fresh.newest(CAPTURED, {WHO: half})[WHO] == CAPTURED[WHO], "an outcome no three houses price: the capture, whole"
    older = {k: (p, T1 - timedelta(hours=1)) for k, (p, _) in NOW.items()}
    assert fresh.newest(CAPTURED, {WHO: older})[WHO] == CAPTURED[WHO] and fresh.newest(CAPTURED, {WHO: {k: (p, T1) for k, (p, _) in NOW.items()}})[WHO] == CAPTURED[WHO]
    assert fresh.newest({}, {WHO: NOW}) == {WHO: NOW}, "a match that no capture has priced yet"
    assert fresh.newest(CAPTURED, {(7, "1X2", Decimal("0.5")): NOW}) == CAPTURED, "a market the page does not state"
    assert CAPTURED[WHO]["Home"] == (0.74, T1), "what was captured is not written over"


@pytest.mark.parametrize(("env", "is_"), [({}, "off"), ({fresh.SWITCH: "shadow"}, "shadow"), ({fresh.SWITCH: " Shadow "}, "shadow"), ({fresh.SWITCH: "on"}, "off"), ({fresh.SWITCH: "1"}, "off")])
def test_the_switch_is_off_unless_it_says_shadow(env: dict[str, str], is_: str) -> None:
    assert fresh.mode(env) == is_ and fresh.SHADOW_VERSION not in ("forecast-v1", "forecast-v1-seal")


# ── after the matches ─────────────────────────────────────────────────────────────────────────────


def rows(n: int, *, page: tuple[float, float, float], now: tuple[float, float, float], goals: tuple[float, float] = (0.55, 0.55), score: tuple[int, int] = (1, 0), first: int = 0, **changes: Any) -> list[dict[str, Any]]:
    """``n`` matches, twenty five a day, with the last figure of each version for who wins and the 2.5 goals."""
    out: list[dict[str, Any]] = []
    for i in range(first, first + n):
        base = {"fixture_id": i, "kickoff_at": T1 + timedelta(days=i // 25), "gh": score[0], "ga": score[1], "calibration": "CALIBRATED", **changes}
        for version, three, over in ((market_view.VERSION, page, goals[0]), (fresh.SHADOW_VERSION, now, goals[1])):
            out += [{**base, "market_key": "1X2", "line": Decimal(0), "version": version, "selection": s, "p": p, "houses": p} for s, p in zip(("Home", "Draw", "Away"), three, strict=True)]
            out += [{**base, "market_key": "OU", "line": Decimal("2.5"), "version": version, "selection": s, "p": p, "houses": p} for s, p in (("Over", over), ("Under", 1 - over))]
    return out


PAGE, BETTER = (0.50, 0.28, 0.22), (0.53, 0.27, 0.20)


def test_the_gain_is_the_loss_of_one_less_the_loss_of_the_other_in_what_happened() -> None:
    who, goals = (next(p for p in ff.pairs(rows(1, page=PAGE, now=BETTER)) if p.market == m) for m in (ff.RESULT, ff.GOALS))
    assert (who.outcome, goals.outcome) == ("Home", "Under") and who.gain == pytest.approx(1000 * (math.log(0.50) - math.log(0.53))) and who.gain < 0 == goals.gain
    assert who.fell["Home"] == pytest.approx(-0.03) and [ff.happened("1X2", *s) for s in ((1, 1), (0, 2))] == ["Draw", "Away"] and ff.happened("OU", 2, 1) == "Over"


def test_a_match_without_the_two_figures_whole_and_calibrated_does_not_count() -> None:
    whole = rows(1, page=PAGE, now=BETTER)
    assert len(ff.pairs(whole)) == 2
    assert [p.market for p in ff.pairs([r for r in whole if (r["version"], r["selection"]) != (fresh.SHADOW_VERSION, "Draw")])] == [ff.GOALS]
    assert ff.pairs(rows(1, page=PAGE, now=BETTER, calibration="UNCALIBRATED")) == [] and ff.pairs([r for r in whole if r["version"] == market_view.VERSION]) == []


def test_before_its_sample_it_says_how_many_there_are_and_not_how_they_go() -> None:
    few = ff.pairs(rows(399, page=PAGE, now=BETTER))
    assert ff.judge(few) == {"version": ff.VERSION, "protocol": ff.PROTOCOL, "matches": 399, "days": 16, "asked_matches": 400, "asked_days": 14, "verdict": "sin_muestra"}
    assert ff.judge(ff.pairs(rows(400, page=PAGE, now=BETTER)), widened=True)["verdict"] == "sin_muestra", "the widening asks for 800"


def test_the_verdict_is_the_one_of_the_rule_written_before() -> None:
    better = ff.judge(ff.pairs(rows(400, page=PAGE, now=BETTER)))
    assert better["verdict"] == "pasa" and better["gain"]["1X2"]["high"] < 0 and better["moved"]["rose"] == {"selections": 400, "matches": 400, "page": 50.0, "fresh": 53.0, "happened": 100.0}
    assert ff.judge(ff.pairs(rows(400, page=BETTER, now=PAGE)))["verdict"] == "no_pasa" and ff.judge(ff.pairs(rows(400, page=PAGE, now=PAGE)))["verdict"] == "no_pasa", "to hit the same is not to hit more"
    assert ff.judge(ff.pairs(rows(400, page=PAGE, now=BETTER, goals=(0.55, 0.56))))["verdict"] == "inconcluso", "who wins got better and the goals worse"
    mixed = rows(210, page=PAGE, now=(0.60, 0.22, 0.18)) + rows(190, page=PAGE, now=(0.60, 0.22, 0.18), score=(0, 1), first=210)
    assert ff.judge(ff.pairs(mixed))["verdict"] == "inconcluso", "better in the mean, and the interval does not say so"


def test_what_the_code_does_is_what_the_protocol_says() -> None:
    p = protocol.require(ff.PROTOCOL)
    said = " ".join((p.pass_rule, p.reject_rule, p.min_sample, p.stopping))
    assert ff.PROTOCOL in p.key and p.seed == ff.SEED and all(x in said for x in (f"+{ff.NOT_WORSE[ff.RESULT]:.0f} milésimas", f"+{ff.NOT_WORSE[ff.GOALS]:.0f}.", f"{ff.MIN_MATCHES} partidos", f"{ff.MIN_DAYS} días", f"{ff.WIDENED} partidos"))
    assert fresh.SHADOW_VERSION in p.question and fresh.SWITCH in p.question and "Prospectivo" in p.split and "Pasar no publica" in p.pass_rule


def test_it_reads_what_the_pipeline_writes() -> None:
    assert (ff.PAGE, ff.FRESH, ff.CALIBRATED) == (market_view.VERSION, fresh.SHADOW_VERSION, market_view.CALIBRATED)
    assert all(set(market_view.MARKETS[m]) == outcomes for m, outcomes in ff.OUTCOMES.items())
