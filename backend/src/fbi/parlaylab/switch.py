"""The switch and the settlement delay of the parlay laboratory (IA-257): the part the console reads without touching the picks package.

``FBI_PARLAY_LAB``: ``off`` (default, and any other word) or ``shadow``. Pure: no fbi import (``fbi.parlaylab`` stays out of the import cycle).
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from datetime import timedelta
from typing import Final, Literal

SWITCH: Final = "FBI_PARLAY_LAB"
MINUTES_SWITCH: Final = "FBI_PARLAY_LAB_MINUTES"
EVERY_MINUTES: Final = 30
MIN_MINUTES: Final = 10
SETTLE_AFTER: Final = timedelta(hours=3)
"""A combination is looked at for settlement once its last match started this long ago."""

Mode = Literal["off", "shadow"]


def mode(env: Mapping[str, str] | None = None) -> Mode:
    return "shadow" if (os.environ if env is None else env).get(SWITCH, "off").strip().lower() == "shadow" else "off"


def every_minutes(env: Mapping[str, str] | None = None) -> int:
    try:
        return max(MIN_MINUTES, int((os.environ if env is None else env).get(MINUTES_SWITCH, EVERY_MINUTES)))
    except ValueError:
        return EVERY_MINUTES


LEGS_SWITCH: Final = "FBI_PARLAY_LAB_LEGS"


def legs_mode(env: Mapping[str, str] | None = None) -> Mode:
    """IA-272 (second audit, C-24): ``shadow`` draws 1 to 20 legs (``parlay-lab-v2``) inside the same budget; ``off`` (default) keeps 2 to 5."""
    return "shadow" if (os.environ if env is None else env).get(LEGS_SWITCH, "off").strip().lower() == "shadow" else "off"
