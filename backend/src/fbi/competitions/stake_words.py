"""What a place of a table gives, in the reader's words (IA-517; its own module since IA-525): one entry for each objective the scenarios
engine's claims are told of (``fbi.ai.match_stakes.worded``), Spanish and English.

The chronicle's sentences (``fbi.narrative.job.stakes_told``) and the table of combinations the match page draws
(``fbi.api.services.combinations``) take their words from here, so the two never call one place two things. Never «asegurado» nor "sure",
never a likelihood. Pure: words, and the function that puts the phase's name in them."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

TARGET_WORDS: Final[dict[str | None, tuple[str, str]]] = {
    None: ("la siguiente fase del torneo", "the next phase of the competition"),
    "final": ("la final", "the final"), "semi_finals": ("las semifinales", "the semi-finals"),
    "quarter_finals": ("los cuartos de final", "the quarter-finals"), "round_of_16": ("los octavos de final", "the round of 16"),
    "round_of_32": ("los dieciseisavos de final", "the round of 32"),
    "semi_final_groups": ("los cuadrangulares semifinales", "the semi-final groups"),
    "title_group": ("el grupo por el título", "the championship group"),  # IA-518: the upper group of a league that splits
}
"""The phase a line of the table leads to (``match_stakes.TARGETS``), after «para» / "for" or "to"."""


@dataclass(frozen=True)
class StakeWords:
    """The words of one objective, each (Spanish, English) and with ``{t}`` where the phase it leads to goes: what a side has (``got``,
    ``got_both`` of the two sides), what a result gives it (``will``, after the side) and what it is to reach it (``to``, an infinitive),
    what it can no longer do (``lost``, ``lost_both``) and what a result takes from it (``lose``)."""

    got: tuple[str, str]
    got_both: tuple[str, str]
    will: tuple[str, str]
    to: tuple[str, str]
    lost: tuple[str, str]
    lost_both: tuple[str, str]
    lose: tuple[str, str]


OUT_OF: Final = (("ya está eliminado", "is already out"), ("ya están eliminados", "are already out"), ("queda eliminado", "is out"))
DOWN: Final = (("ya ha descendido", "has already been relegated"), ("ya han descendido", "have already been relegated"),
               ("desciende", "is relegated"))
STAKE_WORDS: Final[dict[str, StakeWords]] = {
    "champion": StakeWords(
        ("ya tiene el título", "has already won the title"), ("ya tienen el título", "have already won the title"),
        ("se lleva el título", "wins the title"), ("llevarse el título", "win the title"),
        ("ya no puede llevarse el título", "can no longer win the title"), ("ya no pueden llevarse el título", "can no longer win the title"),
        ("ya no podrá llevarse el título", "can no longer win the title")),
    "promotion": StakeWords(
        ("ya ha logrado el ascenso", "has already won promotion"), ("ya han logrado el ascenso", "have already won promotion"),
        ("asciende", "is promoted"), ("ascender", "win promotion"),
        ("ya no puede ascender", "can no longer go up"), ("ya no pueden ascender", "can no longer go up"),
        ("ya no podrá ascender", "can no longer go up")),
    "promotion_direct": StakeWords(
        ("ya ha logrado el ascenso directo", "has already won automatic promotion"),
        ("ya han logrado el ascenso directo", "have already won automatic promotion"),
        ("asciende directamente", "wins automatic promotion"), ("ascender directamente", "win automatic promotion"),
        ("ya no puede ascender directamente", "can no longer win automatic promotion"),
        ("ya no pueden ascender directamente", "can no longer win automatic promotion"),
        ("ya no podrá ascender directamente", "can no longer win automatic promotion")),
    "relegation": StakeWords(
        ("ya no puede descender", "can no longer be relegated"), ("ya no pueden descender", "can no longer be relegated"),
        ("ya no podrá descender", "can no longer be relegated"), ("evitar el descenso", "avoid relegation"), *DOWN),
    "relegation_direct": StakeWords(
        ("ya no puede descender directamente", "can no longer be relegated automatically"),
        ("ya no pueden descender directamente", "can no longer be relegated automatically"),
        ("ya no podrá descender directamente", "can no longer be relegated automatically"),
        ("evitar el descenso directo", "avoid automatic relegation"), *DOWN),
    "next": StakeWords(
        ("ya está clasificado para {t}", "has already qualified for {t}"), ("ya están clasificados para {t}", "have already qualified for {t}"),
        ("se clasifica para {t}", "goes through to {t}"), ("clasificarse para {t}", "go through to {t}"),
        ("ya no puede clasificarse para {t}", "can no longer go through to {t}"),
        ("ya no pueden clasificarse para {t}", "can no longer go through to {t}"),
        ("ya no podrá clasificarse para {t}", "can no longer go through to {t}")),
    "direct": StakeWords(
        ("ya está clasificado directamente para {t}, sin pasar por el playoff", "has already qualified directly for {t}, without the play-off"),
        ("ya están clasificados directamente para {t}, sin pasar por el playoff", "have already qualified directly for {t}, without the play-off"),
        ("se clasifica directamente para {t}, sin pasar por el playoff", "goes straight through to {t}, without the play-off"),
        ("clasificarse directamente para {t}, sin pasar por el playoff", "go straight through to {t}, without the play-off"),
        ("ya no puede clasificarse directamente para {t}", "can no longer go straight through to {t}"),
        ("ya no pueden clasificarse directamente para {t}", "can no longer go straight through to {t}"),
        ("ya no podrá clasificarse directamente para {t}", "can no longer go straight through to {t}")),
    "playoff": StakeWords(
        ("ya tiene, como mínimo, un puesto en el playoff", "already has a play-off place at least"),
        ("ya tienen, como mínimo, un puesto en el playoff", "already have a play-off place at least"),
        ("tendrá, como mínimo, un puesto en el playoff", "will have a play-off place at least"),
        ("tener, como mínimo, un puesto en el playoff", "have a play-off place at least"),
        ("ya no puede alcanzar el playoff", "can no longer reach the play-off"),
        ("ya no pueden alcanzar el playoff", "can no longer reach the play-off"),
        ("ya no podrá alcanzar el playoff", "can no longer reach the play-off")),
}
"""The objectives the engine's claims are told of (``match_stakes.worded``), in the chronicle's words."""


def objective(words: str, target: str | None) -> tuple[str, str] | None:
    """An objective as something to reach, (Spanish, English): «clasificarse directamente para los octavos de final, sin pasar por el
    playoff» / "go straight through to the round of 16, without the play-off". None when it has no words here."""
    found, phase = STAKE_WORDS.get(words), TARGET_WORDS.get(target)
    if found is None or phase is None:
        return None
    return found.to[0].replace("{t}", phase[0]), found.to[1].replace("{t}", phase[1])
