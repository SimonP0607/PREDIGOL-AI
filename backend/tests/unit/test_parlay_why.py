"""IA-278 (second audit, C-02, C-22): «Por qué estas dos» in words for the reader. Pure."""

from __future__ import annotations

from fbi.api.services.parlay_why import combination_text


def test_the_combination_says_independence_how_often_and_the_whole_risk() -> None:
    es, en = combination_text(2, 7, True)
    assert es == ("Son 2 partidos distintos, de equipos distintos; se tratan como independientes (su dependencia no se ha medido para este "
                  "parlay). Según las probabilidades de PrediGol, que ganen todas a la vez pasa 1 de cada 7 veces. Un solo fallo pierde el "
                  "parlay entero.")
    assert "1 time in 7" in en and "single miss" in en
    es2, _ = combination_text(3, None, False)
    assert "no son independientes" in es2 and "1 de cada" not in es2
    for word in ("apuesta", "valor", "cuota", "recomend"):
        assert word not in es.lower()
