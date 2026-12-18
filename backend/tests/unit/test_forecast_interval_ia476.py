"""IA-476: a reader gets no interval with a calibrated number; the Admin Console's preview keeps the stored one (pure parts)."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from fbi.api.services import forecast as svc

AT = datetime(2026, 12, 18, 12, tzinfo=UTC)


def row(selection: str, p: str, lo: str | None, hi: str | None) -> dict[str, Any]:
    return {"market_key": "1X2", "line": Decimal("0"), "family": "RESULT", "selection": selection, "model_name": "dixon_coles",
            "calibration": "CALIBRATED", "basis": "champion", "known_at": AT, "data_cutoff_ts": AT, "p": Decimal(p),
            "p_lo": None if lo is None else Decimal(lo), "p_hi": None if hi is None else Decimal(hi), "p_model": Decimal(p)}


ROWS = [row("Home", "0.562", "0.5615", "0.5648"), row("Draw", "0.25", "0.249", "0.252"), row("Away", "0.188", "0.187", "0.19")]


def test_a_reader_gets_the_calibrated_numbers_without_their_interval() -> None:
    (m,) = svc._markets(ROWS, preview=False)
    assert [(o.selection, o.probability) for o in m.outcomes] == [("Home", Decimal("0.562")), ("Draw", Decimal("0.25")), ("Away", Decimal("0.188"))]
    assert all(o.low is None and o.high is None for o in m.outcomes), "the model's interval through the calibrator is not the reader's"
    assert m.model is None and all(o.fair_odds is None and o.model_probability is None for o in m.outcomes)
    assert svc.INTERVAL_FOR_READERS == "IA-476"


def test_the_preview_keeps_the_stored_interval() -> None:
    (m,) = svc._markets(ROWS, preview=True)
    home = next(o for o in m.outcomes if o.selection == "Home")
    assert (home.low, home.high) == (Decimal("0.5615"), Decimal("0.5648")) and m.model == "dixon_coles"
