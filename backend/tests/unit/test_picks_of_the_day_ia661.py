"""The picks of a day as the owner's message tells them (IA-661): the parts that need no database - how far an idea got, the reason of a match without a pick, and the
words of a reason said of several matches."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, get_args

import pytest

from fbi.picks.ideas import catalogue as cat
from fbi.picks.ideas import day, words

KO = datetime(2026, 12, 31, 20, 0, tzinfo=UTC)


def told(match: int, state: str = "a_la_espera") -> day.Told:
    return day.Told(pick_id=1_000_000_000_000 + match, fixture_id=match, kickoff_at=KO, competition="Liga", home="Local", away="Visitante", selection=("Gana Local", "Local win"),
                    odds=1.9, bookmaker="Bet365", pct=55, pays=True, state=state, note=None, apart=False, front=False, result=None)


def idea(why: str | None, outcome: str = "sin_pick") -> dict[str, Any]:
    return {"idea": "abierto", "outcome": outcome, "why_not": why}


def test_every_reason_of_the_catalogue_has_its_place_and_no_other_does() -> None:
    assert sorted(day.REACHED) == sorted(get_args(cat.WhyNot)) and len(set(day.REACHED)) == len(day.REACHED)
    assert day.REACHED[0] == "otra_idea" and day.REACHED[-1] == "en_duda", "the one of a match that has a pick first, and the one a line-up away from a pick last"


def test_a_match_is_told_by_the_idea_that_got_nearest_to_a_pick() -> None:
    assert day.furthest([idea("sin_razones"), idea("precio_corto"), idea("en_contra")]) == idea("precio_corto")
    assert day.furthest([idea("en_estudio", "estudio"), idea("sin_cifra")]) == idea("en_estudio", "estudio"), "what is kept to be studied is no pick"
    assert day.furthest([idea(None, "pick"), idea("otra_idea")]) == idea("otra_idea"), "the idea that gave the pick is not a reason"
    assert day.furthest([idea(None, "pick")]) is None and day.furthest([]) is None
    assert day.furthest([idea("de_otro_catalogo"), idea("sin_buscar")]) == idea("sin_buscar"), "a reason this code does not know tells nothing"


def test_the_matches_without_a_pick_are_counted_by_their_reason_and_the_most_frequent_comes_first() -> None:
    read: list[dict[str, Any]] = [
            {"fixture_id": 1, "ideas": [idea(None, "pick"), idea("otra_idea")]},  # has its pick
            {"fixture_id": 2, "ideas": [idea("sin_razones"), idea("en_contra")]},
            {"fixture_id": 3, "ideas": [idea("sin_razones"), idea("precio_corto")]},
            {"fixture_id": 4, "ideas": [idea("en_contra")]},
            {"fixture_id": 5, "ideas": [idea("precio_corto"), idea("sin_cifra")]},  # the one of its only pick, withdrawn, tells it
            {"fixture_id": 6, "ideas": None}]  # read, and nothing kept of its ideas: it is not given a reason
    found = day.without(read, [told(1)], [told(5, "retirado")])
    assert [(w.code, w.matches) for w in found] == [("en_contra", 2), ("retirado", 1), ("precio_corto", 1)], "at a tie, the nearest to a pick first"
    assert found[0].text == words.why_not({"why_not": "en_contra"}) and found[1].text[0] == "Tenían un pick y se retiró o se cambió."
    assert day.without(read, [told(1), told(5)], [told(5, "retirado")])[-1].code == "precio_corto", "a match with one pick standing and one withdrawn has a pick"
    assert day.without([], [], []) == ()


@pytest.mark.parametrize("code", [*day.REACHED, day.WITHDRAWN])
def test_a_reason_said_of_several_matches_is_a_whole_sentence_in_both_languages(code: str) -> None:
    es, en = day.of_many(code)
    for said in (es, en):
        assert said.lstrip("«“")[:1].isupper() and said.endswith(".") and "{" not in said and "  " not in said and " ." not in said and " ," not in said, said


def test_the_limits_a_reason_names_are_the_ones_of_the_catalogue() -> None:
    assert day.of_many("cuota_baja") == ("Paga menos de 1,30: no sale como pick suelto.", "It pays under 1.30: it is no pick by itself.")
    assert day.of_many("condiciones")[0] == "De 2,20 a 3,00 pedimos más, y no lo cumple." and day.of_many("en_estudio")[0] == "Paga más de 3,00: queda en estudio."
    assert day.of_many("sin_razones") == words.why_not({"why_not": "sin_razones"}), "a reason without figures is said as the page says it of one match"
