"""IA-670 (``triage-v2``): the rule the owner approved once classifies what waits - joins what repeats itself, puts away what has no sample and what speaks of the method of
before -, never invents a group for what it cannot read, and never moves what the owner opened or took out of the archive. Titles are the real ones."""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from fbi.research import cycle_state, exp_protocol, verdicts
from fbi.research import triage as tr

NOW = datetime(2026, 12, 31, 13, tzinfo=UTC)


def item(i: int, title: str, *, n: int | None = 900, text: str = "", status: str = "PROPOSED", by: str = "system", **more: Any) -> tr.Item:
    more.setdefault("since", NOW - timedelta(days=3))
    return tr.Item(i, title, text, status, by, "models", n, **more)


@pytest.mark.parametrize(("title", "group"), [
    ("Sobreestimación sistemática de la probabilidad de empate en 1X2", "p_model_draw"),
    ("Calibrar hacia el mercado la probabilidad de empate en 1X2 (sobreestimación sistemática)", "p_model_draw"),
    ("Encoger p_model hacia el mercado en apuestas al empate y a cuotas largas", "p_model_draw"),
    ("Encoger las probabilidades del modelo hacia el mercado en cuotas altas (>=3.4)", "p_model_high_odds"),
    ("Calibrar p_model en cuotas largas (≥3.5) con encogimiento hacia el mercado", "p_model_high_odds"),
    ("Sobreconfianza del modelo en Under y AH con p_model muy por encima del mercado", "p_model_lines_under_ah"),
    ("Calibrar la probabilidad del modelo en líneas extremas de hándicap asiático y over/under", "p_model_lines_under_ah"),
    ("Las ausencias no reportadas de titulares como feature de alineación", "unreported_absences"),
    ("Señal de 'ausencia no reportada' por titulares habituales como feature", "unreported_absences"),
    ("Cambio de horario (kickoff_changed) como señal de bloqueo o descuento de confianza", "kickoff_changed"),
    ("Los picks con kickoff_changed concentran los errores de ejecución", "kickoff_changed"),
    ("Familia de líneas AH/DC correlacionadas cuenta como una sola apuesta con edge inflado", "correlated_lines"),
    ("El revisor APPROVE con confianza alta y sin señales falla en cuotas altas", "reviewer_too_lenient"),
    ("El revisor rechaza picks con CLV positivo y buen log loss del modelo: auditar su regla de rechazo", "reviewer_too_strict"),
    ("Encoger p_model hacia el mercado cuando la divergencia es muy grande (p_model/p_close > 2)", "p_model_divergence"),
])
def test_the_real_titles_land_in_the_group_they_are_about(title: str, group: str) -> None:
    assert tr.classify(item(1, title))[0] == group


def test_a_signal_a_blend_and_a_league_name_their_own_group_and_what_no_rule_reads_is_not_guessed() -> None:
    assert tr.classify(item(1, "La señal 'nothing_to_play_for' anticipa pérdidas: probar exigirla como filtro")) == ("signal:nothing_to_play_for", "exigir_como_filtro")
    assert tr.classify(item(2, "dixon_coles adds information to the close in domestic_cup: test a blend")) == ("blend:dixon_coles:domestic_cup", "mezclar_con_el_cierre")
    assert tr.classify(item(3, "El modelo es peor que el mercado en Serie A")) == ("model_in_league:serie a", "peor")
    assert tr.classify(item(4, "Algo que ninguna regla lee")) == (tr.UNCLASSIFIED, "?")


def the(items: list[tr.Item], **more: Any) -> dict[int, tr.Decision]:
    return {d.id: d for d in tr.propose(items, at=NOW, **more)}


def test_the_ones_that_say_the_same_are_joined_and_their_sample_is_counted_together() -> None:
    """Two records that both cite are one."""
    many = [item(10 + k, "Sobreestimación de empate en 1X2", n=90, seen=frozenset(range(60 * k, 60 * k + 90))) for k in range(3)]
    d = the(many)
    assert (d[10].destination, d[10].rule, d[10].sample) == ("keep", None, 210), "0-89, 60-149 and 120-209: 210 and not 270"
    for i in (11, 12):
        assert (d[i].destination, d[i].rule, d[i].merged_into) == ("archive", "duplicada", 10) and "10" in d[i].reason
    alone = the(many[:1])[10]
    assert (alone.destination, alone.rule, alone.sample) == ("archive", "sin_muestra", 90) and "200" in alone.reason


