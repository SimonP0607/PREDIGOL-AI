"""IA-590: what PrediGol expects of the corners, the cards and the first half of a match, for the paragraph of what may be expected - the very figures the page
puts beside those prices (``fbi.api.services.reader_lines``: one number for one bet, IA-579), and nothing where the page says none.

Of each count, the half line PrediGol leans to and how often it holds: the side is the one it gives more than half at the line it sees most even, and the
line, the most demanding one of that side that holds ``LEAST`` of the time or more. So «más de 8,5 córners, algo más de 6 de cada 10 veces» and not the
even line, which says nothing, nor «más de 5,5», which says too little. Reading only: nothing is fitted, stored or asked of a model here."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from decimal import Decimal
from typing import Final

from fbi.api.repositories import Conn
from fbi.api.services import forecast as forecast_service
from fbi.api.services import reader_lines
from fbi.api.switches import reader_lines_on

LEAST: Final = 0.60
"""From here a figure «se da» six times in ten or more (``narrative.job.OUTLOOK_CLEAR``): what is worth telling of a count."""
MOST: Final = 0.80
"""Above it the line is so easy that it tells nothing of the match."""
UNITS: Final[Mapping[str, tuple[str, tuple[Decimal, ...]]]] = {
    "corners": ("CORNERS_OU", tuple(Decimal(n) + Decimal("0.5") for n in range(5, 16))),
    "cards": ("CARDS_OU", tuple(Decimal(n) + Decimal("0.5") for n in range(1, 10))),
    "goals_1h": ("OU_1H", (Decimal("0.5"), Decimal("1.5"))),
}
"""What is told, in the order it is told: the market unit of each count and the half lines looked at."""
VERSIONS: Final = (reader_lines.LEVEL_ORIGIN, reader_lines.LEAGUE_ORIGIN, reader_lines.MATCH_ORIGIN, forecast_service.FAMILY_VERSION)
"""What those figures are stored under: a new row of any of them is a figure that may have moved (``forecast.last_said``)."""


def leaning(over: Mapping[Decimal, float]) -> tuple[bool, Decimal, float] | None:
    """(whether it leans to more, the line, how often it holds) from the chance of going over each half line; None with no line worth telling. Pure."""
    if not over:
        return None
    even = min(over, key=lambda line: (abs(over[line] - 0.5), line))
    more = over[even] >= 0.5
    holds = {line: p if more else 1 - p for line, p in over.items()}
    good = [line for line, p in holds.items() if LEAST <= p <= MOST]
    if not good:
        return None
    line = max(good) if more else min(good)
    return more, line, holds[line]


def expected(conn: Conn, fixture_id: int, *, at: datetime) -> list[tuple[str, bool, float, float]]:
    """[(count, whether more, line, how often)] of a match as of ``at``; empty while readers have no such figures (``FBI_READER_LINES``) or it has none."""
    if not reader_lines_on():
        return []
    stated = [r for r in forecast_service.stated_rows(conn, fixture_id, at=at) if r["calibration"] == forecast_service.CALIBRATED]
    lines = reader_lines.read(conn, fixture_id, at=at, stated=stated)
    if lines is None:
        return []
    out: list[tuple[str, bool, float, float]] = []
    for count, (unit, at_lines) in UNITS.items():
        over = {line: fig.p for line in at_lines if (fig := lines.figure(unit, "Over", line)) is not None}
        found = leaning(over)
        if found is not None:
            out.append((count, found[0], float(found[1]), found[2]))
    return out


__all__ = ["LEAST", "MOST", "UNITS", "VERSIONS", "expected", "leaning"]
