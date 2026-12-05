"""The explanation of a pick (``pick-explanation-v1``): six parts written only from the plan of six questions and the pick's own record -
the selection, what backs it, what is against it (the contrary fact and the CONFLICTS between the decision and the evidence), the price,
the limits and the audit apart. Nothing is made up: a selection nothing backs says so (``sin_respaldo``)."""

from __future__ import annotations

import re
from datetime import timedelta
from pathlib import Path
from typing import Any

from fbi.chronicle import pick_explanation as pe
from fbi.chronicle import plan_v2 as p2
from fbi.narrative.job import FORBIDDEN, fold

from .test_chronicle_plan import AT
from .test_chronicle_plan_v2 import HOME_WIN, plan

DECIDED = AT - timedelta(hours=5)


def pick(**changes: Any) -> pe.PickIn:
    base: dict[str, Any] = {
        "pick_id": 7, "fixture_id": 11, "market": "1X2", "selection": "Home", "line": 0.0, "odds": 2.60, "decided_at": DECIDED,
        "data_cutoff": DECIDED - timedelta(hours=2), "p_calibrated": 0.58, "p_fair": 0.39, "houses": 6, "mode": "shadow", "qualified": False,
        "reasons": ("this model version has no stored walk-forward backtest",)}
    return pe.PickIn(**(base | changes))


def said(e: pe.Explanation, part: str, lang: str = "es") -> str:
    return " ".join(getattr(s, lang) for s in e.part(part).statements)


def test_six_parts_in_their_order_in_both_languages() -> None:
    e = pe.explain(pick(), plan())
    assert tuple(p.code for p in e.parts) == pe.PARTS == ("seleccion", "fundamento", "en_contra", "cuota", "limites", "auditoria")
    assert e.version == "pick-explanation-v2" and e.plan_hash == plan().hash
    assert all(s.es and s.en for p in e.parts for s in p.statements)
    assert pe.explain(pick(), plan()) == e, "the same inputs, the same explanation"
    assert e.as_json()["parts"][0]["code"] == "seleccion"


def test_what_backs_a_selection_are_facts_of_the_plan_with_their_sample() -> None:
    e = pe.explain(pick(), plan())
    facts = e.part("fundamento").statements
    assert 1 <= len(facts) <= pe.MAX_FACTS and all(s.code == "hecho_a_favor" and s.facts and s.params["sample"] for s in facts)
    assert e.may_explain and e.verdict in (pe.EXPLICABLE, pe.EN_CONFLICTO)
    assert "Ningún dato" not in said(e, "fundamento")


def test_a_selection_nothing_backs_says_so_and_is_not_justified() -> None:
    nothing = plan(stats=())
    e = pe.explain(pick(), nothing)
    assert e.verdict == pe.SIN_RESPALDO and not e.may_explain
    assert e.codes("fundamento") == ("sin_respaldo",) and "no se inventa" in said(e, "fundamento")


def test_the_contrary_fact_is_always_there_when_the_plan_has_one() -> None:
    e = pe.explain(pick(), plan())
    assert e.codes("en_contra")[0] == "hecho_en_contra"
    assert e.part("en_contra").statements[0].facts


def test_the_pick_figure_against_the_single_figure_is_a_conflict() -> None:
    assert HOME_WIN.p is not None
    e = pe.explain(pick(p_calibrated=HOME_WIN.p + 0.12), plan())
    assert "cifra_distinta" in e.conflicts and e.verdict == pe.EN_CONFLICTO
    near = pe.explain(pick(p_calibrated=HOME_WIN.p + 0.02), plan())
    assert "cifra_distinta" not in near.conflicts


def test_models_that_disagree_are_said_with_their_range_and_the_old_ones() -> None:
    siblings = [pe.SiblingIn(261, 0.434, DECIDED - timedelta(days=4)), pe.SiblingIn(262, 0.447, DECIDED - timedelta(days=4))]
    e = pe.explain(pick(p_calibrated=0.501), plan(), siblings=siblings)
    s = next(x for x in e.part("en_contra").statements if x.code == "modelos_en_desacuerdo")
    assert s.params == {"low": 43, "high": 50, "models": 3, "old": 2} and "43 %" in s.es and "50 %" in s.es and "2 con datos" in s.es
    agree = pe.explain(pick(p_calibrated=0.45), plan(), siblings=[pe.SiblingIn(261, 0.44, None)])
    assert "modelos_en_desacuerdo" not in agree.conflicts


def test_a_review_that_downgraded_it_before_the_match_is_against_it_and_one_after_is_not() -> None:
    before = pe.ReviewIn("batch", "DOWNGRADE", AT - timedelta(hours=1), "ventaja sin respaldo en el contexto")
    after = pe.ReviewIn("batch", "DOWNGRADE", AT + timedelta(minutes=5))
    e = pe.explain(pick(), plan(), reviews=[before, pe.ReviewIn("rules", "APPROVE", AT - timedelta(hours=2)), after], kickoff=AT)
    s = [x for x in e.part("en_contra").statements if x.code == "revision_la_rebaja"]
    assert len(s) == 1 and "ventaja sin respaldo" in s[0].es
    assert [x.params["decision"] for x in e.part("auditoria").statements if x.code == "revision"] == ["APPROVE", "DOWNGRADE"]