def test_one_that_repeats_what_is_already_being_tested_is_merged_into_it() -> None:
    tested = item(7, "Empates sobreestimados por el modelo", status="SHADOW", n=18)
    d = the([tested, item(20, "Sobreestimación de empate en 1X2", n=5000)])
    assert set(d) == {20}, "what is being tested is read and never moved"
    assert (d[20].rule, d[20].merged_into) == ("duplicada", 7) and "en prueba" in d[20].reason
    closed = the([item(7, "Empates sobreestimados por el modelo", status="REJECTED"), item(20, "Sobreestimación de empate en 1X2", n=5000)])
    assert closed[20].destination == "keep", "one that is over stands for nobody"


def test_fewer_matches_than_asked_and_the_method_of_before_are_put_away() -> None:
    d = the([item(1, "El modelo es peor que el mercado en Serie A", n=47, key="pattern:league:6:worse", finder="patterns-v1"),
             item(2, "La señal 'rumour_against' anticipa pérdidas: probar exigirla como filtro", n=8918, finder="patterns-v1"),
             item(3, "Price-only selection", n=925, key="audit:price_only:v1"), item(4, "Cuotas altas: encoger p_model hacia el mercado", n=None)])
    assert (d[1].rule, "método de antes" in d[1].reason) == ("sin_muestra", True), "both are said"
    assert d[2].rule == d[3].rule == "metodo_de_antes" and d[4].rule == "sin_muestra"
    assert all(x.destination == "archive" for x in d.values())


def test_what_a_measurement_in_force_answers_is_not_asked_again() -> None:
    d = the([item(1, "elo_ologit adds information to the close in domestic_cup: test a blend", n=512)])[1]
    assert (d.destination, d.rule) == ("archive", "ya_respondida") and "cal-logit2-v1" in d.reason


def test_what_cannot_be_checked_and_what_lowers_a_threshold_are_put_away() -> None:
    d = the([item(1, "El clima como feature del modelo de goles"), item(2, "Cuotas altas: bajar el umbral de aprobación para recuperar picks")])
    assert (d[1].rule, d[2].rule) == ("no_comprobable", "fuera_de_alcance")


def test_one_with_its_test_written_goes_to_it_and_one_without_waits_a_month_and_no_more() -> None:
    written = the([item(1, "Las ausencias no reportadas como feature", key="ai:485bcb5f89c0c1013829f3b2")])[1]
    assert (written.destination, written.rule) == ("experiment", None) and "EXP-E10" in written.reason
    young = item(2, "Cuotas altas: encoger p_model hacia el mercado", since=NOW - timedelta(days=31))
    old = item(2, "Cuotas altas: encoger p_model hacia el mercado", since=NOW - timedelta(days=31, hours=1))
    assert the([young])[2].destination == "keep" and "31/12/2026" in the([young])[2].reason
    assert (the([old])[2].destination, the([old])[2].rule) == ("archive", "sin_prueba")


def test_what_is_the_owners_the_rule_never_moves() -> None:
    d = the([item(1, "El clima como feature", by="owner", n=None), item(2, "Sobreestimación de empate en 1X2", n=6, reopened=True, finder="patterns-v1"),
             item(3, "Sesgo de empate sobrestimado en el modelo", n=6)])
    assert d[1].destination == d[2].destination == "keep" and "usted" in d[1].reason and "archivo" in d[2].reason
    assert d[3].rule == "sin_muestra", "and his does not stand for the others: they are judged on their own"


def test_what_no_rule_reads_stands_alone_and_is_never_merged_by_guess() -> None:
    d = the([item(1, "Algo raro"), item(2, "Otra cosa que ninguna regla lee")])
    assert {x.group for x in d.values()} == {f"{tr.UNCLASSIFIED}:1", f"{tr.UNCLASSIFIED}:2"} and all(x.merged_into is None for x in d.values())


def test_every_waiting_hypothesis_gets_exactly_one_destination_with_its_reason_and_the_counts_add_up() -> None:
    items = [item(i, t, n=30 * i) for i, t in enumerate(["Sobreestimación de empate", "Calibrar empate", "Empates sobreestimados", "Ausencias no reportadas como feature", "Algo raro",
                                                         "El clima manda"], start=1)]
    decisions = tr.propose(items, at=NOW)
    s = tr.summary(decisions)
    assert [d.id for d in decisions] == [1, 2, 3, 4, 5, 6] and all(d.reason for d in decisions)
    assert s["total"] == 6 == sum(s["by_destination"].values()) == sum(g["n"] for g in s["groups"])
    assert s["by_rule"]["duplicada"] == 2 and s["by_rule"]["sin_muestra"] == 4
    assert "6 en espera" in tr.lines(decisions)[0] and len(tr.lines(decisions, {i.id: i for i in items})) > len(tr.lines(decisions))
    assert tr.plain("  Cuotas   LARGAS: Sobreestimación ") == "cuotas largas: sobreestimacion"


