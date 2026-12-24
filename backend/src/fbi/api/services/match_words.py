"""A match in Spanish for what is read OUTSIDE the page (BE-145): the calendar of the followed teams (PM-14-06) today, the image of a shared
match (PM-14-09) next. The page words the provider's English in the browser (``web/src/product/matches/country.ts``,
``web/src/product/shared/rounds.ts``); a phone's calendar has only what the server wrote, and it was «Regular Season - 18» and «Colombia vs
Brazil».

Nothing here is a new dictionary: the national sides and the main competitions come from the one the search uses
(``fbi.people.identity.localized``), a tie that has a name of its own from the competition's rules (``round_names``), and what a round is from
the one reading of its label (``fbi.competitions.stages``). Only the names of the rounds are written here, in the page's own words (a test
compares them with its catalogue). A round nobody can name is left out: the provider's English is never shown."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Final

from fbi.api.services.round_names import TOURNAMENTS, round_name
from fbi.competitions import stages
from fbi.people.identity import localized

ROUNDS: Final[Mapping[str, str]] = {
    "final": "Final", "semi_final": "Semifinales", "quarter_final": "Cuartos de final", "round_of_16": "Octavos de final",
    "round_of_32": "Dieciseisavos de final", "third_place": "Tercer puesto", "playoff": "Play-offs", "preliminary": "Ronda preliminar",
    "qualifying": "Ronda previa"}
"""``Reading.round_key`` -> the page's words for that round (``match.round.stage``)."""
PHASES: Final[Mapping[str, str]] = {
    "group stage": "Fase de grupos", "league stage": "Fase liga", "league phase": "Fase liga", "quadrangular": "Cuadrangular",
    "championship round": "Ronda por el título", "relegation round": "Ronda por la permanencia"}
"""The stages with match days whose name says something beside «Jornada 3»."""
_GROUP: Final = re.compile(r"^Group ([A-Z]|\d{1,2})$", re.IGNORECASE)


def _spanish(names: Iterable[localized.LocalizedName]) -> str | None:
    return next((n.text for n in names if n.language == "es"), None)


def country(name: str | None) -> str | None:
    """«Países Bajos» for «Netherlands»; None for «World», for nothing and for a country the table does not have."""
    code = localized.PROVIDER_COUNTRY.get((name or "").strip().replace("-", " "))
    return None if code is None else localized.COUNTRY_NAMES[code][0][0]


def team(name: str, *, national: bool = False) -> str:
    """A national side by its country's name («España», «Brasil Sub-20»); a club by its own."""
    return (_spanish(localized.team_names(name)) if national else None) or name


def competition(name: str, of: str | None) -> str:
    """«Serie A italiana», «Mundial de Clubes», «Primera A (Colombia)»: the usual name in Spanish, or the provider's with its country, because
    a dozen competitions are called «Premier League» or «Primera División»."""
    said = _spanish(localized.competition_names(name, (of or "").strip()))
    if said is not None:
        return said
    where = country(of)
    return name if where is None or stages.fold(where) in stages.fold(name) else f"{name} ({where})"


def _phase(name: str) -> str | None:
    """A stage with match days: the tournament of the season as it is written («Clausura»), a group, or the page's words for it."""
    if name in TOURNAMENTS:
        return name
    found = _GROUP.match(name)
    return f"Grupo {found.group(1).upper()}" if found is not None else PHASES.get(name.lower())


def _tie(read: stages.Reading) -> str | None:
    """A round played in ties, in the page's words; None when they have none for it."""
    if (said := ROUNDS.get(read.round_key or "")) is not None and not read.replay:
        return said
    if read.teams is not None and read.teams > 32 and (read.round_key or "").startswith("round_of_"):
        return f"1/{read.teams // 2} de final"
    if read.round_no is not None and not read.replay:
        return f"Ronda previa {read.round_no}" if read.role == "qualifying" else f"Ronda {read.round_no}"
    return None


def round_of(label: str | None, *, league: int | None = None, season: int | None = None, competition_type: str | None = None) -> str | None:
    """«Jornada 18», «Clausura · Jornada 3», «Cuartos de final», «Final del playoff de ascenso»; None when nobody can name it."""
    if not label:
        return None
    if (own := round_name(league, season, label, competition_type)) is not None:
        return own.es
    stage, day = stages.stage_of(label), stages.match_day_of(label)
    *before, last = stage.split(stages.SEPARATOR)
    tournament = [x for x in before if x in TOURNAMENTS]
    if day is not None and not stages.classify(stage, numbered=True).is_knockout_like:
        phase = _phase(last)
        return " · ".join([*tournament, *([phase] if phase else []), f"Jornada {day}"])
    # «Promotion Play-offs - Final» is not «Final»: of what comes before, only the tournament of the season is understood
    said = _tie(stages.classify(last)) if len(tournament) == len(before) else None
    return " · ".join([*tournament, said]) if said is not None else None


__all__ = ["PHASES", "ROUNDS", "competition", "country", "round_of", "team"]
