"""The daily evaluation of the parlay laboratory: every figure with its sample, nothing called a finding under the minimum, exploratory kept apart."""

from __future__ import annotations

import math
from typing import Any

from fbi.parlaylab import evaluate as ev


def row(result: str | None, profit: float | None = None, p: float | None = 0.3, odds: float = 4.0, **kw: Any) -> dict[str, Any]:
    return {"result": result, "profit_units": profit, "p_joint": p, "combined_odds": odds, "n_legs": 2, "structure": "distinct", "scope": "same_day",
            "band": "2_5_to_5", "eligible": True, **kw}


def test_wilson_interval_is_the_known_one() -> None:
    low, high = ev.wilson(30, 100) or (0, 0)
    assert math.isclose(low, 0.2189, abs_tol=2e-3) and math.isclose(high, 0.3958, abs_tol=2e-3)
    assert ev.wilson(0, 0) is None


def test_hit_rate_optimism_brier_and_return_over_the_settled_ones() -> None:
    rows = [row("won", 3.0)] * 3 + [row("lost", -1.0)] * 7 + [row(None)] * 5
    g = ev.group(rows, (("all", True),))
    assert (g.generated, g.settled, g.won, g.lost, g.void) == (15, 10, 3, 7, 0)
    assert g.hit_rate == 0.3 and g.p_joint_mean == 0.3 and g.optimism_pp == 0.0
    assert g.brier == round((3 * 0.7**2 + 7 * 0.3**2) / 10, 4)
    assert g.roi == round((3 * 3.0 - 7) / 10, 4) and g.sample == "muestra_insuficiente"


def test_a_voided_combination_is_neither_a_win_nor_a_loss() -> None:
    g = ev.group([row("void", 0.0), row("won", 3.0), row("lost", -1.0)], (("all", True),))
    assert (g.won, g.lost, g.void) == (1, 1, 1) and g.hit_rate == 0.5


def test_a_partial_void_that_paid_counts_as_paid() -> None:
    g = ev.group([row("partial_void", 0.6), row("lost", -1.0)], (("all", True),))
    assert g.won == 1 and g.hit_rate == 0.5


def test_combinations_without_a_joint_probability_do_not_enter_the_calibration() -> None:
    rows = [row("won", 3.0, p=None)] * 4 + [row("lost", -1.0, p=0.2)] * 6
    g = ev.group(rows, (("all", True),))
    assert g.n_p == 6 and g.p_joint_mean == 0.2 and g.optimism_pp == 20.0, "the four unmeasured ones are left out of it, and counted in the return"
    assert g.roi == round((4 * 3.0 - 6) / 10, 4)


def test_a_sample_under_the_minimum_is_only_an_observation_and_enough_is_labelled() -> None:
    few = ev.group([row("lost", -1.0)] * (ev.MIN_SETTLED - 1), (("all", True),))
    many = ev.group([row("lost", -1.0)] * ev.MIN_SETTLED, (("all", True),))
    assert few.sample == "muestra_insuficiente"
    assert many.sample == "muestra_insuficiente", "IA-272: a count of combinations without clusters or days is never sufficient"


def test_eligible_and_exploratory_are_never_mixed_and_the_comparisons_are_counted() -> None:
    rows = [row("won", 3.0, eligible=True)] * 2 + [row("lost", -1.0, eligible=False)] * 3 + [row("lost", -1.0, eligible=False, n_legs=3)]
    out = ev.summarize(rows)
    keys = [g["key"] for g in out["groups"]]
    assert len(keys) == 3 and out["comparisons"] == 3 and {k["eligible"] for k in keys} == {True, False}
    assert out["overall"]["generated"] == 6 and "azar" in out["caution"]
    assert all(g["sample"] == "muestra_insuficiente" for g in out["groups"])


def test_an_empty_period_is_an_empty_report_not_an_error() -> None:
    out = ev.summarize([])
    assert out["groups"] == [] and out["overall"]["generated"] == 0 and out["overall"]["hit_rate"] is None and out["overall"]["roi_per_unit"] is None


# ── IA-272 (second audit, C-25): a sample is sufficient by independent clusters and days, never by the count of combinations ──

def test_790_settled_combinations_over_14_clusters_and_one_day_are_not_a_sufficient_sample() -> None:
    from datetime import date

    rows = [row("won" if i % 5 == 0 else "lost", 3.0 if i % 5 == 0 else -1.0, id=i, pick_ids=[i % 14, 1000 + i], day=date(2026, 12, 2))
            for i in range(790)]
    g = ev.group(rows, (("all", True),))
    assert g.settled == 790 and g.settled_clusters == 14 and g.days_settled == 1
    assert g.sample == "muestra_insuficiente", "the case the console showed as «suficiente» on 3 Dec"


def test_the_ladder_needs_clusters_and_days() -> None:
    assert ev.sample_status(500, 20, 40) == "muestra_insuficiente"
    assert ev.sample_status(500, 150, 40) == "exploratoria"
    assert ev.sample_status(500, 400, 10) == "exploratoria"
    assert ev.sample_status(500, 400, 30) == "suficiente"
    assert ev.sample_status(99, 400, 30) == "muestra_insuficiente"
    assert ev.sample_status(500, None, None) == "muestra_insuficiente", "rows without selections or days can never be sufficient"


def test_many_independent_combinations_over_many_days_can_be_sufficient() -> None:
    from datetime import date, timedelta

    rows = [row("won" if i % 3 == 0 else "lost", 2.0 if i % 3 == 0 else -1.0, id=i, pick_ids=[i], day=date(2026, 12, 1) + timedelta(days=i % 35))
            for i in range(300)]
    g = ev.group(rows, (("all", True),))
    assert g.settled_clusters == 300 and g.days_settled == 35 and g.sample == "suficiente"
    assert g.as_json()["settled_clusters"] == 300


def test_the_models_joint_probability_is_compared_with_the_market_and_the_lower_bound_ia290() -> None:
    """IA-290 (C-24): the optimism of the model's joint probability is read against two references fixed before looking - the product of the
    legs' de-vigged market probabilities and the generator's lower bound - over the combinations that have each."""
    rows = ([row("won", 3.0, p=0.4, p_market_joint=0.25, p_joint_low=0.2)] * 2 + [row("lost", -1.0, p=0.4, p_market_joint=0.25, p_joint_low=0.2)] * 8
            + [row("lost", -1.0, p=0.4)] * 2)
    g = ev.group(rows, (("all", True),)).as_json()
    assert g["optimism_pp"] == round(100 * (0.4 - 2 / 12), 2)
    assert g["n_with_market_joint"] == 10 and g["market_joint_mean"] == 0.25 and g["market_optimism_pp"] == 5.0
    assert g["low_joint_mean"] == 0.2 and g["low_optimism_pp"] == 0.0
    empty = ev.group([row("won", 3.0)], (("all", True),)).as_json()
    assert empty["market_joint_mean"] is None and empty["n_with_market_joint"] == 0
