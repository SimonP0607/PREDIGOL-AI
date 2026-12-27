"""Inicio and Picks say the forecast of a match with the figure its own page has (UX-530)."""

from __future__ import annotations

from decimal import Decimal

from fbi.api.services import today


def test_the_probability_arrives_as_the_match_has_it() -> None:
    """Cut to three decimals, 0.604938 became 0.605, and the page rounded it again: 61 % at Inicio, 60 % in the match."""
    said = today._forecast(("Away", Decimal("0.604938"), "CALIBRATED"))
    assert said is not None and said.outcome == "away" and said.calibrated is True
    assert said.probability == Decimal("0.604938")
    assert round(float(said.probability) * 100) == 60
