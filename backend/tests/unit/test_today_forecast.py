"""Inicio and Picks say the forecast of a match with the figures its own page has (UX-530, UX-618)."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from fbi.api.services import today
from fbi.api.services.forecast import ResultForecast


def forecast(home: str, draw: str, away: str) -> ResultForecast:
    return ResultForecast(home=Decimal(home), draw=Decimal(draw), away=Decimal(away), calibration="CALIBRATED",
                          known_at=datetime(2026, 12, 31, 7, tzinfo=UTC))


def test_the_probability_arrives_as_the_match_has_it() -> None:
    """Cut to three decimals, 0.604938 became 0.605, and the page rounded it again: 61 % at Inicio, 60 % in the match."""
    said = today._forecast(forecast("0.150031", "0.245031", "0.604938"))
    assert said is not None and said.outcome == "away" and said.calibrated is True
    assert said.probability == Decimal("0.604938")
    assert round(float(said.probability) * 100) == 60


def test_the_three_outcomes_come_with_the_likeliest_and_it_is_one_of_them() -> None:
    said = today._forecast(forecast("0.6380001", "0.203", "0.159"))
    assert said is not None and (said.home, said.draw, said.away) == (Decimal("0.638000"), Decimal("0.203000"), Decimal("0.159000"))
    assert said.outcome == "home" and said.probability == said.home
    # the first of two equal ones, as the page of the match says
    even = today._forecast(forecast("0.30", "0.35", "0.35"))
    assert even is not None and even.outcome == "draw"
    assert today._forecast(None) is None
