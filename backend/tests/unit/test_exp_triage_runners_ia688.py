"""IA-688: the runners of the three protocols of the triage of 15-dec-2026 (EXP-E9 to EXP-E11), without a database: what each measures, on made-up matches whose answer is known, that nothing
is computed before the sample is there, and that each is looked at once."""

from __future__ import annotations

import math
import random
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest

from fbi.ai import exp_e10 as e10
from fbi.forecasting import match_forecast
from fbi.research import exp_conditions, exp_e9, exp_e11, exp_protocol, verdicts
from fbi.research.protocol import fingerprint

SIGNED = date(2026, 12, 16)
KICKOFF = datetime(2026, 12, 20, 18, tzinfo=UTC)
HOUR = timedelta(hours=1)


# ── EXP-E10: who was missing ───────────────────────────────────────────────────────────────────────────────

def listed(starters: Sequence[int], bench: Sequence[int] = (), *, seen: datetime | None = KICKOFF - HOUR, names: dict[int, str] | None = None) -> e10.List:
    return e10.List({n: (names or {}).get(n, f"Hombre {chr(65 + n % 26)}{'abcdefghij'[n // 26 % 10]}ez") for n in [*starters, *bench]}, frozenset(starters), seen)


def test_a_regular_started_two_of_the_last_three() -> None:
    assert e10.regulars([listed([1, 2, 3]), listed([1, 2, 4]), listed([1, 5, 6])]).keys() == {1, 2}
    assert e10.regulars([listed([1, 2]), listed([1, 3])]).keys() == {1}, "with two matches, both"
    assert e10.regulars([listed([1, 2])]) == {} == e10.regulars([]), "one match makes nobody a regular"
    assert e10.regulars([listed([-1, 2]), listed([-1, 2])]).keys() == {2}, "a man without a number is not followed from one list to the next"
    newest = e10.regulars([listed([1], names={1: "D. Kamara"}), listed([1], names={1: "David Kamara"})])
    assert newest == {1: "David Kamara"}


WHOLE = listed(range(1, 12), range(12, 21))


def test_a_regular_who_is_not_in_the_list_and_of_whom_nobody_had_said_anything() -> None:
    usual: dict[int, str | None] = {1: "Uno Primero", 12: "Doce Suplente", 90: "David Kamara", 91: "Pedro Rojas", 92: "Juan Mata"}

    def missing(said: Sequence[e10.Said] = (), one: e10.List | None = WHOLE) -> list[int] | None:
        return e10.unreported(usual, one, said, kickoff=KICKOFF)

    assert missing() == [90, 91, 92], "who is on the bench is not missing"
    before, after = KICKOFF - 5 * HOUR, KICKOFF - HOUR / 2
    assert missing([e10.Said(90, None, before), e10.Said(None, "P. Rojas", before), e10.Said(92, "Juan Mata", after)]) == [92], "what was said once the list was out announces nothing"
    twin = listed(range(1, 12), [*range(12, 20), 555], names={555: "D. Kamara"})
    assert missing(one=twin) == [91, 92], "the provider has him in the list under another number"
    assert missing(one=listed(range(1, 12), range(12, 18))) is None, "of a list of seventeen nobody can tell who was left out"
    assert missing(one=listed(range(1, 12), range(12, 21), seen=KICKOFF)) is None and missing(one=None) is None and missing(one=listed(range(1, 12), range(12, 21), seen=None)) is None


# ── EXP-E10: the two arms ────────────────────────────────────────────────────────────────────────────────────

