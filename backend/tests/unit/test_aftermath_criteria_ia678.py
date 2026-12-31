"""IA-678: the nine criteria the owner's eighth axis is closed with. What each one asks, on invented accounts and sheets."""

from __future__ import annotations

import copy
import json
from typing import Any

import pytest
from scripts import aftermath_criteria as ac

from fbi.stats import club_lines, club_sheet

from .account_matches import content as sealed_content
from .account_matches import the_account


def test_a_criterion_says_how_many_hold_and_which_do_not() -> None:
    empty = ac.Criterion(5, "Los inesperados tienen sus ocho preguntas", "partidos inesperados")
    assert empty.holds is None and empty.told() == "5. Los inesperados tienen sus ocho preguntas: todavía no hay partidos inesperados."
    c = ac.Criterion(2, "Cuenta firme a las treinta horas del saque", "partidos", 0.95)
    c.count(60, 0, "10-01")
    c.count(40, 5, "11-01")
    assert c.holds is True and c.told() == "2. Cuenta firme a las treinta horas del saque: se cumple. 95 de 100 partidos (95.0 de cada 100)\n   No cumplen: 11-01 (5)"
    c.add(False, "12-01")
    assert c.holds is False and "NO SE CUMPLE. 95 de 101" in c.told() and ac.holds([c, empty]) is False and ac.holds([empty]) is True
    many = ac.Criterion(1, "Sello antes del saque", "partidos")
    for n in range(20):
        many.add(False, n)
    assert many.told().endswith("9, 10, 11 y 8 más")


@pytest.mark.parametrize(("es", "found"), [("Ganó Costa Verde porque el rival se quedó con diez.", True), ("Perdió debido a una expulsión.", True), ("Gana Fortuna Sittard Femenino.", False),
                                           ("Marcó Justo Causa.", False), ("Fortuna Sittard Femenino tuvo suerte.", True), ("Costa Verde tiró 14 veces, 2 al arco.", False)])
def test_a_sentence_that_says_why_is_found_and_a_name_is_not_one(es: str, found: bool) -> None:
    served = {"match": {"home": {"name": "Fortuna Sittard W"}, "away": {"name": "Costa Verde"}}, "men": [{"player": {"id": 1, "name": "Justo Causa"}}], "told": [{"text": {"es": es, "en": "Told."}}]}
    many, wrong = ac.causes(served)
    assert many == 2 and wrong == ([es] if found else [])


def _through_the_database(x: Any) -> Any:
    return json.loads(json.dumps(x))


def test_the_figures_of_an_account_are_the_ones_of_its_seal() -> None:
    account, seal = _through_the_database(the_account()), _through_the_database(sealed_content())
    assert ac.same_figures(account, seal) and account["expected"]
    for change in (lambda a: a["expected"][0].update(p=a["expected"][0]["p"] + 1), lambda a: a["expected"].pop(), lambda a: a["lines"].update(expected=a["lines"]["expected"] + 0.01)):
        other = copy.deepcopy(account)
        change(other)
        assert not ac.same_figures(other, seal)
    assert ac.same_figures({**account, "lines": None}, seal), "a match whose lines nobody could settle has none"


def test_a_tendency_needs_its_proof_its_sample_and_a_league() -> None:
    kind, = [v for k, v in club_lines.PROVEN.items() if k == "xg_for"]
    line = {"tag": club_sheet.TENDENCY, "n": 14, "proven": list(kind), "distance": 0.5, "error": 0.2}
    sheet = {"table": True, "ataque_defensa": {"chances": line, "allowed": {**line, "tag": club_sheet.HINT, "proven": None}}, "mercados": [{"tag": club_sheet.USUAL}]}
    assert ac.tendencies(sheet) == [True], "only what is called a tendency is asked"
    for wrong in ({"proven": None}, {"proven": [0.05, 0.0, 0.1]}, {"n": 0}, {"error": None}, {"distance": 0.3}):
        assert ac.tendencies({**sheet, "ataque_defensa": {"chances": {**line, **wrong}}}) == [False], wrong
    assert ac.tendencies({**sheet, "table": False}) == [False], "lines of a cup were never studied"
