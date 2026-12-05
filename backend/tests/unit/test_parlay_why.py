"""IA-278 (second audit, C-02, C-22): «Por qué estas dos» in words for the reader. Pure."""

from __future__ import annotations

from decimal import Decimal
from types import SimpleNamespace
from typing import Any

from fbi.api.services.parlay_why import combination_text, market_all_win


def test_the_combination_says_independence_how_often_and_the_whole_risk() -> None:
    es, en = combination_text(2, 7, True)
    assert es == ("Son 2 partidos distintos, de equipos distintos; se tratan como independientes (su dependencia no se ha medido para este "
                  "parlay). Con las probabilidades del mercado sin margen, que ganen todas a la vez pasa 1 de cada 7 veces. Un solo fallo pierde el "
                  "parlay entero.")
    assert "1 time in 7" in en and "single miss" in en
    es2, _ = combination_text(3, None, False)
    assert "no son independientes" in es2 and "1 de cada" not in es2
    for word in ("apuesta", "valor", "cuota", "recomend"):
        assert word not in es.lower()


def test_one_in_comes_from_the_market_not_from_the_model_ia290() -> None:
    """IA-290: the laboratory measured the model's joint probability as optimistic (two legs: 26.0 % said, 16.7 % won; the market said
    18.7 %). The reader is told the market's product."""
    legs = [SimpleNamespace(p_market=Decimal("0.5"), p_model=Decimal("0.6")), SimpleNamespace(p_market=Decimal("0.4"), p_model=Decimal("0.55"))]
    board: Any = SimpleNamespace(status="ok", legs=legs, independence="distinct_fixtures_and_teams", probability_all_win=Decimal("0.33"))
    assert market_all_win(board) == Decimal("0.20")
    board.independence = "not_independent"
    assert market_all_win(board) is None, "no joint figure when the legs are not independent"
    board.independence, board.status = "distinct_fixtures_and_teams", "no_valid_parlay"
    assert market_all_win(board) is None