def world(n: int, *, effect: float, first: date, seed: int, fixture: int = 0, per_day: int = 40) -> list[e10.Match]:
    """Matches whose model does not know that each man missing takes ``effect`` from his team."""
    rng = random.Random(seed)
    out = []
    for i in range(n):
        strength, missing = rng.gauss(0.2, 0.6), (rng.choice((0, 0, 1, 2)), rng.choice((0, 0, 1, 2)))
        model = np.exp([strength, -0.3, -strength])
        model /= model.sum()
        x = missing[1] - missing[0]
        true = np.exp([strength + effect * x, -0.3, -strength - effect * x])
        true /= true.sum()
        outcome = rng.choices((0, 1, 2), weights=list(true))[0]
        p = (float(model[0]), float(model[1]), float(model[2]))
        out.append(e10.Match(fixture + i, first + timedelta(days=i // per_day), outcome, p, missing, before=p, close=(float(true[0]), float(true[1]), float(true[2])), named="elo_ologit"))
    return out


def experiment(effect: float, *, test: int = 2400) -> list[e10.Match]:
    return [*world(4000, effect=effect, first=SIGNED - timedelta(days=100), seed=1), *world(test, effect=effect, first=SIGNED, seed=2, fixture=100_000)]


def test_the_adjustment_finds_what_a_missing_man_takes_and_nothing_when_he_takes_nothing() -> None:
    for effect in (0.0, 0.25):
        matches = world(20_000, effect=effect, first=SIGNED, seed=7)
        theta = e10.fit(e10.design([m.model for m in matches], [m.variable for m in matches]), [m.outcome for m in matches])
        assert theta == pytest.approx([0.0, 0.0, 1.0, effect], abs=0.05)
    p = e10.chances(e10.design([(0.5, 0.3, 0.2)], None), np.array([0.0, 0.0, 1.0]))
    assert p[0] == pytest.approx([0.5, 0.3, 0.2]), "from no constant and slope one, the model as it is"


def test_the_verdict_is_a_success_when_the_missing_men_matter_and_the_houses_say_the_same() -> None:
    j, figures = e10.judge(experiment(0.35), signed=SIGNED, seed=20261216)
    assert j.verdict == "exito" and j.high < -0.002 and j.n == figures["test"] == 2400 and figures["fitted_with"] == 4000
    assert figures["coefficient"] == pytest.approx(0.35, abs=0.06) and 300 <= figures["with_absence"] < 2400 and figures["looked"] is True
    assert figures["all_the_matches"]["mean"] < 0 and figures["nearer_to_the_close"]["high"] < 0 and figures["houses_before_the_line_up"]["mean"] == pytest.approx(j.mean)
    assert figures["models"] == {"elo_ologit": 2400}


def test_no_verdict_of_success_when_they_do_not_matter() -> None:
    j, figures = e10.judge(experiment(0.0), signed=SIGNED, seed=20261216)
    assert j.verdict != "exito" and abs(j.mean) < 0.002 and figures["looked"] is True


def test_nothing_is_computed_before_the_whole_sample_is_there(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(e10, "arms", lambda *_: pytest.fail("a loss was looked at"))
    few, nobody_missing, no_past = experiment(0.3, test=1499), [], world(1600, effect=0.3, first=SIGNED, seed=3)
    for m in experiment(0.3, test=1600):
        nobody_missing.append(e10.Match(m.fixture, m.day, m.outcome, m.model))
    for matches, words in ((few, "muestra 1499 de 1500"), (nobody_missing, "solo 0 partidos con una ausencia"), (no_past, "solo 0 partidos anteriores a la firma")):
        j, figures = e10.judge(matches, signed=SIGNED, seed=1)
        assert j.verdict == "insuficiente" and j.reason.startswith(words) and math.isnan(j.mean) and figures["looked"] is False and "coefficient" not in figures


def test_making_every_match_worse_undoes_a_success(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(e10, "CONTROL", -1.0)
    j, _ = e10.judge(experiment(0.35), signed=SIGNED, seed=20261216)
    assert j.verdict == "insuficiente" and "en todos los partidos empeora" in j.reason


def test_the_figures_of_the_protocol_are_the_ones_of_the_code() -> None:
    p = exp_protocol.E10
    assert e10.WITH_ABSENCE == exp_protocol.THRESHOLDS["EXP-E10"]["n_required"] == 300 and e10.REQUIRED == 1500 and e10.FORECAST == match_forecast.VERSION == exp_e11.FORECAST
    assert "+0,001" in p.pass_rule and "dos de los tres últimos partidos de liga" in p.unit and (e10.STARTS, e10.LAST, e10.CONTROL) == (2, 3, 0.001)


# ── EXP-E11 ──────────────────────────────────────────────────────────────────────────────────────────────────

def strayed(n: int, *, truth: str, published: float, seed: int = 5) -> list[exp_e11.Forecast]:
    """Forecasts of 0,80 where the market gives 0,50; it happens as often as ``truth`` says."""
    rng = random.Random(seed)
    p = {"raw": 0.80, "market": 0.50, "pulled": 0.65}[truth]
    return [exp_e11.Forecast(i, SIGNED + timedelta(days=i // 4), "OU" if i % 3 else "BTTS", 0.80, published, 0.50, rng.random() < p) for i in range(n)]


@pytest.mark.parametrize(("market", "line", "score", "said"), [("OU", 2.5, (1, 1), True), ("OU", 2.5, (2, 1), False), ("OU", 3.0, (2, 1), None), ("BTTS", 0.0, (3, 0), True), ("BTTS", 0.0, (1, 1), False)])
def test_what_happened(market: str, line: float, score: tuple[int, int], said: bool | None) -> None:
    assert exp_e11.happened(market, line, *score) is said


def test_pulling_it_halfway_wins_loses_or_waits() -> None:
    j, figures = exp_e11.judge(strayed(1200, truth="pulled", published=0.80), seed=20261216)
    assert j.verdict == "exito" and j.n == 1200 and figures["looked"] is True and figures["markets"]["BTTS"]["n"] == 400 and figures["said"]["pulled"] == pytest.approx(0.65)
    assert figures["pulled_against_raw"] == pytest.approx(j.mean) and figures["published_against_raw"] == pytest.approx(0.0), "the page published the raw one"
    done, _ = exp_e11.judge(strayed(1200, truth="market", published=0.52), seed=20261216)
    assert done.verdict == "abandono", "the published one already does it, and better"
    few, nothing = exp_e11.judge(strayed(149, truth="pulled", published=0.80), seed=20261216)
    assert few.verdict == "insuficiente" and math.isnan(few.mean) and nothing == {"looked": False, "matches_judged": 149}


# ── EXP-E9 ───────────────────────────────────────────────────────────────────────────────────────────────────

def sold(days: int, per_day: int, *, worse: dict[str, float], share: float = 0.3, seed: int = 9) -> list[exp_e9.Selection]:
    """Selections whose value against the close falls by what each signal they carry takes."""
    rng = random.Random(seed)
    out = []
    for i in range(days * per_day):
        signals = frozenset(s for s in worse if rng.random() < share)
        out.append(exp_e9.Selection(i, SIGNED + timedelta(days=i // per_day), rng.gauss(0.0, 0.05) + sum(worse[s] for s in signals), signals, 2.0, rng.choice(("win", "loss")), None, None,
                                    "REJECT" if signals else "APPROVE"))
    return out


def test_the_signals_are_the_ones_given_against() -> None:
    assert exp_e9.signals_of([[{"code": "rumour_against"}, {"text": "sin código"}], None, [{"code": "market_dispersion"}, "x"]]) == {"rumour_against", "market_dispersion"}
    assert exp_e9.signals_of(None) == frozenset() == exp_e9.signals_of([{"code": "x"}])


def test_each_selection_is_set_against_the_ones_without_the_signal_of_its_day() -> None:
    a, b = SIGNED, SIGNED + timedelta(days=1)
    s = "rotation_risk"
    found = [exp_e9.Selection(1, a, -0.02, frozenset({s})), exp_e9.Selection(2, a, 0.01, frozenset()), exp_e9.Selection(3, a, 0.03, frozenset({"market_dispersion"})),
             exp_e9.Selection(4, b, 0.05, frozenset({s}))]
    values, days = exp_e9.differences(found, s)
    assert values == pytest.approx([-0.04]) and days == [a], "the day after has nobody to be compared with"


def test_a_signal_that_loses_value_is_a_success_and_the_rest_is_told() -> None:
    worse = {"rumour_against": -0.03, "market_against_strong": 0.0}
    j, figures = exp_e9.judge(sold(60, 30, worse=worse), seed=20261216)
    assert j.verdict == "exito" and j.n == 60 and "rumour_against" in j.reason and figures["looked"] is True
    of = figures["signals"]
    assert of["rumour_against"]["verdict"] == "exito" and of["rumour_against"]["mean"] == pytest.approx(-0.03, abs=0.01) and of["market_against_strong"]["verdict"] in ("abandono", "insuficiente")
    assert of["data_not_model_ready"]["n"] == 0 and of["data_not_model_ready"]["verdict"] is None and of["rumour_against"]["held_back"]["n"] == of["rumour_against"]["n"]
    assert "let_through" not in of["rotation_risk"] and -1.0 < of["rumour_against"]["return_per_unit"] < 1.0


def test_before_the_eight_weeks_nothing_is_computed() -> None:
    j, figures = exp_e9.judge(sold(55, 30, worse={"rumour_against": -0.03}), seed=20261216)
    assert (j.verdict, j.reason, j.n) == ("insuficiente", "muestra 55 de 56 días", 55) and math.isnan(j.mean) and figures == {"looked": False, "matches_judged": 1650, "selections": 1650}
    assert exp_protocol.THRESHOLDS["EXP-E9"]["n_required"] == exp_e9.PER_SIGNAL and len(exp_e9.SIGNALS) == len(exp_protocol.E9.segments)
    assert all(s in words for s, words in zip(exp_e9.SIGNALS, exp_protocol.E9.segments, strict=True))


# ── one look ─────────────────────────────────────────────────────────────────────────────────────────────────

@pytest.fixture
def alone() -> Any:
    kept = dict(exp_conditions.registered())
    for key in kept:
        exp_conditions.unregister(key)
    yield
    for key in exp_conditions.registered():
        exp_conditions.unregister(key)
    exp_conditions._SPECS.update(kept)


def test_with_its_whole_sample_looked_at_an_insufficient_one_is_not_looked_at_again(alone: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    at = datetime(2027, 6, 1, tzinfo=UTC)

    def state(key: str, *, looked: bool | None, n: int = 1600, sample: int = 9000) -> exp_conditions.Due:
        last = SimpleNamespace(verdict="insuficiente", protocol_fingerprint=fingerprint(exp_protocol.EXPERIMENTS[key]), n=n, reason="solo 200 partidos con una ausencia", computed_at=at - timedelta(days=90),
                               population={"model_code": "old"} | ({} if looked is None else {"looked": looked}))
        monkeypatch.setattr(verdicts, "history", lambda *_: [last])
        exp_conditions.register(key, count=lambda *_: sample, required=1500, one_look=key == "EXP-E10")
        return exp_conditions.check(SimpleNamespace(), key, at=at, model_code="new")  # type: ignore[arg-type]

    once = state("EXP-E10", looked=True)
    assert (once.due, once.code) == (False, "looked_once") and "no se vuelve a mirar" in once.why, "neither the months nor the new code of the models open it"
    again = state("EXP-E10", looked=False)
    assert (again.due, again.code) == (True, "sample_reached") and "solo 200 partidos" in again.why
    assert state("EXP-E10", looked=True, n=1400).due is True
    other = state("EXP-E1", looked=None)
    assert (other.due, other.code) == (True, "model_code_changed"), "the eight of the plan are as they were"
