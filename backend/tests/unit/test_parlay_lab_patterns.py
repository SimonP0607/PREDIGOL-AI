"""IA-260: the pre-registered hypotheses of the parlay laboratory and their prospective evaluation. Pure: no database."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from fbi.parlaylab import patterns as pt
from fbi.parlaylab.preregistered import PREREGISTERED, definition_sha

T0 = datetime(2026, 12, 2, 12, 0, tzinfo=UTC)


def row(i: int, picks: list[int] | None = None, *, n_legs: int = 2, eligible: bool = True, won: bool | None = None, p_joint: float | None = 0.3,
        known: datetime = T0 + timedelta(hours=1), day: int = 0, markets: tuple[str, ...] = ("1X2",)) -> dict[str, Any]:
    done = won is not None
    return {"id": i, "n_legs": n_legs, "structure": "distinct", "scope": "same_day", "band": "5_to_10", "eligible": eligible, "p_joint": p_joint,
            "known_at": known, "day": day, "pick_ids": picks if picks is not None else [10_000 + i], "markets": list(markets),
            "result": None if not done else ("won" if won else "lost"), "profit_units": None if not done else (1.5 if won else -1.0)}


def hyp(**kw: Any) -> pt.Hypothesis:
    base: dict[str, Any] = {"key": "h_test", "title": "t", "statement": "s", "metric": "hit_rate", "group": {"n_legs": 3}, "baseline": {"n_legs": 2},
                            "direction": "less", "registered_at": T0}
    return pt.Hypothesis(**{**base, **kw})


def test_combinations_that_share_a_selection_are_one_cluster() -> None:
    rows = [row(1, [1, 2]), row(2, [2, 3]), row(3, [3, 4]), row(4, [9]), row(5, [8, 9])]
    comp = pt.clusters(rows)
    assert comp[1] == comp[2] == comp[3], "a chain of shared selections is one cluster"
    assert comp[4] == comp[5] and comp[4] != comp[1]
    assert len(set(comp.values())) == 2


def test_the_value_of_a_combination_depends_on_the_metric_and_pending_or_void_do_not_count() -> None:
    won, lost = row(1, won=True, p_joint=0.25), row(2, won=False, p_joint=0.25)
    assert (pt.value(won, "hit_rate"), pt.value(lost, "hit_rate")) == (1.0, 0.0)
    assert pt.value(won, "optimism") == 0.25 - 1.0 and pt.value(lost, "optimism") == 0.25
    assert pt.value(won, "roi") == 1.5 and pt.value(lost, "roi") == -1.0
    assert pt.value(row(3), "hit_rate") is None, "pending"
    assert pt.value({**won, "result": "void"}, "hit_rate") is None
    assert pt.value(row(4, won=True, p_joint=None), "optimism") is None, "no joint probability: no optimism"


def test_filters_understand_columns_ranges_and_markets() -> None:
    r = row(1, n_legs=4, markets=("AH", "OU"))
    assert pt.matches(r, {}) and pt.matches(r, {"n_legs": 4, "eligible": True}) and not pt.matches(r, {"n_legs": 3})
    assert pt.matches(r, {"n_legs_gte": 4}) and not pt.matches(r, {"n_legs_gte": 5}) and pt.matches(r, {"n_legs_lte": 4})
    assert pt.matches(r, {"has_market": "AH"}) and not pt.matches(r, {"has_market": "BTTS"})
    assert pt.matches(r, {"lacks_market": "BTTS"}) and not pt.matches(r, {"lacks_market": "OU"})


def test_the_adjustment_for_many_comparisons_is_benjamini_hochberg() -> None:
    q = pt.benjamini_hochberg([0.01, 0.04, 0.03, 0.005, None])
    assert q == [0.02, 0.04, 0.04, 0.02, None]
    assert pt.benjamini_hochberg([None, None]) == [None, None] and pt.benjamini_hochberg([0.9]) == [0.9]


def test_a_hypothesis_without_settled_combinations_after_its_registration_is_only_registered() -> None:
    out = pt.evaluate(hyp(), [row(1, n_legs=3), row(2, n_legs=2)])
    assert out["rung"] == "registrada" and out["n_group"] == 0 and out["difference"] is None


def test_only_combinations_known_after_the_registration_count() -> None:
    before = T0 - timedelta(minutes=1)
    rows = [row(i, n_legs=3, won=False, known=before) for i in range(1, 40)] + [row(100 + i, n_legs=2, won=True, known=before) for i in range(1, 40)]
    out = pt.evaluate(hyp(), rows)
    assert out["rung"] == "registrada" and out["n_group"] == 0 and out["n_baseline"] == 0, "data that existed before the hypothesis cannot test it"
    later = [row(i, n_legs=3, won=False) for i in range(1, 5)] + [row(100 + i, n_legs=2, won=True) for i in range(1, 5)]
    assert pt.evaluate(hyp(), later)["n_group"] == 4


def test_a_big_difference_on_few_independent_clusters_is_only_an_observation() -> None:
    rows = [row(i, n_legs=3, won=False) for i in range(1, 11)] + [row(100 + i, n_legs=2, won=True) for i in range(1, 11)]
    out = pt.evaluate(hyp(), rows)
    assert out["difference"] == -1.0 and out["matches_expected_direction"] is True
    assert out["rung"] == "observacion" and out["clusters_group"] == 10


def test_a_thousand_combinations_over_one_selection_are_one_cluster_not_a_thousand_observations() -> None:
    rows = [row(i, [1, 2, i + 50_000], n_legs=3, won=False) for i in range(1, 401)] + [row(1000 + i, [3, 4, i + 90_000], n_legs=2, won=True) for i in range(1, 401)]
    out = pt.evaluate(hyp(), rows)
    assert out["n_group"] == 400 and out["clusters_group"] == 1 and out["clusters_baseline"] == 1
    assert out["rung"] == "observacion", "400 combinations on one shared selection are one independent observation"


def test_enough_independent_clusters_and_days_can_sustain_a_real_difference_and_not_an_absent_one() -> None:
    def build(rate_g: float, rate_b: float) -> list[dict[str, Any]]:
        rows = []
        for i in range(300):
            rows.append(row(i, n_legs=3, won=(i % 100) < rate_g * 100, day=i % 30))
            rows.append(row(1000 + i, n_legs=2, won=(i % 100) < rate_b * 100, day=i % 30))
        return rows

    real = pt.evaluate_all([hyp()], build(0.2, 0.6))["hypotheses"][0]
    assert real["rung"] == "sustentada" and real["q_value"] is not None and real["q_value"] < pt.ALPHA and real["ci95"][1] < 0
    none = pt.evaluate_all([hyp()], build(0.4, 0.4))["hypotheses"][0]
    assert none["rung"] == "no_sustentada" and none["ci95"][0] <= 0 <= none["ci95"][1]


def test_many_clusters_but_too_few_days_stay_exploratory() -> None:
    rows = []
    for i in range(300):
        rows.append(row(i, n_legs=3, won=i % 5 == 0, day=i % 5))
        rows.append(row(1000 + i, n_legs=2, won=i % 5 != 0, day=i % 5))
    out = pt.evaluate_all([hyp()], rows)["hypotheses"][0]
    assert out["days"] == 5 and out["rung"] == "exploratoria", "a few good days are not a finding"


def test_the_same_data_gives_the_same_answer() -> None:
    rows = [row(i, n_legs=3, won=i % 3 == 0, day=i % 7) for i in range(80)] + [row(500 + i, n_legs=2, won=i % 2 == 0, day=i % 7) for i in range(80)]
    assert pt.evaluate(hyp(), rows) == pt.evaluate(hyp(), rows)


def test_the_optimism_metric_leaves_out_combinations_without_a_joint_probability() -> None:
    rows = [row(i, n_legs=3, won=False, p_joint=0.3) for i in range(1, 6)] + [row(50 + i, n_legs=3, won=False, p_joint=None) for i in range(1, 6)]
    rows += [row(100 + i, n_legs=2, won=True, p_joint=0.5) for i in range(1, 6)]
    out = pt.evaluate(hyp(metric="optimism", direction="greater"), rows)
    assert out["n_group"] == 5 and out["n_baseline"] == 5 and out["mean_group"] == 0.3 and out["mean_baseline"] == -0.5


def test_the_pre_registered_hypotheses_are_well_formed_and_unique() -> None:
    keys = [h["key"] for h in PREREGISTERED]
    assert len(keys) == len(set(keys)) >= 8
    for h in PREREGISTERED:
        assert h["metric"] in pt.METRICS and h["direction"] in pt.DIRECTIONS and h["group"] != h["baseline"]
        assert len(definition_sha(h)) == 64 and h["title"] and h["statement"]
        for flt in (h["group"], h["baseline"]):
            for k in flt:
                assert k.removesuffix("_gte").removesuffix("_lte") in {"n_legs", "structure", "scope", "band", "eligible", "has_market", "lacks_market",
                                                                     "p_joint"}  # IA-281: the joint probability, a column of the rows
    assert definition_sha(PREREGISTERED[0]) == definition_sha(dict(PREREGISTERED[0], title="otro titulo", statement="otra"))
    assert definition_sha(PREREGISTERED[0]) != definition_sha(dict(PREREGISTERED[0], metric="roi"))


def test_ia281_six_more_hypotheses_on_known_columns() -> None:
    """IA-281 (C-26): the new hypotheses filter only on what the evaluation rows carry, each compares two disjoint groups, and the thresholds stay."""
    from fbi.parlaylab import patterns as pt

    new = {"una_seleccion_menos_optimista_que_dos", "largas_mas_optimistas_que_cortas", "conjunta_baja_mas_optimista",
           "cuota_combinada_baja_acierta_mas", "doble_oportunidad_menos_optimista", "pocas_selecciones_mejor_retorno"}
    by = {h["key"]: h for h in PREREGISTERED}
    assert new <= set(by) and len(PREREGISTERED) == 16
    columns = {"eligible", "n_legs", "band", "structure", "scope", "p_joint", "combined_odds"}
    for key in new:
        h = by[key]
        assert h["metric"] in pt.METRICS and h["direction"] in pt.DIRECTIONS
        for flt in (h["group"], h["baseline"]):
            for k in flt:
                assert k in {"has_market", "lacks_market"} or k.removesuffix("_gte").removesuffix("_lte") in columns, (key, k)
    rows = [{"eligible": True, "n_legs": n, "p_joint": p, "band": b, "markets": m}
            for n, p, b, m in ((1, 0.5, "lt2_5", ["DC"]), (2, 0.35, "lt2_5", ["1X2"]), (4, 0.08, "5_to_10", ["OU"]), (7, 0.01, "ge25", ["AH"]))]
    for key in new:
        g, b = by[key]["group"], by[key]["baseline"]
        assert not any(pt.matches(r, g) and pt.matches(r, b) for r in rows), f"{key}: one row in both groups"
    assert (pt.MIN_CLUSTERS_TEST, pt.MIN_DAYS) == (200, 28)
