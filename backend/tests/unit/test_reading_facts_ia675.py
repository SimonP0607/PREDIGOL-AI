"""IA-675 (SA-IA675-HECHOS): which facts of the reading say something the page's figure does not say already. Registered before the first of its matches was played, looked at twice and no
more, and told nothing of when its control speaks. Every match here is invented."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from datetime import date, timedelta
from typing import Any

import pytest

from fbi.api.services.aftermath import facts, learning, learning_say, say
from fbi.core.calendar import day_start
from fbi.picks.ideas import count_words, words
from fbi.research import protocol

MONDAY = date(2027, 2, 15)
UNTIL = day_start(date(2027, 2, 14))


def fact(code: str, points: str, went: bool | None = True) -> dict[str, Any]:
    return {"code": code, "points": points, "went": went, "weight": 1}


def match(n: int, told: Sequence[dict[str, Any]], *, p: int = 5000, winner: str = "home", days: float = 20.0, calibrated: bool = True) -> learning.Account:
    """A match whose page gave ``p`` to the home side and to more than two goals, with these facts in the two ideas of its reading."""
    seal = {"stated": [{"market": "1X2", "line": 0, "calibrated": calibrated, "p": {"Home": p, "Draw": 2500, "Away": 7500 - p}},
                       {"market": "OU", "line": 2.5, "calibrated": calibrated, "p": {"Over": p, "Under": 10000 - p}}]}
    ideas = [{"idea": "superior", "side": "home", "held": None, "for": list(told), "against": []}, {"idea": "abierto", "side": None, "held": None, "for": [], "against": list(told)}]
    return learning.Account(n, UNTIL - timedelta(days=days), 5, {"expected": [], "reading": ideas, "played": None, "surprise": None, "happened": {"result": {"winner": winner}}}, seal)


def many(n: int, share: float, *, code: str = "both_scored", points: str = "open", start: int = 0, **given: Any) -> list[learning.Account]:
    """``n`` matches with a fact that pointed where it happened in ``share`` of them. Of the even ones the home side wins a half and of the odd ones the away side a quarter, what the
    page gave them: the control says nothing."""
    def winner(i: int) -> str:
        return ("home" if i % 4 == 2 else "draw") if i % 2 == 0 else ("away" if i % 8 == 1 else "home")

    return [match(start + i, [fact(code, points, went=(i * 7919 % n) < share * n)], winner=winner(i), **given) for i in range(n)]


# ── one match ─────────────────────────────────────────────────────────────────────────────────────

def test_each_fact_counts_once_with_the_figure_of_where_it_points() -> None:
    a = match(8, [fact("form_good", "home"), fact("form_good", "home"), fact("form_good", "away", went=False), fact("both_scored", "closed", went=False), fact("tie_ahead", "draw", went=False),
                  fact("count_seen", "more"), fact("absent", "home", went=None)], p=6000)
    found = {(str(t.group), t.said, t.happened) for t in facts.rows(a)}
    assert found == {("resultado:form_good", 0.6, 1.0), ("resultado:form_good", 0.15, 0.0), ("goles:both_scored", 0.4, 0.0), ("resultado:tie_ahead", 0.25, 0.0), (facts.CONTROL, 0.6, 1.0)}
    assert len(facts.rows(a)) == 5, "the fact that is in two ideas of the match counts once; corners have no figure of the page, and what nobody knows is not a no"


@pytest.mark.parametrize("a", [
    match(1, [fact("form_good", "home")], calibrated=False),
    match(1, [fact("form_good", "home")], days=60.0),       # it was played before the protocol
    match(1, [])])
def test_without_a_calibrated_figure_or_before_the_protocol_nothing_is_read(a: learning.Account) -> None:
    assert facts.rows(a) == [] and facts.matches([a]) == 0


# ── the look ──────────────────────────────────────────────────────────────────────────────────────

def looked(accounts: Iterable[learning.Account], earlier: Sequence[dict[str, Any]] = ()) -> dict[str, Any]:
    found = facts.look(list(accounts), earlier)
    assert found is not None
    return found


@pytest.fixture(scope="module")
def first() -> dict[str, Any]:
    """Three thousand matches: one class that says more, one that adds nothing, one that happens less, and one with few matches."""
    return looked([*many(1000, 0.62, code="chances_total"), *many(1950, 0.49, code="both_scored", start=1000), *many(1500, 0.40, code="goals_seen", start=3000),
                   *many(300, 0.9, code="needs_win", start=5000)])


def test_what_a_look_answers(first: dict[str, Any]) -> None:
    assert {r["key"]: r["answer"] for r in first["rows"]} == {"goles:chances_total": "dice_mas", "goles:both_scored": "no_anade", "goles:goals_seen": "al_reves"}
    assert first["few"] == ["goles:needs_win"] and first["valid"] is True and (first["look"], first["matches"], first["protocol"]) == (1, 4750, "SA-IA675-HECHOS")


def test_it_waits_for_its_matches_and_is_looked_at_twice_and_no_more(first: dict[str, Any]) -> None:
    accounts = many(2999, 0.5)
    assert facts.look(accounts, []) is None
    once = {"facts": first}
    assert facts.look(many(8999, 0.5), [once]) is None, "the second look has its own number of matches"
    second = looked([*many(9000, 0.5, code="goals_seen"), *many(500, 0.55, code="needs_win", start=20000)], [{"facts": None}, once])
    assert second["look"] == 2 and [r["key"] for r in second["rows"]] == ["goles:needs_win"], "what the first one answered is not asked again"
    assert facts.look(many(9000, 0.5), [once, {"facts": second}]) is None


def test_when_the_control_speaks_nothing_is_told() -> None:
    wrong = looked([match(i, [fact("both_scored", "open", went=i % 3 == 0)], winner="home" if i % 2 == 0 else "away") for i in range(3000)])
    assert wrong["valid"] is False and learning.of_facts(wrong) == [] and learning.of_facts(None) == []


# ── in the report of the Monday ───────────────────────────────────────────────────────────────────

def test_the_monday_that_has_the_matches_tells_it_once() -> None:
    accounts = [*many(1500, 0.62, code="chances_total"), *many(1500, 0.49, code="both_scored", start=1500)]
    content = learning.report(learning.Given(MONDAY, UNTIL, accounts, {}))
    told = next(c for c in content["conclusions"] if c["key"] == "hechos:1")
    assert told["rung"] == "prueba" and told["sample_es"] == "3.000 partidos" and content["facts"]["look"] == 1
    assert told["es"] == ("De las 2 clases de hechos que la lectura usa a favor de una idea, 1 dice algo que la cifra de la página no decía ya (las ocasiones de los partidos de los dos); "
                          "1 no añade nada (que marcaran los dos, o no, en sus últimos partidos).")
    assert told["next_es"].startswith("Sigue la propuesta para su sí")
    after = learning.report(learning.Given(MONDAY + timedelta(days=7), UNTIL + timedelta(days=7), accounts, {}, earlier=[content]))
    assert after["facts"] is None and not [c for c in after["conclusions"] if c["key"].startswith("hechos")]


@pytest.mark.parametrize(("answers", "again", "es"), [
    (["sin_respuesta"], True, "Se mira una vez más, con 9.000 partidos."), (["sin_respuesta"], False, "Queda cerrada: no se vuelve a mirar."),
    (["dice_mas"], True, "Sigue otra prueba: si con ellos la cifra acierta más."), (["dice_mas", "al_reves"], True, "Sigue la propuesta para su sí")])
def test_what_comes_next(answers: list[str], again: bool, es: str) -> None:
    told = learning_say.after_facts({"rows": [{"key": "goles:goals_seen", "answer": a} for a in answers]}, again)
    assert told[0].startswith(es) and not say.causal(told[0]) and not say.causal(told[1])


def test_every_fact_of_the_reading_has_its_name_and_no_sentence_says_why(first: dict[str, Any]) -> None:
    assert {k.split(":")[1] for k in learning_say.FACTS} >= {c for c in words.CODES if c not in count_words.CLAUSES}, "a new fact of the reading needs its name here"
    assert not [t for pair in (*learning_say.FACTS.values(), learning_say.facts(first)) for t in pair if say.causal(t)]
    assert learning_say.facts(first)[0].endswith("1 pasa menos de lo que decía la cifra (los goles de sus últimos partidos); de 1 todavía no se sabe.")


# ── the protocol ──────────────────────────────────────────────────────────────────────────────────

def test_the_code_is_what_was_registered() -> None:
    p = protocol.require(facts.PROTOCOL)
    assert p.registered_on == "2026-12-31" and "1-ene-2027 a las 05:00 UTC" in p.data and facts.SINCE.isoformat() == "2027-01-01T05:00:00+00:00"
    assert "3.000 y a los 9.000" in p.split and facts.LOOKS == (3000, 9000) and "400 partidos" in p.min_sample and facts.LEAST == 400
    assert "Holm al 1 %" in p.primary_metric and facts.LEVEL == 0.01 and "3 puntos" in p.reject_rule and facts.SMALL == 0.03 and "el control habla" in p.reject_rule
    assert "Dos miradas y ninguna más" in p.stopping and "no cambia ninguna cifra ni ningún pick" in p.pass_rule
