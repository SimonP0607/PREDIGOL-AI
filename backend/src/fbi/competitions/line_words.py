"""What each line of a table is called for a reader, in Spanish and English (IA-699): «Campeón», «Ascenso directo», «Libertadores, fase de grupos»,
«Grupo por el título».

WHY. A regulation in ``config/rules`` says where a line leads in its own words and for whoever checks it («two-legged Relegation against the 16th of the
Bundesliga», «Mesterskabsspil», «top six (places 1 to 6 at the end of the season)»): half of them in a language no reader has and none short enough for
the head of a column. «Cómo termina la temporada» has one column for each line.

HOW. By what the line is (``kind``) and, where that does not say it - the phase a table leads to, the cup abroad -, by where it leads (``target``), one
entry for each way a regulation in force writes it. A test asks for the name of every line of every regulation in force: a new one comes with its names.

The words of the matches (``stake_words``: «clasificarse para los cuadrangulares») are another thing: these are names, those are sentences. Pure.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

Name = tuple[str, str]
"""Spanish, English."""

TITLE_GROUP: Final[Name] = ("Grupo por el título", "Championship group")
STAY_GROUP: Final[Name] = ("Grupo por la permanencia", "Relegation group")
UP: Final[Name] = ("Play-off de ascenso", "Promotion play-off")
SEMI_FINALS: Final[Name] = ("Semifinales", "Semi-finals")
QUARTER_FINALS: Final[Name] = ("Cuartos de final", "Quarter-finals")
ROUND_OF_16: Final[Name] = ("Octavos de final", "Round of 16")
FOUR_GROUPS: Final[Name] = ("Cuadrangulares", "Semi-final groups")
BEFORE_SEMI_FINALS: Final[Name] = ("Ronda previa a las semifinales", "Round before the semi-finals")
CHAMPIONS: Final[Name] = ("Champions League", "Champions League")
EUROPA: Final[Name] = ("Europa League", "Europa League")
CONFERENCE: Final[Name] = ("Conference League", "Conference League")
FOR_THE_CONFERENCE: Final[Name] = ("Play-off por la Conference League", "Conference League play-off")
WOMENS_CHAMPIONS: Final[Name] = ("Champions League femenina", "Women's Champions League")
WOMENS_EUROPE: Final[Name] = ("Copas europeas femeninas", "Women's European cups")
ASIA: Final[Name] = ("Copas de Asia", "Asian cups")
LIBERTADORES: Final[Name] = ("Libertadores", "Libertadores")
GROUP_STAGE: Final[Name] = ("Libertadores, fase de grupos", "Libertadores, group stage")
BEFORE_THE_GROUPS: Final[Name] = ("Libertadores, fase previa", "Libertadores, qualifying")
SUDAMERICANA: Final[Name] = ("Sudamericana", "Sudamericana")

NEXT_PHASE: Final[dict[str, Name]] = {
    "Championship Conference (places 1 to 6 at the end)": TITLE_GROUP, "Championship Group (places 1-6 at the end)": TITLE_GROUP,
    "Championship group (final places 1-4)": TITLE_GROUP, "Group A (places 1-6)": TITLE_GROUP, "Kampioenen Play-off": TITLE_GROUP,
    "Meistergruppe": TITLE_GROUP, "Mesterskabsspil": TITLE_GROUP, "Play-Off": TITLE_GROUP, "play-off": TITLE_GROUP, "Skupina O titul": TITLE_GROUP,
    "Upper play-off": TITLE_GROUP, "final stage, first group (title, places 1-6)": TITLE_GROUP, "group A (Plej of)": TITLE_GROUP,
    "nadstavbová skupina o titul": TITLE_GROUP, "top six (places 1 to 6 at the end of the season)": TITLE_GROUP,
    "Oprykningsspil": ("Grupo por el ascenso", "Promotion group"),
    "Relegation Conference (places 11 to 16 at the end)": STAY_GROUP, "Relegation Group (places 7-12 at the end)": STAY_GROUP,
    "Relegation group (final places 9-14)": STAY_GROUP, "Group B (places 7-14)": STAY_GROUP, "Lower play-off": STAY_GROUP, "Play-Out": STAY_GROUP,
    "play-out": STAY_GROUP, "Qualifikationsgruppe": STAY_GROUP, "Skupina O záchranu": STAY_GROUP, "bottom six (places 7 to 12 at the end of the season)": STAY_GROUP,
    "final stage, second group (places 7-20)": STAY_GROUP, "group B (Plej aut)": STAY_GROUP, "nadstavbová skupina o udržanie": STAY_GROUP,
    "pool playing to stay in the 1. division": STAY_GROUP, "pool playing to stay in the Superliga": STAY_GROUP,
    "Cuadrangular por la permanencia (two of four relegated)": ("Cuadrangular por la permanencia", "Relegation group of four"),
    "Conference League group (final places 5-8)": ("Grupo por la Conference League", "Conference League group"),
    "Play-Off Conference (places 7 to 10 at the end)": ("Grupo intermedio", "Middle group"), "Play-off 2": ("Segundo grupo", "Second group"),
    "Play-off o umístění (two-legged semi-finals 7v10 and 8v9, then a two-legged final)": ("Play-off del 7.º al 10.º", "Play-off for 7th to 10th"),
    "Grand final": ("Final", "Grand final"), "Finals Series semi-finals": SEMI_FINALS, "play-offs for the title (semi-finals)": SEMI_FINALS,
    "semi-finals": SEMI_FINALS, "semifinales": SEMI_FINALS, "quarter-finals": QUARTER_FINALS, "cuartos de final": QUARTER_FINALS,
    "Play In (cuartos de final)": QUARTER_FINALS, "Playoff por el título, quarter-finals (direct)": QUARTER_FINALS, "Round of 16": ROUND_OF_16,
    "octavos de final": ROUND_OF_16, "cuadrangulares": FOUR_GROUPS, "cuadrangulares semifinales": FOUR_GROUPS,
    "Finals Series elimination finals (3 v 6, 4 v 5)": BEFORE_SEMI_FINALS, "knock-out round": BEFORE_SEMI_FINALS, "clasificación a semifinal": BEFORE_SEMI_FINALS,
    "repechaje": ("Repechaje", "Round before the semi-finals"), "Round One best-of-3 series": ("Primera ronda de los play-offs", "Play-offs, round one"),
    "play-offs with places 17-24 of Premier League 2": ("Play-off con la Premier League 2", "Play-off with Premier League 2"),
}
CONTINENTAL: Final[dict[str, Name]] = {
    "UEFA Champions League": CHAMPIONS, "UEFA Champions League (entry stage set by the UEFA coefficient)": CHAMPIONS,
    "UEFA Champions League league phase 2027/28": ("Champions League, fase de liga", "Champions League, league phase"),
    "UEFA Champions League third qualifying round 2027/28": ("Champions League, fase previa", "Champions League, qualifying"),
    "UEFA Europa League": EUROPA, "UEFA Europa League second qualifying round 2027/28": ("Europa League, fase previa", "Europa League, qualifying"),
    "UEFA Conference League": CONFERENCE,
    "UEFA Europa League / UEFA Conference League": ("Europa League o Conference League", "Europa League or Conference League"),
    "UEFA competitions": ("Copas europeas", "European cups"), "UEFA Women's Champions League": WOMENS_CHAMPIONS, "UEFA Women's Champions League 2027/28": WOMENS_CHAMPIONS,
    "UEFA Women's Europa Cup": ("Europa Cup femenina", "Women's Europa Cup"), "UEFA women's competitions (France's places 1-3)": WOMENS_EUROPE,
    "a UEFA women's club competition 2027/28": WOMENS_EUROPE, "AFC Champions League": ("Champions de Asia", "AFC Champions League"),
    "AFC Champions League Elite": ("Champions de Asia, Élite", "AFC Champions League Elite"), "AFC Champions League Two": ("Champions de Asia, Two", "AFC Champions League Two"),
    "AFC club competitions": ASIA, "highest AFC club competition with a place for Singapore": ASIA,
    "CAF Champions League": ("Champions de África", "CAF Champions League"), "CAF Confederation Cup": ("Copa Confederación de África", "CAF Confederation Cup"),
    "CONMEBOL Libertadores 2027 group stage": GROUP_STAGE, "CONMEBOL Libertadores 2028 group stage": GROUP_STAGE,
    "CONMEBOL Libertadores 2027 preliminary phase": BEFORE_THE_GROUPS, "CONMEBOL Libertadores 2028 preliminary phase": BEFORE_THE_GROUPS,
    "CONMEBOL Libertadores 2028 (Ecuador 2; Ecuador 1 if it also wins the title)": LIBERTADORES,
    "CONMEBOL Sudamericana 2027": SUDAMERICANA, "CONMEBOL Sudamericana 2028": SUDAMERICANA, "CONMEBOL Sudamericana 2028 (Ecuador 1-3)": SUDAMERICANA,
}
PLAY_OFF: Final[dict[str, Name]] = {
    "Conference League qualification play-off": FOR_THE_CONFERENCE, "European Play-Offs for a UEFA Conference League place": FOR_THE_CONFERENCE,
    "one match between them for the play-off for the Conference League": FOR_THE_CONFERENCE, "one match for the last Conference League place": FOR_THE_CONFERENCE,
    "one-match play-off for a UEFA Conference League place": FOR_THE_CONFERENCE, "semi-final for the last Conference League place": FOR_THE_CONFERENCE,
    "semi-finals for the last Conference League place": FOR_THE_CONFERENCE,
    "play-off Europees ticket (UEFA Conference League second qualifying round)": FOR_THE_CONFERENCE,
    "one-match final for Denmark's lowest-ranked UEFA place": ("Partido por la última copa europea", "Match for the last European place"),
    "Europacup-Play-off final": ("Play-off europeo, final", "European play-off, final"),
    "Europacup-Play-off semi-final (at home)": ("Play-off europeo, semifinal", "European play-off, semi-final"),
    "Playoff por el título, single-match preliminaries": ("Ronda previa por el título", "Title play-off, first round"),
    "Wild Card match (8 v 9, hosted by the 8th)": ("Repechaje de los play-offs", "Wild card match"),
    "promotion play-offs, first national round": ("Play-off de ascenso, 1.ª ronda nacional", "Promotion play-off, 1st national round"),
    "promotion play-offs, second national round": ("Play-off de ascenso, 2.ª ronda nacional", "Promotion play-off, 2nd national round"),
    "promotion play-offs, first round of the group": ("Play-off de ascenso, 1.ª ronda del grupo", "Promotion play-off, 1st group round"),
    "promotion play-offs, first round of the group (5 v 10, 6 v 9, 7 v 8)": ("Play-off de ascenso, 1.ª ronda del grupo", "Promotion play-off, 1st group round"),
    "promotion play-offs, second round of the group": ("Play-off de ascenso, 2.ª ronda del grupo", "Promotion play-off, 2nd group round"),
}


def _name(kind: str, target: str | None, by: str, lines: Sequence[tuple[str, str | None, str]]) -> Name:
    beside = {k for k, _, _ in lines}
    if kind == "champion":
        return "Campeón", "Champion"
    if kind == "promotion":
        straight = by != "knockout" and ("playoff_place" in beside or any(k == kind and b == "knockout" for k, _, b in lines))
        return ("Ascenso directo", "Automatic promotion") if straight else ("Ascenso", "Promotion")
    if kind == "relegation":
        return ("Descenso directo", "Automatic relegation") if "relegation_playoff" in beside else ("Descenso", "Relegation")
    if kind == "relegation_playoff":
        return "Play-off por no descender", "Relegation play-off"
    if kind == "eliminated":
        return "Fuera de la fase final", "Out of the finals"
    if kind == "playoff_place":
        return PLAY_OFF[target] if target in PLAY_OFF else UP if "promotion" in beside else PLAY_OFF[str(target)]
    return {"next_phase": NEXT_PHASE, "continental": CONTINENTAL}[kind][str(target)]


def names(lines: Sequence[tuple[str, str | None, str]]) -> list[Name | None]:
    """The name of each line of a table: what it is, where it leads and what decides it (``season_outlook.Line``). They are named together: with a play-off
    beside it, a promotion is the automatic one. None for a line nobody has named, which no reader sees."""
    out: list[Name | None] = []
    for kind, target, by in lines:
        try:
            out.append(_name(kind, target, by, lines))
        except KeyError:
            out.append(None)
    return out