def test_the_same_downgrade_repeated_every_hour_is_one_conflict_with_its_count() -> None:
    hourly = [pe.ReviewIn("batch", "DOWNGRADE", AT - timedelta(hours=h), "ventaja sin respaldo") for h in range(1, 31)]
    other = pe.ReviewIn("rules", "REJECT", AT - timedelta(minutes=30))
    e = pe.explain(pick(), plan(), reviews=[*hourly, other], kickoff=AT)
    s = [x for x in e.part("en_contra").statements if x.code == "revision_la_rebaja"]
    assert len(s) == 2 and sorted(x.params["times"] for x in s) == [1, 30]
    assert e.conflicts.count("revision_la_rebaja") == 2, "one per distinct review, not one per hour"
    many = next(x for x in s if x.params["times"] == 30)
    assert "30 veces" in many.es and "30 times" in many.en
    assert len([x for x in e.part("auditoria").statements if x.code == "revision"]) >= 1, "the audit still lists the reviews in order"


def test_old_data_when_it_was_chosen_is_a_conflict() -> None:
    e = pe.explain(pick(data_cutoff=DECIDED - timedelta(days=4)), plan())
    s = next(x for x in e.part("en_contra").statements if x.code == "datos_viejos")
    assert s.params["hours"] == 96


def test_the_price_needs_three_houses_and_a_difference_is_not_proof() -> None:
    ok = pe.explain(pick(), plan())
    assert ok.codes("cuota") == ("cuota_tomada", "probabilidad_implicita", "mercado_justo", "diferencia")
    d = next(x for x in ok.part("cuota").statements if x.code == "diferencia")
    assert d.params == {"mine": 58, "fair": 39, "points": 19} and "no prueba" in d.es and "does not prove" in d.en
    one = pe.explain(pick(houses=1), plan())
    assert one.codes("cuota") == ("cuota_tomada", "referencia_insuficiente") and "1 casas" in said(one, "cuota")
    none = pe.explain(pick(houses=None, p_fair=None), plan())
    assert none.codes("cuota")[-1] == "referencia_insuficiente" and "sin dato" in said(none, "cuota")


def test_the_limits_say_it_is_an_evaluation_selection_and_why() -> None:
    e = pe.explain(pick(), plan())
    first = e.part("limites").statements[0]
    assert first.code == "seleccion_de_evaluacion" and "backtest" in first.es
    published = pe.explain(pick(mode="published", qualified=True, reasons=()), plan())
    assert "seleccion_de_evaluacion" not in published.codes("limites")
    assert {"busqueda_web", "nivel_de_evidencia"} <= set(e.codes("limites"))


def test_the_audit_is_apart_and_a_kickoff_change_is_never_a_reason() -> None:
    e = pe.explain(pick(), plan(), kickoff_changes=1)
    audit = e.part("auditoria")
    assert [s.code for s in audit.statements][:2] == ["elegido", "cambio_de_horario"]
    assert "no un argumento deportivo" in audit.statements[1].es
    for part in ("seleccion", "fundamento", "en_contra", "cuota", "limites"):
        assert "horario" not in said(e, part) and "hora de inicio" not in said(e, part)


def test_no_statement_uses_a_word_of_certainty_or_betting() -> None:
    e = pe.explain(pick(p_calibrated=0.7), plan(), siblings=[pe.SiblingIn(1, 0.4, DECIDED - timedelta(days=3))],
                   reviews=[pe.ReviewIn("batch", "DOWNGRADE", AT - timedelta(hours=1), "sin respaldo")], kickoff_changes=1, kickoff=AT)
    thin = pe.explain(pick(houses=1, mode="published", qualified=True, reasons=()), plan(stats=()))
    for explanation in (e, thin):
        for part in explanation.parts:
            for s in part.statements:
                for lang in pe.LANGS:
                    assert FORBIDDEN[lang].search(fold(getattr(s, lang))) is None, getattr(s, lang)


def test_it_is_pure() -> None:
    text = Path(pe.__file__).read_text(encoding="utf-8")
    assert re.findall(r"^(?:from|import) fbi[\w.]*.*$", text, flags=re.M) == ["from fbi.chronicle import plan_v2, quick_reading",
                                                                                "from fbi.picks.why import WHY_VERSION, why_short_of"]
    assert not re.search(r"psycopg|datetime\.now|\.execute\(|os\.environ|anthropic|random", text)
    assert p2.MIN_BOOKS == pe.MIN_HOUSES


def test_a_fact_that_goes_against_the_selection_never_backs_it() -> None:
    """UX found in production (2 Dec 2026) that the older explanation of a pick listed «the team does not win in its last six» as a reason in
    favour of «Home wins». In this explanation the direction is the plan's own (``relation``): what backs a selection is only what favours it, and
    what goes against it is only in ``en_contra``."""
    for focus_plan in (plan(), plan(stats=plan().items[:0])):
        e = pe.explain(pick(), focus_plan)
        by = focus_plan.by_id()
        for s in e.part("fundamento").statements:
            for fact_id in s.facts:
                assert by[fact_id].relation == p2.FAVOUR, (s.code, fact_id)
        for s in e.part("en_contra").statements:
            if s.code == "hecho_en_contra":
                assert all(by[f].relation == p2.AGAINST for f in s.facts)
