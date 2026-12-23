"""The name of a match's round for the lists and the headers, when the provider's label is not it (IA-504): the promotion play-off a league files
as «Final», the preliminary round a cup files as «Round of 32». By the competition's own rules (``fbi.competitions.round_words``)."""

from __future__ import annotations

from functools import lru_cache
from typing import Final

from fbi.api.contracts.common import RoundName
from fbi.competitions import round_words
from fbi.competitions.stages import match_day_of

NO_NAME: Final = RoundName(es="Eliminatoria", en="Knock-out tie")
"""A tie of a league that no rulebook says what it is: never its label, which would call a promotion play-off «Final»."""
LEAGUE: Final = "domestic_league"
"""``core.competitions.competition_type`` of a league, for a competition the coverage of the rulebooks does not list."""


@lru_cache(maxsize=4096)
def round_name(league: int | None, season: int | None, label: str | None, competition_type: str | None = None) -> RoundName | None:
    """The name of a round, or None when its label says it (a match day, most rounds of a cup, a league's play-offs for its title)."""
    called, day = round_words.stage_called(league, season, label), match_day_of(label)
    if called is not None:
        return RoundName(es=called.es if day is None else f"{called.es} · Jornada {day}", en=called.en if day is None else f"{called.en} · Matchday {day}")
    told = round_words.told(league, season, label, kind="league" if competition_type == LEAGUE else "cup")
    if told is None:
        return None
    if told.words is None:
        return NO_NAME
    w = told.words
    return RoundName(es=w.label("es"), en=w.label("en"), decides_es=w.decides_es, decides_en=w.decides_en, decides=w.decides)


__all__ = ["NO_NAME", "round_name"]
