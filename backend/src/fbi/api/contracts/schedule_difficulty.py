"""The difficulty of a team's coming matches for readers (plan PM, PM-08-05; ``fbi.competitions.schedule_difficulty``, BE-079 and BE-123).

Version 1.0.0: ``GET /teams/{id}/schedule-difficulty`` answers it while ``FBI_SCHEDULE_DIFFICULTY`` is on (DM-14 signed by the owner on
17-dic-2026). It says how strong the coming rivals are rated - the mean Elo of the next matches as the team faces them, with its 95 %
margin - and the league's mean to compare. It is never a forecast of results: ``note`` says so in the reader's words.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import Field

from fbi.api.contracts.common import Contract, TeamRef

SCHEDULE_DIFFICULTY_VERSION = "1.0.0"
NOTE_ES = "Es la fuerza con la que están valorados los rivales, no un pronóstico de resultados."


class DifficultyRival(Contract):
    fixture_id: int
    kickoff_at: datetime
    opponent: TeamRef
    venue: Literal["home", "away", "neutral"] = Field(description="Where the team plays: `home`, `away` or `neutral`.")
    elo: float | None = Field(description="The rival's Elo after its last rated match; null when it has no rating (left out).")
    elo_faced: float | None = Field(description="The rival's Elo as the team faces it: minus 65 when the team plays at home, plus 65 when "
                                                "it plays away, as it is at a neutral venue.")
    rated_matches: int = Field(description="How many rated matches the rival's Elo is built on.")
    flag: Literal["pocas_partidas"] | None = Field(description="`pocas_partidas`: rated on fewer than 10 matches, still mostly the "
                                                               "starting value; the index then says `incierto`.")


class DifficultySide(Contract):
    n: int
    index: float | None


class DifficultyIndex(Contract):
    n: int = Field(description="Rated rivals the index is the mean of.")
    index: float | None = Field(description="Mean Elo of the coming rivals as faced; null without any rated rival.")
    margin95: float | None = Field(description="1.96 · sqrt(sum of sigma²) / n, sigma the movement of each rival's last 10 ratings; null "
                                               "when one is unknown.")
    interval95: list[float] | None = Field(description="[index - margin, index + margin].")
    home: DifficultySide
    away: DifficultySide
    unrated: int = Field(description="Coming rivals without a rating, left out of the mean and counted.")
    state: Literal["medido", "incierto", "sin_partidos"] = Field(
        description="`medido`; `incierto` (a rival rated on few matches, a sigma unknown or a rival unrated); `sin_partidos` (no rated "
                    "rival in the next 60 days).")


class DifficultyCompetition(Contract):
    id: int
    name: str


class DifficultyLeague(Contract):
    competition: DifficultyCompetition
    season: int
    rated_teams: int = Field(description="Teams of the season with a rating.")
    mean: float | None = Field(description="Mean Elo of the season's teams: the «average rival» of the league.")
    gap: float | None = Field(description="Index minus the league's mean, in Elo points (positive: rivals above the average).")


class EloRun(Contract):
    version: str
    run_id: int


class ScheduleDifficultyOut(Contract):
    version: Literal["schedule-difficulty-v1"]
    team_id: int
    as_of: datetime
    elo_run: EloRun | None = Field(description="The whole Elo run read: the newest computed by the moment asked.")
    rivals: list[DifficultyRival] = Field(description="The next 5 matches within 60 days, in the order they are played.")
    difficulty: DifficultyIndex
    league: DifficultyLeague | None = Field(description="The team's league season (the newest league it plays in) to compare; null "
                                                        "when it plays in none.")
    formula: str = Field(description="The formula as Metodología publishes it.")
    note: str = Field(description="«" + NOTE_ES + "»")
