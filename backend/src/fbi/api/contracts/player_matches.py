"""A player's matches of one competition season, sheet by sheet, and their sums (fase 0 del módulo Jugadores; BE-126).

Version 1.0.0: ``GET /players/{id}/matches`` answers it while ``FBI_PROFILES`` is on (the player's page). Every figure is what the provider
measured in that match, read with PrediGol's rule for its NULL (``fbi.people.player_sheet``, BE-125): on a sheet with player statistics a
NULL counter is a 0 from the first match of the season in which the provider records it; anything else stays null - not measured, never
a 0. The splits add the sheets up: total, per match and per 90 over the matches that measure each figure, and the ratios over the matches
that measure both of their terms. Nothing here is a forecast.

Version 1.1.0 (BE-133): ``?scope=all`` gives his latest appearances of every competition instead of one competition season (up to
``limit``, 10 by default), for the form of the player's summary («Todas las competiciones», lámina J02). Each sheet is read with the
first matches of its own competition season; each match names its ``competition`` and ``season``; ``competition`` and ``season`` of
the answer are null; and the splits are ``last5`` and ``last10`` only.

Version 1.2.0 (UX-385): a match may not tell whether he was in the eleven (``started``) nor how long he played (``minutes``): both may be null.
In a competition whose matches mostly do not tell who played, neither can how many he played be known: ``matches`` and ``minutes`` of the
choice and of its splits are null there, the means too, and the matches of the answer are the ones that name him.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import Field

from fbi.api.contracts.common import Contract, TeamRef

PLAYER_MATCHES_VERSION = "1.2.0"
MIN_MINUTES = 450
"""A rate on fewer minutes is shown in grey (``short_sample``): five full matches, the minimum of the player's per-90 figures."""
RULE_ES = ("Una cifra vacía en un partido con estadísticas por jugador cuenta como 0, desde el primer partido de la temporada que la "
           "tiene. En los partidos sin estadísticas por jugador, la cifra no se muestra.")
SOURCE_ES = "Estadísticas por jugador de cada partido."
RATING_ES = "Valoración, de 1 a 10."
"""A reader's texts speak for PrediGol: none names a data provider (the owner's rule of 23-dic-2026, UX-401)."""

SplitKey = Literal["season", "last5", "last10", "home", "away", "starter", "bench"]
Scope = Literal["season", "all"]
RatioKey = Literal["shots_on_target_pct", "conversion_pct", "pass_accuracy_pct", "duels_won_pct", "dribbles_success_pct", "save_pct"]


class SheetCompetition(Contract):
    id: int
    name: str
    country: str | None


class SeasonChoice(Contract):
    competition: SheetCompetition
    season: int
    matches: int | None = Field(description="His appearances of that competition season; null when too many matches of his team do not tell who "
                                            "played (UX-385).")
    minutes: int | None = Field(description="Of the matches that tell them; null like `matches`.")


class MatchFigures(Contract):
    """One match's figures; null: not measured in that match (never a 0)."""

    goals: int | None
    assists: int | None
    shots_total: int | None
    shots_on_target: int | None
    passes_total: int | None
    passes_key: int | None
    passes_accurate: int | None = Field(description="Read from the provider's `passes.accuracy`, which is usually the count of accurate "
                                                    "passes and sometimes a percentage (`fbi.people.player_sheet.accurate_passes`).")
    tackles: int | None
    blocks: int | None
    interceptions: int | None
    duels_total: int | None
    duels_won: int | None
    dribbles_attempts: int | None
    dribbles_success: int | None
    dribbled_past: int | None
    fouls_drawn: int | None
    fouls_committed: int | None
    yellow_cards: int | None
    red_cards: int | None
    offsides: int | None
    saves: int | None
    goals_conceded: int | None
    penalties_scored: int | None
    penalties_missed: int | None
    penalties_won: int | None
    penalties_committed: int | None
    penalties_saved: int | None


