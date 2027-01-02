"""The page's figure with the prices of now, in SHADOW (IA-715, ``fresh-v1``).

WHAT IT IS ABOUT. ``forecast-v1`` corrects the model with what the houses say, read from the last capture: some 72, 48, 24, 12, 6 and 3 hours before the match, and none after. The prices
go on being asked. Measured with its rule written before (SA-IA713-ULTIMA-HORA, 1 Jan 2027): in 922 matches of five weeks, the same sum with the houses of the last hour loses 5.4
thousandths less a match [0.4, 10.4], the same in both halves, all of it in who wins; in 50 of 100 matches something moved a point and a half or more after the last figure, and when it had
come down the page said 41.6 % and 37.1 % happened (38.5 % with the prices of the last hour).

THE RULE. The same function, the same model numbers and the same calibrators as ``forecast-v1``; what the houses say is the newest of the two: the last capture, or the prices in force
(the book of current prices, ``fbi.market.core_now``: three houses or more) when they were asked after it. Each market is taken whole: never one outcome of one moment and another of another.

WHAT IT DOES NOT CHANGE. ``forecast-v1`` is written before and apart: same rule, same numbers, same rows. This one is written beside it under a version of its own that no reader selects,
only for the matches of the next day, and it is compared after the matches (``fbi.research.fresh_figure``, protocol SA-IA715-HORA). Whether the page takes it is the owner's word.
Pure: no database and no clock (``fbi.forecasting.match_forecast`` writes it)."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Final

from fbi.forecasting.market_view import MARKETS

RULE: Final = "fresh-v1"
SHADOW_VERSION: Final = "forecast-v1-fresh"
"""The version of the forecast table it is written under. No reader selects it (every reader names ``forecast-v1``, its seal, ``family-v1`` or a version of its own)."""
SWITCH: Final = "FBI_FORECAST_FRESH"
"""``shadow``: the pipeline also writes ``SHADOW_VERSION``. ``off``, the default: it does not. There is no ``on``: publishing it is another change, with the owner's word."""
MODES: Final = ("off", "shadow")
AHEAD: Final = timedelta(hours=24)
"""The matches it is written for: the ones that begin within a day. Before that the captures and the asks go together, every three hours or more."""

Said = Mapping[tuple[int, str, Decimal], Mapping[str, tuple[float, datetime]]]
"""(match, market, line) -> outcome -> (what the houses say together, when they were asked)."""


def mode(env: Mapping[str, str]) -> str:
    """The switch's mode; anything it does not know is ``off``."""
    value = env.get(SWITCH, "off").strip().lower()
    return value if value in MODES else "off"


def newest(captured: Said, now: Said) -> dict[tuple[int, str, Decimal], dict[str, tuple[float, datetime]]]:
    """What the houses say at its newest: of each market, the prices in force when they were asked after the capture and say every outcome, and the capture otherwise. Pure."""
    out = {k: dict(v) for k, v in captured.items()}
    for key, said in now.items():
        outcomes = MARKETS.get((key[1], key[2]))
        if outcomes is None or set(said) != set(outcomes):
            continue
        before = [at for _, at in captured.get(key, {}).values()]
        if not before or min(at for _, at in said.values()) > max(before):
            out[key] = dict(said)
    return out
