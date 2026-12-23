"""The expected table of a competition for readers (plan PM, PM-09-06; ``fbi.competitions.expected_table``, BE-083 and BE-124).

Version 1.0.0: ``GET /competitions/{id}/expected-table`` answers it while ``FBI_EXPECTED_TABLE`` is on (DM-14 signed by the owner on
17-dic-2026). The points each team would have from the xG of its matches already played, with a 95 % margin, next to the points it got.
It is never a forecast nor a signal of value: ``note`` says so. No text names the provider of the xG (the owner's rule, UX-401).
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import Field

from fbi.api.contracts.common import Contract

EXPECTED_TABLE_VERSION = "1.0.0"
NOTE_ES = "Es lo que dice el xG de los partidos ya jugados, no un pronóstico ni una señal de valor."
Visibility = Literal["visible", "sin_cobertura", "sin_medir", "no_es_liga"]


class ExpectedTeam(Contract):
    id: int
    name: str | None


class ExpectedRow(Contract):
    team: ExpectedTeam
    matches: int = Field(description="Its matches with the xG of both teams.")
    xpts: float = Field(description="Expected points: the sum of 3 · P(win) + P(draw), the goals of each team Poisson with mean its xG.")
    margin95: float = Field(description="1.96 · sqrt(sum of the variances): how far the real points may fall by chance alone.")
    points: int = Field(description="The points it got in the same matches.")
    points_minus_xpts: float
    xg_for: float
    xg_against: float
    xgd: float
    goals_for: int
    goals_against: int


class ExpectedTableOut(Contract):
    version: Literal["expected-table-v1"]
    label: str = Field(description="«xG de cada partido»: what the points come from.")
    formula: str = Field(description="The formula as Metodología publishes it.")
    note: str = Field(description="«" + NOTE_ES + "»")
    competition_id: int
    competition_season_id: int
    name: str
    season: int
    as_of: datetime
    xg_level: str | None = Field(description="The matrix's level of the xG of the season (coverage-levels-v1, phase `todas`).")
    visibility: Visibility = Field(description="`visible` only for a league whose xG the matrix grades B or better; else `no_es_liga`, "
                                               "`sin_cobertura` or `sin_medir`, and no rows.")
    matches: int = Field(description="Finished matches with the xG of both teams.")
    without_xg: int = Field(description="Finished matches left out because a team's xG is missing.")
    rows: list[ExpectedRow] = Field(description="Ordered by expected points, then expected goal difference, expected goals for and "
                                                "name (a table of means: no tiebreaker of the rules applies). Empty when not visible.")
