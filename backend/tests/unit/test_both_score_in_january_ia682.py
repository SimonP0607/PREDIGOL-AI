"""IA-682 (SA-IA682-AMBOS): whether both teams to score is still said with more confidence than it comes in, asked of matches nobody has seen with a pair of numbers fixed beforehand.
Looked at twice and no more; it changes no figure. Every match here is invented."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, timedelta
from typing import Any

import numpy as np
import pytest

from fbi.api.services.aftermath import both, learning, learning_say, say
from fbi.core.calendar import day_start
from fbi.research import protocol

MONDAY = date(2027, 2, 15)
UNTIL = day_start(date(2027, 2, 14))


def match(n: int, p: float, goals: tuple[int, int] | None, *, days: float = 20.0, calibrated: bool = True) -> learning.Account:
    seal = {"stated": [{"market": "BTTS", "line": 0, "calibrated": calibrated, "p": {"Yes": round(10000 * p), "No": 10000 - round(10000 * p)}}]}
    result = None if goals is None else {"home": goals[0], "away": goals[1], "winner": "home"}
    return learning.Account(n, UNTIL - timedelta(days=days), 5, {"expected": [], "reading": [], "played": None, "surprise": None, "happened": {"result": result}}, seal)


def many(n: int, a: float, b: float, *, start: int = 0, seed: int = 682) -> list[learning.Account]:
    """``n`` matches the page gave between 35 and 75 %, where both scored as often as a + b logit of that says: b = 1 is a page that keeps its word."""
    rng = np.random.default_rng(seed)
    p = rng.uniform(0.35, 0.75, n)
    scored = rng.random(n) < 1 / (1 + np.exp(-(a + b * np.log(p / (1 - p)))))
    return [match(start + i, float(x), (2, 1) if y else (1, 0)) for i, (x, y) in enumerate(zip(p, scored, strict=True))]


@pytest.mark.parametrize("a", [
    match(1, 0.6, (1, 1), calibrated=False),
    match(1, 0.6, (1, 1), days=60.0),  # it was played before the protocol
    match(1, 0.6, None)])
def test_without_a_calibrated_figure_a_result_or_before_the_protocol_nothing_is_read(a: learning.Account) -> None:
    assert both.said(a) is None and both.matches([a]) == 0


def test_what_is_read_of_a_match() -> None:
    assert both.said(match(1, 0.6123, (1, 1))) == (0.6123, 1.0) and both.said(match(1, 0.4, (3, 0))) == (0.4, 0.0) and both.said(match(1, 0.4, (0, 0))) == (0.4, 0.0)


def test_it_waits_for_its_matches() -> None:
    assert both.look(many(1999, 0.0, 1.0), []) is None
    assert both.look(many(2000, 0.0, 1.0), []) is not None


def test_a_page_that_keeps_its_word_is_asked_twice_and_left_alone() -> None:
    first = both.look(many(2000, 0.0, 1.0), [])
    assert first is not None and (first["look"], first["answer"]) == (1, "sin_respuesta") and abs(first["page"][0] - 1.0) < 2 * first["page"][1]
    assert both.looked([{"both": first}]) == (1, False) and both.look(many(4999, 0.0, 1.0), [{"both": first}]) is None
    second = both.look(many(5000, 0.0, 1.0), [{"both": first}, {}])
    assert second is not None and (second["look"], second["answer"]) == (2, "se_queda")
    assert both.looked([{"both": first}, {"both": second}]) == (2, True) and both.look(many(9000, 0.0, 0.3), [{"both": first}, {"both": second}]) is None


def test_a_page_that_still_exaggerates_and_a_pair_that_puts_it_right_go_to_the_owner() -> None:
    look = both.look(many(3000, *both.PAIR), [])
    assert look is not None and look["answer"] == "se_propone" and look["page"][0] < 0.9 and abs(look["corrected"][0] - 1.0) <= 2 * look["corrected"][1] and look["gain"][0] > -look["gain"][1]
    assert look["high"]["corrected"] < look["high"]["said"] and both.looked([{"both": look}]) == (1, True)
    (told,) = learning.of_both(look)
    assert (told["key"], told["rung"]) == ("ambos:1", "su_si") and "su sí" in told["next_es"] and told["sample_es"] == "3.000 partidos"


def test_a_pair_that_does_not_put_it_right_is_said_and_closed() -> None:
    look = both.look(many(5000, 0.0, 0.1), [])
    assert look is not None and look["answer"] == "no_la_arregla"
    (told,) = learning.of_both(look)
    assert told["rung"] == "prueba" and "no lo arregla" in told["es"] and both.look(many(9000, 0.0, 0.1), [{"both": look}]) is None


def test_the_slope_is_the_one_that_was_planted() -> None:
    p = np.linspace(0.3, 0.8, 40001)
    y = 1 / (1 + np.exp(-(0.1 + 0.7 * np.log(p / (1 - p)))))
    b, error = both.slope(p, y)
    assert b == pytest.approx(0.7, abs=1e-4) and 0 < error < 0.05
    assert both.corrected(np.array([0.7]))[0] == pytest.approx(0.6633, abs=1e-4)


def test_nothing_told_says_why() -> None:
    for answer in ("se_propone", "no_la_arregla", "se_queda", "sin_respuesta"):
        for high in ({"matches": 80, "said": 0.684, "corrected": 0.65, "happened": 0.63}, None):
            look: dict[str, Any] = {"answer": answer, "high": high, "matches": 2000, "look": 1}
            for text in (*learning_say.both(look), *learning_say.after_both(look)):
                assert not say.causal(text) and text.endswith(".")
    assert "decía 68,4 de cada 100 y pasó 63." in learning_say.both({"answer": "se_queda", "high": {"said": 0.684, "happened": 0.63}})[0]


def test_the_report_of_a_monday_carries_it_and_the_one_of_before_does_not_change() -> None:
    def report(accounts: Sequence[learning.Account], earlier: Sequence[dict[str, Any]] = ()) -> dict[str, Any]:
        return learning.report(learning.Given(MONDAY, UNTIL, accounts, {5: ("Una liga (Un país)", "A league (A country)")}, earlier=earlier))

    short = report(many(300, *both.PAIR))
    assert short["both"] is None and not [c for c in short["conclusions"] if c["key"].startswith("ambos")]
    whole = report(many(3000, *both.PAIR))
    assert whole["conclusions"][0]["key"] == "ambos:1" and whole["both"]["answer"] == "se_propone", "what waits for his yes goes first"
    assert report(many(3000, *both.PAIR), [whole])["both"] is None


def test_what_the_protocol_says_is_what_is_done() -> None:
    p = protocol.require(both.PROTOCOL)
    assert p.registered_on == "2026-12-31" and "1-ene-2027 a las 05:00 UTC" in p.data and both.SINCE.isoformat() == "2027-01-01T05:00:00+00:00"
    assert "a = 0,045; b = 0,747" in p.split and both.PAIR == (0.045, 0.747)
    assert "2.000 y a los 5.000" in p.split and both.LOOKS == (2000, 5000) and "Dos miradas y ninguna más" in p.stopping and "dos errores" in p.pass_rule and both.ERRORS == 2.0
