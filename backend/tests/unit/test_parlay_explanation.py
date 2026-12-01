"""The explanation of a parlay (``parlay-explanation-v1``): nine checks from the parlay as it was stored and the explanation of each pick, the
joint risk as «1 in N» with what each selection does to the whole, and the rule that what cannot be measured is said, not assumed."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from fbi.chronicle import parlay_explanation as px
from fbi.narrative.job import FORBIDDEN, fold

READY = datetime(2026, 12, 1, 5, 0, tzinfo=UTC)


def leg(n: int, **changes: Any) -> px.LegIn:
    base: dict[str, Any] = {"leg_no": n, "fixture_id": 100 + n, "home_team_id": 10 * n, "away_team_id": 10 * n + 1, "competition_id": n,
                            "odds": 2.0, "p_low": 0.5, "price_at": READY - timedelta(hours=1), "status": "PENDING", "verdict": "explicable",
                            "qualified": False, "conflicts": ()}
    return px.LegIn(**(base | changes))


def parlay(legs: tuple[px.LegIn, ...] | None = None, **changes: Any) -> px.ParlayIn:
    legs = legs or (leg(1, odds=2.60, p_low=0.492), leg(2, odds=2.37, p_low=0.501), leg(3, odds=1.61, p_low=0.666))
    base: dict[str, Any] = {"parlay_id": 117, "source": "evaluation", "combined_odds": 9.92, "p_all_low": 0.1642, "ready_at": READY, "legs": legs}
    return px.ParlayIn(**(base | changes))


def test_the_parlay_of_the_captures_is_combinable_and_says_what_it_cannot_measure() -> None:
    e = px.explain(parlay())
    assert tuple(c.code for c in e.checks) == px.CHECKS and e.verdict == px.COMBINABLE and e.failed() == ()
    assert e.unmeasured() == ("dependencia",), "different matches are assumed independent and the text says nobody measured it"
    assert "no hay una medida" in e.check("dependencia").es and "no measure" in e.check("dependencia").en
    assert e.check("probabilidad_conjunta").params == {"product": 0.1642, "stored": 0.1642}
    assert "cota prudente" in e.check("probabilidad_conjunta").es
    assert e.check("cuota_combinada").state == px.CUMPLE and e.check("no_es_recomendacion").params["evaluation"] is True


def test_the_joint_risk_is_one_in_n_with_the_weakest_and_what_each_selection_does() -> None:
    e = px.explain(parlay())
    assert e.one_in == 6 and e.weakest == 1 and "1 de cada 6" in e.risk_es and "Un solo fallo pierde" in e.risk_es and "1 time in 6" in e.risk_en
    without_one = next(x for x in e.effects if x.leg_no == 1)
    assert round(without_one.p_without, 4) == round(0.501 * 0.666, 4) and round(without_one.odds_without, 2) == round(2.37 * 1.61, 2)
    assert px.explain(parlay((leg(1),), combined_odds=2.0, p_all_low=0.5)).effects == (), "one selection has nothing to be taken away from"


def test_two_selections_of_one_match_make_it_not_combinable() -> None:
    legs = (leg(1, fixture_id=7), leg(2, fixture_id=7, home_team_id=10, away_team_id=11), leg(3))
    e = px.explain(parlay(legs, combined_odds=8.0, p_all_low=0.125))
    assert e.verdict == px.NO_COMBINABLE and {"partidos_distintos", "dependencia"} <= set(e.failed())


def test_a_team_twice_or_three_of_one_competition_fail_the_distinct_check() -> None:
    twice = px.explain(parlay((leg(1, home_team_id=5), leg(2, away_team_id=5)), combined_odds=4.0, p_all_low=0.25))
    assert "partidos_distintos" in twice.failed() and twice.check("partidos_distintos").params["teams"] == [5]
    crowded = px.explain(parlay((leg(1, competition_id=9), leg(2, competition_id=9), leg(3, competition_id=9)), combined_odds=8.0, p_all_low=0.125))
    assert crowded.check("partidos_distintos").params["competitions"] == [9]


def test_a_selection_nothing_backs_cannot_be_explained_and_a_missing_explanation_is_not_assumed() -> None:
    bare = px.explain(parlay((leg(1, verdict="sin_respaldo"), leg(2)), combined_odds=4.0, p_all_low=0.25))
    assert bare.check("selecciones_explicables").state == px.NO_CUMPLE and bare.verdict == px.NO_COMBINABLE
    unknown = px.explain(parlay((leg(1, verdict=None), leg(2)), combined_odds=4.0, p_all_low=0.25))
    assert unknown.check("selecciones_explicables").state == px.SIN_MEDIR and unknown.verdict == px.COMBINABLE


def test_prices_must_be_valid_and_in_force() -> None:
    old = px.explain(parlay((leg(1, price_at=READY - timedelta(hours=4)), leg(2)), combined_odds=4.0, p_all_low=0.25))
    assert old.check("precios_vigentes").state == px.NO_CUMPLE
    unknown = px.explain(parlay((leg(1, price_at=None), leg(2)), combined_odds=4.0, p_all_low=0.25))
    assert unknown.check("precios_vigentes").state == px.SIN_MEDIR
    assert px.explain(parlay((leg(1, odds=1.0), leg(2)), combined_odds=2.0, p_all_low=0.25)).check("precios_vigentes").state == px.NO_CUMPLE


def test_the_probability_and_the_odds_must_be_the_products() -> None:
    bad_p = px.explain(parlay(p_all_low=0.30))
    assert bad_p.check("probabilidad_conjunta").state == px.NO_CUMPLE and bad_p.verdict == px.NO_COMBINABLE
    bad_odds = px.explain(parlay(combined_odds=12.5))
    assert bad_odds.check("cuota_combinada").state == px.NO_CUMPLE
    assert px.explain(parlay(combined_odds=9.9207)).check("cuota_combinada").state == px.CUMPLE, "the rounding of the stored odds is tolerated"


def test_the_settlement_must_agree_with_the_legs() -> None:
    lost = px.explain(parlay((leg(1, status="LOSS"), leg(2, status="LOSS"), leg(3)), combined_odds=9.92, p_all_low=0.164))
    assert lost.check("liquidacion").state == px.CUMPLE and "ya no puede ganar" in lost.check("liquidacion").es
    wrong = px.explain(parlay((leg(1, status="LOSS"), leg(2, status="WIN"), leg(3, status="WIN")), settled_at=READY + timedelta(hours=9), profit_units=1.5))
    assert wrong.check("liquidacion").state == px.NO_CUMPLE
    open_but_settled = px.explain(parlay(settled_at=READY + timedelta(hours=9), profit_units=-1.0))
    assert open_but_settled.check("liquidacion").state == px.NO_CUMPLE
    fine = px.explain(parlay((leg(1, status="LOSS"), leg(2, status="WIN"), leg(3, status="WIN")), settled_at=READY + timedelta(hours=9), profit_units=-1.0))
    assert fine.check("liquidacion").state == px.CUMPLE


def test_a_parlay_of_published_selections_is_not_called_evaluation() -> None:
    legs = tuple(leg(n, qualified=True) for n in (1, 2))
    e = px.explain(parlay(legs, source="qualified", combined_odds=4.0, p_all_low=0.25))
    assert e.check("no_es_recomendacion").params["evaluation"] is False


def test_the_conflicts_of_the_selections_are_pointed_to() -> None:
    e = px.explain(parlay((leg(1, conflicts=("revision_la_rebaja",)), leg(2)), combined_odds=4.0, p_all_low=0.25))
    assert e.check("conflictos_visibles").params["legs"] == [1]


def test_no_text_uses_a_word_of_certainty_or_betting() -> None:
    cases = (parlay(), parlay((leg(1, fixture_id=7), leg(2, fixture_id=7)), combined_odds=4.0, p_all_low=0.25),
             parlay((leg(1, verdict="sin_respaldo", price_at=None, status="LOSS", conflicts=("x",)), leg(2, status="PENDING")), combined_odds=4.0,
                    p_all_low=0.25, source="qualified"))
    for case in cases:
        e = px.explain(case)
        texts = [(c.es, c.en) for c in e.checks] + [(e.risk_es, e.risk_en)]
        for es, en in texts:
            assert FORBIDDEN["es"].search(fold(es)) is None, es
            assert FORBIDDEN["en"].search(fold(en)) is None, en


def test_it_is_pure_and_deterministic() -> None:
    text = Path(px.__file__).read_text(encoding="utf-8")
    assert "from fbi" not in text and "psycopg" not in text and "datetime.now" not in text
    assert px.explain(parlay()) == px.explain(replace(parlay()))
    assert px.explain(parlay()).as_json()["checks"][0]["code"] == "selecciones_explicables"