def test_the_rule_is_the_one_the_owner_approved() -> None:
    assert (tr.VERSION, tr.MIN_MATCHES, tr.WAITS.days, f"{tr.APPROVED_ON:%Y-%m-%d}", tr.UNTRIAGED_LIMIT) == ("triage-v2", 200, 31, "2026-12-31", 20)
    assert tr.RULES[:3] == ("duplicada", "sin_muestra", "metodo_de_antes"), "his words, in his order: las repetidas, la que no tiene muestra mínima, las del método de antes"
    assert pytest.approx(0.106, abs=0.001) == 3 * (0.25 / tr.MIN_MATCHES) ** 0.5
    assert {("PROPOSED", "ARCHIVED"), ("PROPOSED", "ACCEPTED")} == cycle_state.RULE_MAY


@pytest.mark.parametrize(("title", "text", "group"), [
    ("Sobreconfianza del modelo en selecciones contrarias al mercado (cuotas largas, AH y Under)",
     "El rechazo fue correcto en la mayoría de los casos", "p_model_lines_under_ah"),
    ("Encoger p_model en cuotas largas (visitante/local ≥3.5) hacia el mercado",
     "Varios rechazos de cuotas largas fueron MODEL_ERROR", "p_model_high_odds"),
    ("Líneas Over/Under en Primeira Liga: p_model muy por encima del cierre con movimiento de precio adverso",
     "probar en backtesting un filtro o una penalización del edge según el price_move", "p_model_lines_under_ah"),
    ("Usar el movimiento de precio contra el modelo como feature de contexto",
     "una feature que combine esa señal con las ausencias del lado elegido; también hay ausencias no reportadas de titulares", "price_move_against"),
    ("Revisor LLM: los DOWNGRADE por rumores o rotación aciertan menos de lo que sugiere su señal",
     "Los DOWNGRADE sin señales también fallan", "reviewer_too_strict"),
])
def test_the_title_is_read_before_the_text_ia373(title: str, text: str, group: str) -> None:
    """IA-373 (the triage of 13-dic-2026): a rule that met a word of the TEXT beat the rule the TITLE is about - 5 of 26 «duplicadas»
    were merged into a hypothesis of the opposite sense («relajar el revisor», for the word «rechazo») or of another variable."""
    assert tr.classify(item(1, title, text=text))[0] == group


def test_a_rejection_filter_by_a_signal_is_the_signal_as_a_filter_ia373() -> None:
    assert tr.classify(item(1, "Evaluar un filtro de rechazo por market_against_strong con control de correlación entre líneas",
                            text="el rechazo por esas señales")) == ("signal:market_against_strong", "exigir_como_filtro")


def test_what_the_title_does_not_say_is_still_read_in_the_text() -> None:
    assert tr.classify(item(1, "Encoger p_model hacia el mercado en 1X2 de selecciones/amistosos (Nations League, Amistosos)",
                            text="en cuotas largas de selecciones")) == ("p_model_high_odds", "encoger_hacia_el_mercado")
    assert tr.classify(item(2, "Una hipótesis sin palabras de ninguna regla", text="ninguna tampoco")) == (tr.UNCLASSIFIED, "?")


def test_the_twelve_he_signed_had_no_test_and_say_what_answered_them_ia694() -> None:
    tested = {key for keys in exp_protocol.TESTS.values() for key in keys}
    assert len(tr.SETTLED) == 12 and not tested & set(tr.SETTLED), "one with its test written is not put away"
    for key, why in tr.SETTLED.items():
        assert why.rule in tr.RULES and why.reason[0].islower() and not why.reason.endswith("."), key
        assert not re.search(r"\b(IA|EXP|RP|SA)-|cal-logit|_", why.reason), f"{key}: he reads it in his console"
        assert (why.into is None) == ("{id}" not in why.reason) == (why.rule != "duplicada"), key
        assert why.into is None or why.into in tested, "what it is joined to has its test"
    assert set(tr.SAID) == set(verdicts.VERDICTS)