class SheetMatch(Contract):
    fixture_id: int
    kickoff_at: datetime
    team: TeamRef
    opponent: TeamRef
    venue: Literal["home", "away"] = Field(description="The side of the fixture his team played.")
    goals_for: int | None = Field(description="His team's goals at full time; null before a result is stored.")
    goals_against: int | None
    result: Literal["W", "D", "L"] | None
    started: bool | None = Field(description="Null when his match has no line-up nor substitutions (UX-385).")
    minutes: int | None = Field(description="Null when he played and nobody knows how long: a match without a substitution written.")
    captain: bool | None
    rating: float | None = Field(description="The provider's rating of his match, 1 to 10 (`rating_label`); null when it gave none.")
    detailed: bool = Field(description="True when the provider gave player statistics for his team in that match; false: only the "
                                       "minutes, and every figure is null.")
    figures: MatchFigures
    competition: SheetCompetition | None = Field(default=None, description="The match's competition with `scope=all` (BE-133); null "
                                                 "in the list of one competition season, where it is the one shown.")
    season: int | None = Field(default=None, description="The match's season with `scope=all`; null otherwise.")


class SplitFigure(Contract):
    key: str = Field(description="A field of `MatchFigures`.")
    total: int | None = Field(description="The sum over the matches that measure it; null when none does.")
    matches_with_data: int
    minutes_with_data: int
    per_match: float | None = Field(description="total / matches_with_data, 3 decimals; null when too many matches of his team do not tell "
                                                "who played (UX-385): a mean over the ones that name him would be too high.")
    per90: float | None = Field(description="total * 90 / minutes_with_data, 3 decimals, over the matches that tell his minutes; the season's is "
                                            "C-13's figure. Null like `per_match`.")
    short_sample: bool = Field(description="True below `min_minutes` minutes with data: the rate is shown in grey.")


class SplitRatio(Contract):
    key: RatioKey = Field(description="`shots_on_target_pct` (shots on target / shots), `conversion_pct` (goals / shots), "
                                      "`pass_accuracy_pct` (accurate passes / passes), `duels_won_pct`, `dribbles_success_pct`, "
                                      "`save_pct` (saves / (saves + goals conceded)).")
    value: float | None = Field(description="A percentage, 1 decimal; null when the denominator is 0 or never measured.")
    numerator: int
    denominator: int
    matches_with_data: int = Field(description="Matches that measure both terms.")


class SheetSplit(Contract):
    key: SplitKey = Field(description="`season`, `last5` and `last10` (his latest matches), `home`, `away`, `starter`, `bench`.")
    matches: int | None = Field(description="Null, like `minutes`, when too many matches of his team do not tell who played (UX-385).")
    minutes: int | None
    figures: list[SplitFigure]
    ratios: list[SplitRatio]


class PlayerMatchesOut(Contract):
    version: Literal["player-matches-v1"]
    player_id: int
    player_name: str
    scope: Scope = Field(default="season", description="`season`: the matches of one competition season (the latest he played, or the "
                                                        "one asked). `all` (BE-133): his latest matches of every competition, up to "
                                                        "`limit`.")
    competition: SheetCompetition | None = Field(description="The competition season shown; null when he has no appearance with a sheet.")
    season: int | None
    choices: list[SeasonChoice] = Field(description="Every competition season with his appearances, the latest first: the selector.")
    matches: list[SheetMatch] = Field(description="His appearances of that competition season, or with `scope=all` of "
                                               "every competition, the latest first.")
    splits: list[SheetSplit] = Field(description="The seven splits of a competition season; with `scope=all`, `last5` and `last10`.")
    min_minutes: int = Field(description="Below these minutes with data a rate is a short sample (450).")
    rule: str = Field(description="«" + RULE_ES + "»")
    rating_label: str = Field(description="«" + RATING_ES + "»")
    source: str = Field(description="«" + SOURCE_ES + "»")
