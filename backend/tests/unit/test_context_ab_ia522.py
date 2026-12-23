"""IA-522, the measurement of the owner's second axis (protocol ``context-ab-v3``): does the model that reads a circumstance of the
match score better? Pure: worlds made up here, where the truth about each circumstance is known, no database.

A world is a list of finished matches; each has a stored feature set (the Elo difference) and the input of every circumstance. In a
world where one circumstance moves the result, its arm - and only its arm - must be ``promising``; where none does, none may be called
so; and a circumstance too few matches carry is ``inconclusive`` however good it looks. The verdicts are arithmetic - these tests hold
the arithmetic."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import numpy as np
import pytest
from scripts import context_ab as script

from fbi.competitions import team_calendar as tc
from fbi.models.families import MNLOGIT_FEATURES
from fbi.research import context_ab
from fbi.research.context_ab import ARMS, CIRCUMSTANCES, Observation, Pair, Protocol

from . import test_table_moves_ia354 as table
from .test_calendar_told_ia520 import content, note, nxt, side
from .test_direct_rivals_ia519 import LOW
from .test_side_told_ia521 import forms, record, rotation, tactics

T0 = datetime(2026, 8, 1, 12, tzinfo=UTC)
SIDED = ("short_rest", "busy", "run", "next", "rotation", "formation")


def world(n: int, *, truth: str | None, effect: float, seed: int, share: float = 0.3) -> list[Observation]:
    """``n`` matches over twenty-four weeks. Every circumstance is drawn for every match; ``truth`` names the one the result depends
    on (None: none of them). ``share``: how often a circumstance of one side is on a side."""
    rng = np.random.default_rng(seed)
    out: list[Observation] = []
    span = 24 * 7 * 24 * 60
    for i in range(n):
        kickoff = T0 + timedelta(minutes=int(i * span / n))
        elo = float(rng.normal(0, 120))
        inputs: dict[str, float | None] = {c: float(rng.choice([-1.0, 0.0, 1.0], p=[share / 2, 1 - share, share / 2])) for c in SIDED}
        inputs["record"] = float(rng.normal(0, 0.8)) if rng.random() < 0.7 else None
        inputs["rivals"] = 1.0 if rng.random() < share else 0.0
        used = 0.0 if truth is None else float(inputs[truth] or 0.0)
        s = 0.004 * elo + (0.0 if truth == "rivals" else effect * used)
        logits = np.array([s, 0.3 + (effect * used if truth == "rivals" else 0.0), -s])
        p = np.exp(logits - logits.max())
        p /= p.sum()
        values = {"elo_diff": elo, "pi_expected_gd": elo / 400, "league_home_gd_avg": 0.3, "is_neutral": 0.0, "home_rest_days": 7.0,
                  "away_rest_days": 7.0}
        out.append(Observation(i + 1, kickoff, int(rng.choice(3, p=p)), values, inputs))
    return out


def pair(diff: float, lo: float, hi: float, n: int = 3000) -> Pair:
    return Pair(arm="busy", n=n, days=100, loss_arm=1.0 + diff, loss_reference=1.0, diff=diff, lo=lo, hi=hi, lo95=lo, hi95=hi,
                minimum_detectable=0.001)


# ── the inputs of each arm ──────────────────────────────────────────────────────────────


def test_an_arm_is_productions_eight_inputs_and_its_own() -> None:
    assert CIRCUMSTANCES == ("short_rest", "busy", "run", "next", "rotation", "formation", "record", "trip", "came", "rivals")
    assert ("production", *CIRCUMSTANCES) == ARMS and {"rivals"} == context_ab.OF_THE_MATCH
    o = Observation(1, T0, 0, {"elo_diff": 40.0, "pi_expected_gd": 0.2, "home_rest_days": 9.0, "away_rest_days": 4.0},
                    {"busy": -1.0, "record": 0.7, "rivals": 1.0, "next": None})
    production = context_ab.arm_row("production", o)
    assert len(production) == len(MNLOGIT_FEATURES) == 8 and context_ab.arm_features("production") == MNLOGIT_FEATURES
    for c, value in (("busy", -1.0), ("record", 0.7), ("rivals", 1.0), ("next", None), ("run", None)):
        row = context_ab.arm_row(c, o)
        assert row[:8] == production and row[8:] == [value], c
        assert context_ab.arm_features(c) == (*MNLOGIT_FEATURES, c)
    for wrong in ("true_rest", "", "Busy"):
        with pytest.raises(ValueError, match="unknown arm"):
            context_ab.arm_row(wrong, o)
        with pytest.raises(ValueError, match="unknown arm"):
            context_ab.arm_features(wrong)


def test_a_match_carries_a_circumstance_when_its_input_says_something() -> None:
    assert context_ab.carries("busy", 1.0) and context_ab.carries("busy", -1.0) and context_ab.carries("rivals", 1.0)
    assert not context_ab.carries("busy", 0.0) and not context_ab.carries("busy", None) and not context_ab.carries("rivals", 0.0)
    assert context_ab.RECORD_EDGE == 0.5
    assert context_ab.carries("record", 0.5) and context_ab.carries("record", -0.9)
    assert not context_ab.carries("record", 0.49) and not context_ab.carries("record", None)


# ── the arithmetic of the verdict ───────────────────────────────────────────────────────────


def test_eight_circumstances_are_asked_at_once_and_the_interval_that_decides_is_the_familys() -> None:
    p = Protocol()
    assert p.family_level == pytest.approx(1 - 0.05 / 10) and p.as_dict()["family_level"] == 0.995
    assert (p.step_days, p.min_train, p.min_test, p.min_flagged, p.l2, p.min_gain, p.level) == (14, 1500, 2000, 200, 1.0, 0.0005, 0.95)
    assert p.as_dict()["protocol"] == context_ab.PROTOCOL == "context-ab-v3" and p.as_dict()["circumstances"] == list(CIRCUMSTANCES)


def test_the_verdict_is_arithmetic_and_every_way_to_be_inconclusive_says_why() -> None:
    p = Protocol()
    assert context_ab.verdict_of(pair(-0.002, -0.003, -0.001), 900, p)[0] == "promising"
    assert context_ab.verdict_of(pair(0.002, 0.001, 0.003), 900, p)[0] == "harmful"
    verdict, why = context_ab.verdict_of(pair(-0.0002, -0.0004, -0.0001), 900, p)
    assert verdict == "inconclusive" and "less than" in why, "wholly better, but by less than the protocol asks"
    verdict, why = context_ab.verdict_of(pair(-0.001, -0.002, 0.0005), 900, p)
    assert verdict == "inconclusive" and "includes zero" in why
    verdict, why = context_ab.verdict_of(pair(-0.01, -0.02, -0.005, n=400), 300, p)
    assert verdict == "inconclusive" and "not enough evidence" in why, "too few matches decides nothing, however good they look"
    verdict, why = context_ab.verdict_of(pair(-0.01, -0.02, -0.005), 199, p)
    assert verdict == "inconclusive" and "199 of the 3000" in why and "too few" in why, "nor does a circumstance few matches carry"
    assert context_ab.verdict_of(pair(-0.01, -0.02, -0.005), 200, p)[0] == "promising"
    verdict, why = context_ab.verdict_of(None, 0, p)
    assert verdict == "inconclusive" and "too small" in why
    verdict, why = context_ab.verdict_of(None, 0, p, tested=5000)
    assert verdict == "inconclusive" and why.startswith(context_ab.NEVER_ASKED), "production predicted, but its arm was never asked"


def test_the_test_blocks_are_fitted_only_on_results_that_were_known_before_them() -> None:
    sample = [Observation(i, T0 + timedelta(days=i * 3), 0, {}, {}) for i in range(1, 15)]
    blocks = context_ab.blocks_of(sample, timedelta(days=14))
    assert blocks, "there are blocks after the first"
    for start, train, test in blocks:
        assert all(o.kickoff_at + timedelta(hours=3) <= start for o in train)
        assert all(start <= o.kickoff_at < start + timedelta(days=14) for o in test)
        assert not {o.fixture_id for o in train} & {o.fixture_id for o in test}
    edge = [Observation(1, T0, 0, {}, {}), Observation(2, T0 + timedelta(days=14) - timedelta(hours=1), 0, {}, {}),
            Observation(3, T0 + timedelta(days=14) + timedelta(hours=1), 0, {}, {})]
    (_start, train, test), = context_ab.blocks_of(edge, timedelta(days=14))
    assert [o.fixture_id for o in train] == [1], "a match three hours from finishing has no result to fit on yet"
    assert [o.fixture_id for o in test] == [3]
    assert context_ab.blocks_of([], timedelta(days=14)) == []


# ── what happened in the matches that carry it ──────────────────────────────────────────────


def test_the_description_is_of_the_side_that_carries_it_against_what_production_expected() -> None:
    p_ref = np.array([[0.5, 0.3, 0.2], [0.5, 0.3, 0.2], [0.2, 0.3, 0.5], [0.4, 0.3, 0.3], [0.4, 0.3, 0.3]])
    y = np.array([0, 2, 2, 1, 0])
    days: list[object] = ["d1", "d1", "d2", "d3", "d4"]
    got = context_ab.carried("busy", [1.0, 1.0, -1.0, -1.0, 0.0], p_ref, y, days, Protocol(draws=200))
    assert got is not None and got.n == 4, "the match where neither side carries it is not one of them"
    # home carries it and wins (3 against 1,8 expected), home carries it and loses (0 against 1,8), away carries it and wins (3 against
    # 1,8), away carries it and draws (1 against 1,2)
    assert got.actual == pytest.approx((3 + 0 + 3 + 1) / 4) and got.expected == pytest.approx((1.8 + 1.8 + 1.8 + 1.2) / 4)
    assert got.diff == pytest.approx(got.actual - got.expected) and got.lo95 <= got.diff <= got.hi95
    draws = context_ab.carried("rivals", [1.0, 0.0, 1.0, 1.0, 0.0], p_ref, y, days, Protocol(draws=200))
    assert draws is not None and draws.n == 3 and draws.actual == pytest.approx(1 / 3) and draws.expected == pytest.approx(0.3), \
        "of the match: the share of draws against the draw production expected"
    record = context_ab.carried("record", [0.6, 0.2, -0.7, None, 0.0], p_ref, y, days, Protocol(draws=200))
    assert record is not None and record.n == 2, "the side with the better record by half a point a match or more"
    assert context_ab.carried("next", [0.0, None, 0.0, 0.0, 0.0], p_ref, y, days, Protocol(draws=200)) is None


# ── the experiment on worlds where the truth is known ─────────────────────────────────────────────


@pytest.mark.parametrize(("truth", "effect"), [("busy", -0.45), ("record", 0.35), ("rivals", 0.6)])
def test_where_a_circumstance_moves_the_result_its_arm_and_only_its_arm_is_promising(truth: str, effect: float) -> None:
    result = context_ab.run(world(7000, truth=truth, effect=effect, seed=3), Protocol(draws=600))
    by = {f.circumstance: f for f in result.findings}
    assert by[truth].verdict == "promising", by[truth].why
    found = by[truth].pair
    assert found is not None and found.diff < -0.002 and found.hi < 0
    assert [c for c, f in by.items() if f.verdict == "promising"] == [truth], "no other circumstance is called promising"
    assert result.n_tested >= 4000 and result.blocks >= 8 and result.loss_reference is not None
    told = by[truth].carried
    assert told is not None and told.n >= by[truth].flagged > 0 and by[truth].asked <= result.n_tested
    if truth == "busy":
        assert told.diff < 0 and told.hi95 < 0, "the side on its third match of the week took fewer points than production expected"
    elif truth == "rivals":
        assert told.diff > 0 and told.lo95 > 0, "more draws than production expected"
    else:
        assert told.diff > 0, "the side with the better record took more points than production expected"


@pytest.mark.parametrize("seed", [1, 2])
def test_where_no_circumstance_decides_anything_none_is_promising(seed: int) -> None:
    result = context_ab.run(world(5000, truth=None, effect=0.0, seed=seed), Protocol(draws=400))
    assert [f.circumstance for f in result.findings] == list(CIRCUMSTANCES)
    assert not [f.circumstance for f in result.findings if f.verdict == "promising"]


def test_a_circumstance_few_matches_carry_is_inconclusive_however_much_it_moves_the_result() -> None:
    result = context_ab.run(world(6000, truth="next", effect=-1.5, seed=9, share=0.02), Protocol(draws=400))
    found = next(f for f in result.findings if f.circumstance == "next")
    assert found.verdict == "inconclusive" and found.in_sample < 200 and found.asked == 0 and found.pair is None
    assert found.why.startswith(context_ab.NEVER_ASKED), "no fit ever saw two hundred matches that carry it"
    assert found.carried is not None and found.carried.diff < 0, "what happened in its matches is still described"
    assert found.carried.n <= found.in_sample


def test_a_sample_too_small_to_fit_and_test_is_inconclusive_and_says_so() -> None:
    result = context_ab.run(world(300, truth="busy", effect=-0.5, seed=5))
    assert result.n_tested == 0 and result.loss_reference is None
    assert all(f.verdict == "inconclusive" and "too small" in f.why and f.pair is None and f.carried is None for f in result.findings)
    empty = context_ab.run([])
    assert empty.n_sample == 0 and len(empty.findings) == len(CIRCUMSTANCES)


def test_the_result_is_a_record_a_person_can_look_back_on() -> None:
    result = context_ab.run(world(4000, truth="busy", effect=-0.4, seed=7), Protocol(draws=300))
    record = result.as_dict()
    assert record["protocol"]["protocol"] == "context-ab-v3" and record["protocol"]["circumstances"] == list(CIRCUMSTANCES)
    assert [f["circumstance"] for f in record["findings"]] == list(CIRCUMSTANCES)
    first = record["findings"][1]
    assert first["circumstance"] == "busy" and first["pair"]["arm"] == "busy" and first["pair"]["lo"] <= first["pair"]["lo95"]
    assert first["pair"]["hi95"] <= first["pair"]["hi"], "the family interval is the wider one"
    assert set(record) >= {"n_sample", "n_tested", "blocks", "first_kickoff", "last_kickoff", "loss_reference"}
    assert set(first) == {"circumstance", "in_sample", "asked", "flagged", "verdict", "why", "pair", "carried"}


def test_an_arm_is_asked_only_of_the_blocks_fitted_on_enough_matches_that_carry_its_circumstance() -> None:
    """The fault of the first run (v1, 23-dic-2026): tables and match sheets as of kick-off exist only for the later part of the
    window, and an arm fitted on a handful of matches that carried its circumstance was asked of hundreds."""
    sample = world(7000, truth=None, effect=0.0, seed=11)
    late = sample[len(sample) * 2 // 3].kickoff_at  # ``rivals`` is known only in the last third of the window
    drifting = [Observation(o.fixture_id, o.kickoff_at, o.outcome, o.values, {**o.inputs, "rivals": o.inputs["rivals"] if o.kickoff_at >= late else 0.0})
                for o in sample]
    result = context_ab.run(drifting, Protocol(draws=300))
    by = {f.circumstance: f for f in result.findings}
    busy, rivals = by["busy"], by["rivals"]
    assert busy.asked == result.n_tested, "a circumstance of the whole window is asked of every block"
    assert 0 < rivals.asked < result.n_tested, "the blocks fitted before two hundred matches carried it are not its own"
    asked_from = min(o.kickoff_at for o in sorted(drifting, key=lambda o: o.kickoff_at)[-rivals.asked:])
    assert asked_from > late, "and the first block it is asked of comes after the circumstance appears"
    assert rivals.pair is not None and rivals.pair.n == rivals.asked and rivals.flagged <= rivals.asked
    assert rivals.verdict != "promising" and abs(rivals.pair.diff) < 0.01, "nothing like the 0,04 nats a match of the first run"
    assert rivals.carried is not None and rivals.carried.n >= rivals.flagged, "what happened is told of every match production predicted"


# ── the circumstances are the chronicle's own (scripts.context_ab) ────────────────────────────────


def test_a_match_carries_a_circumstance_exactly_when_its_chronicle_would_tell_it() -> None:
    quiet = script.inputs_of(content())
    assert quiet == {"busy": 0.0, "run": 0.0, "next": 0.0, "rotation": 0.0, "formation": 0.0, "short_rest": 0.0, "record": None,
                     "trip": 0.0, "came": 0.0, "rivals": 0.0}
    assert set(quiet) == set(CIRCUMSTANCES)
    # the home side: on a short rest the packet flags, in its third match of the week, with a history of rotation, a run at home and
    # a cup match three days later, back from a match 2,100 km from its ground; the away side: 1,480 km from its own, another formation in
    # its last sheet
    c = content(side(3.8, 2, 3), side(7.1, 0, 2), flags=["home_rest_disadvantage"],
                notes={"home": {**note(before=2, at_home=True, ahead=nxt(3.0)), "rotation": rotation(),
                                "came": {"km": 2100, "neutral": False, "days": 3.8, "competition": "X Cup"}},
                       "away": {**note(before=0, at_home=False), "trip": {"km": 1480, "neutral": False}}})
    c["dossier"] = tactics(away=forms())["dossier"]
    assert script.inputs_of(c) == {"busy": 1.0, "run": 1.0, "next": 1.0, "rotation": 1.0, "formation": -1.0, "short_rest": 1.0,
                                   "record": None, "trip": -1.0, "came": 1.0, "rivals": 0.0}
    away = content(side(7.1, 0, 2), side(2.9, 2, 3), flags=["away_short_rest", "away_rest_disadvantage"])
    assert script.inputs_of(away)["short_rest"] == -1.0 and script.inputs_of(away)["busy"] == -1.0
    both = content(side(2.6, 2, 3), side(2.9, 2, 3), flags=["home_short_rest", "away_short_rest"])
    assert script.inputs_of(both)["short_rest"] == 0.0 and script.inputs_of(both)["busy"] == 0.0, "the two the same: of neither side"


def test_the_record_is_points_a_match_against_the_rivals_third_less_the_sides_own() -> None:
    c = content()
    c["table_record"] = {"home": record(wins=4, draws=1, losses=0), "away": record("bottom", 15, 20, wins=1, draws=1, losses=4)}
    c["standings"] = {"home": {"points": 30, "played": 20}, "away": {"points": 20, "played": 20}}
    # home: 13 points in 5 matches (2,6) against 1,5 in the table; away: 4 in 6 (0,667) against 1,0
    assert script.inputs_of(c)["record"] == pytest.approx((13 / 5 - 1.5) - (4 / 6 - 1.0), abs=1e-4)
    one = {**c, "table_record": {"home": record(wins=4, draws=1, losses=0)}}
    assert script.inputs_of(one)["record"] is None, "known only when both sides have five such matches"
    bare = {**c, "standings": {"home": {"points": 30, "played": 20}}}
    assert script.inputs_of(bare)["record"] is None


def test_two_rivals_of_the_table_are_a_circumstance_of_the_match() -> None:
    low = table.league(LOW, table.TOP)
    assert script.inputs_of(table.content(low, 7, 8))["rivals"] == 1.0, "two sides just above the relegation zone"
    assert script.inputs_of(table.content(low, 1, 5))["rivals"] == 0.0


def test_looking_back_the_next_match_is_the_one_the_side_went_on_to_play() -> None:
    kickoff = datetime(2026, 10, 3, 15, tzinfo=UTC)

    def match(days: float, state: str = "finished") -> tc.Match:
        return tc.Match(provider_fixture_id=int(100 + days * 10), kickoff_at=kickoff + timedelta(days=days), status_group=state,
                        followed=True, home=True, opponent="Other", competition="Cup", country=None, competition_type="domestic_cup",
                        season=2026, round=None, goals_for=None, goals_against=None, league_id=9)

    cal = tc.TeamCalendar(team_id=1, at=kickoff + timedelta(days=60), fetched_at=kickoff + timedelta(days=59),
                          matches=(match(-4), match(2, "cancelled"), match(3), match(6), match(9)))
    got = script.next_played(cal, kickoff)
    assert got is not None and got.kickoff_at == kickoff + timedelta(days=3), "a match played since, not the cancelled one before it"
    assert cal.next_after(kickoff) is None, "what the calendar calls next is only what is still to be played"
    assert script.next_played(cal, kickoff + timedelta(days=9)) is None
