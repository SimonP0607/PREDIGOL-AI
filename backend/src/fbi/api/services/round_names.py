"""The name of a match's round for the lists and the headers, when the provider's label is not it (IA-504): the promotion play-off a league files
as «Final», the preliminary round a cup files as «Round of 32». By the competition's own rules (``fbi.competitions.round_words``).

IA-526 (asked by UX on 23-dic-2026, for «Campeón: X» and «Por el título»): what a tie decides came as a code only with a name of its own, so the
finals called by their label carried none - Colombia's, Mexico's, the Libertadores', the World Cup's; 48 of the 62 finals of the last 200 days
without a code were for a title. ``match_round`` is what a match carries: the name by the rules, or, of the final and the third-place match whose
label says it, the words the page has for that label, with their code. Only of a competition whose sheet says its final gives a title: the «Final» of a
qualifying competition gives a place, and a friendly's gives nothing. Of a league, only where its label is known to be of the play-offs for its title.

IA-659 (31-dic-2026): A MATCH IS NAMED BY THE RULES OF ITS DAY. The provider filed the Gran Final of Costa Rica's Apertura under the label of the final
before it («Apertura - Final»): Cartaginés - Saprissa of 30-dic-2026, the first leg of the tie for the title, was headed «Final de la segunda ronda ·
Decide quién juega la Gran Final». The rulebook now has a version for each of the two series, by their days, as the chronicle already read it
(``fbi.narrative.job._tie_by_rules``); ``on`` is the day of the match, for the lists and the headers to read the same one. Without it, the version in
force last: what a round's label means today."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from functools import lru_cache
from typing import Final

from fbi.api.contracts.common import RoundName
from fbi.competitions import round_words, sheet
from fbi.competitions.stages import match_day_of

NO_NAME: Final = RoundName(es="Eliminatoria", en="Knock-out tie")
"""A tie of a league that no rulebook says what it is: never its label, which would call a promotion play-off «Final»."""
LEAGUE: Final = "domestic_league"
"""``core.competitions.competition_type`` of a league, for a competition the coverage of the rulebooks does not list."""
TITLES: Final = frozenset({"league", "cup", "league_cup", "supercup", "continental_clubs", "continental_supercup", "intercontinental",
                           "national_teams"})
"""The kinds of competition (``config/competitions/sheets.yaml``) whose final gives a title."""
SAID: Final[Mapping[str, tuple[str, str, round_words.Decides]]] = {
    "final": ("Final", "Final", "title"), "super final": ("Superfinal", "Super final", "title"),
    **dict.fromkeys(("3rd place", "third place", "3rd place final"), ("Tercer puesto", "Third place", "position"))}
"""The labels that say a final or a third-place match, in the page's own words for them (``match.round.stage`` of its texts; a test)."""
TOURNAMENTS: Final = frozenset({"Apertura", "Clausura", "Torneo Intermedio"})
"""What may come before them in a label: the tournament of the season it is the final of. The page writes them as they are."""


@lru_cache(maxsize=16384)
def round_name(league: int | None, season: int | None, label: str | None, competition_type: str | None = None,
               on: date | None = None) -> RoundName | None:
    """The name of a round, or None when its label says it (a match day, most rounds of a cup, a league's play-offs for its title). ``on``
    (IA-659): the day of the match, where one label is of two series in a season."""
    called, day = round_words.stage_called(league, season, label), match_day_of(label)
    if called is not None:
        return RoundName(es=called.es if day is None else f"{called.es} · Fecha {day}", en=called.en if day is None else f"{called.en} · Matchday {day}")
    told = round_words.told(league, season, label, kind="league" if competition_type == LEAGUE else "cup", on=on)
    if told is None:
        return None
    if told.words is None:
        return NO_NAME
    w = told.words
    return RoundName(es=w.label("es"), en=w.label("en"), decides_es=w.decides_es, decides_en=w.decides_en, decides=w.decides, last=w.last)


@lru_cache(maxsize=16384)
def match_round(league: int | None, season: int | None, label: str | None, competition_type: str | None = None,
                on: date | None = None) -> RoundName | None:
    """What a match carries of its round (IA-526): its name by the rules (``round_name``), or the label's own words with the code of what a
    final, or a third-place match, decides. None for any other round its label says. ``on`` (IA-659): the day of the match."""
    if (name := round_name(league, season, label, competition_type, on)) is not None or not label:
        return name
    entry, (*before, last) = sheet.entry_of(league), label.strip().split(" - ")
    said = SAID.get(last.lower())
    if said is None or entry is None or entry.kind not in TITLES or not TOURNAMENTS.issuperset(before):
        return None
    es, en, decides = said
    return RoundName(es=" · ".join([*before, es]), en=" · ".join([*before, en]), decides=decides, last=True)


__all__ = ["NO_NAME", "match_round", "round_name"]
