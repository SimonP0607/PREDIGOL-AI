"""The coverage of the readers' chronicle (IA-341, ``chronicle-coverage-v2``): one cause for every match that was not told, a day's
figures from its rows and its one line - pure, no database (the count itself is ``tests/integration/test_user_narrative.py``)."""

from __future__ import annotations

from typing import Any

from fbi.api.services import chronicle_coverage as coverage


def row(**changes: Any) -> dict[str, Any]:
    base: dict[str, Any] = {"competition": "Primera A", "country": "Colombia", "packet": True, "told": None, "refused": False,
                            "invalid": False, "results": 2, "cost_usd": 0.0}
    return base | changes


def test_a_match_not_told_has_one_cause_the_first_that_applies() -> None:
    assert coverage.cause(row(told=True, cost_usd=0.004)) is None
    assert coverage.cause(row(packet=False)) == "no_packet"
    assert coverage.cause(row(told=False, refused=True)) == "taken_back", "accepted and taken back by the checks, nothing since"
    assert coverage.cause(row(refused=True, invalid=True)) == "refused"
    assert coverage.cause(row(invalid=True)) == "invalid"
    assert coverage.cause(row(results=1)) == "no_story", "a side without its last two results: información insuficiente"
    assert coverage.cause(row()) == "never_tried"
    assert set(coverage.CAUSES) == set(coverage.LABELS)


def test_a_days_figures_and_its_line() -> None:
    rows = [row(told=True, cost_usd=0.004), row(told=True, cost_usd=0.006), row(refused=True, cost_usd=0.008),
            row(competition="I-League", country="India"), row(competition="I-League", country="India", results=0),
            row(competition="Amistosos", country="", packet=False)]
    day = coverage.summary(rows)
    assert (day["eligible"], day["with_facts"], day["told"], day["share"]) == (6, 5, 2, 0.3333)
    assert day["not_told"] == {"no_packet": 1, "taken_back": 0, "refused": 1, "invalid": 0, "no_story": 1, "never_tried": 1}
    assert day["cost_usd"] == 0.018 and day["cost_per_told"] == 0.009
    assert day["worst"] == [{"competition": "I-League (India)", "eligible": 2, "not_told": 2},
                            {"competition": "Primera A (Colombia)", "eligible": 3, "not_told": 1},
                            {"competition": "Amistosos", "eligible": 1, "not_told": 1}]
    assert coverage.line(day) == ("2 de 6 partidos con crónica aceptada antes del pitido (33%); con la lectura de datos 5. Sin crónica: "
                                  "sin preparar 1, rechazada por los controles 1, sin datos mínimos (información insuficiente) 1, nunca "
                                  "intentada 1. Por nivel: avanzada 0, contextual 2, básica 0, información insuficiente 1, sin crónica 3. "
                                  "Coste US$0.02 (US$0.0090 por partido con crónica).")
    assert (day["told_basic"], day["share_with_basic"]) == (0, 0.3333)
    with_basic = coverage.summary([row(told=True), row(refused=True, basic=True), row(basic=True), row(told=True, basic=True)])
    assert (with_basic["told"], with_basic["told_basic"], with_basic["share_with_basic"]) == (2, 2, 1.0), \
        "IA-343: the basic chronicle counts for the matches the model's did not tell"
    assert "De ellos, 2 con la crónica básica (100% con una u otra)." in coverage.line(with_basic)
    empty = coverage.summary([])
    assert empty["eligible"] == 0 and empty["share"] is None and empty["cost_per_told"] is None
    assert coverage.line(empty) == "ningún partido de competiciones seguidas jugado todavía"
    assert coverage.summary([row(told=True)])["not_told"] == dict.fromkeys(coverage.CAUSES, 0), "a full day never invents a cause"
