"""The plausibility guard of a pick's probability (IA-270, plan of the second audit, C-19). Born OFF.

WHY THIS EXISTS. Read in production on 4 Dec 2026 over 30 days (170,221 picks settled won or lost): when the model's probability exceeds the
market's de-vigged one by 20 points or more, the model said 67.8 %, the market 39.8 % and they won 37.6 %; by 10-20 points, 54.8 / 41.0 ->
39.5 %; by 5-10, 46.8 / 39.5 -> 40.3 %. What happened follows the market, not the model. A gap that large is a symptom - thin data, a
league the model does not know, a line it misreads - not value: «Más de 4,25 goles: PrediGol 54 %, mercado 17 %, VE +131 %» was shown to the
owner as a pick in evaluation.

WHAT IT DOES. ``FBI_PICK_DISPLAY_PROB``: ``off`` (default, any other word) - nothing; ``shadow`` - each card of the owner's preview says
``plausibility = anomalia_datos`` when the gap is ``MAX_GAP`` or more (nothing is selected differently); ``on`` - the value gate also refuses
such a selection (``implausible_gap``): it is not value, so it is not a pick of the day, not a leg of a parlay, not offered by the builder.

The limit is not tuned to make anything pass: it is where the record shows the model's claim to be worthless (the observed rate is at or below
the market's), and it only ever removes selections. Nothing here changes a probability, a model or a past record.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from decimal import Decimal
from typing import Final, Literal

SWITCH: Final = "FBI_PICK_DISPLAY_PROB"
MAX_GAP: Final = Decimal("0.20")
"""Model minus market, absolute: 20 points (the band where the model said 67.8 % and 37.6 % won)."""
Mode = Literal["off", "shadow", "on"]
Plausibility = Literal["ok", "anomalia_datos"]


def mode(env: Mapping[str, str] | None = None) -> Mode:
    word = (os.environ if env is None else env).get(SWITCH, "off").strip().lower()
    return "on" if word == "on" else "shadow" if word == "shadow" else "off"


def gap_limit(env: Mapping[str, str] | None = None) -> Decimal | None:
    """The limit the value gate applies: ``MAX_GAP`` only when the switch is ``on``."""
    return MAX_GAP if mode(env) == "on" else None


def judge(p_model: Decimal | None, p_market: Decimal | None) -> Plausibility | None:
    """``anomalia_datos`` when the model is ``MAX_GAP`` or more away from the market (either way), ``ok`` otherwise; None without both."""
    if p_model is None or p_market is None:
        return None
    return "anomalia_datos" if abs(p_model - p_market) >= MAX_GAP else "ok"


__all__ = ["MAX_GAP", "SWITCH", "gap_limit", "judge", "mode"]
