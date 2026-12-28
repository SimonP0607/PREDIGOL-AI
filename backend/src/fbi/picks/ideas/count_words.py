"""The words of the ideas about the corners, the cards and the shots (IA-636), in the two languages: what each fact says, the ideas and the markets. Pure, and with the
same rules as ``words``: a number as it was counted, nobody else's name for where the data comes from, and no word that promises anything.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any, Final

from fbi.picks.ideas.catalogue import Idea
from fbi.picks.ideas.prices import Price
from fbi.picks.ideas.reasons import Signal

Pair = tuple[str, str]
NAMES: Final[dict[str, Pair]] = {"corners": ("córners", "corners"), "cards": ("tarjetas", "cards"), "shots": ("tiros", "shots")}
IDEAS: Final[dict[str, Pair]] = {
    "muchos_corners": ("partido de muchos córners", "a match with many corners"), "pocos_corners": ("partido de pocos córners", "a match with few corners"),
    "muchas_tarjetas": ("partido de muchas tarjetas", "a match with many cards"), "pocas_tarjetas": ("partido de pocas tarjetas", "a match with few cards"),
    "muchos_tiros": ("partido de muchos tiros", "a match with many shots"), "pocos_tiros": ("partido de pocos tiros", "a match with few shots")}
COUNT_OF: Final[dict[str, str]] = {"CORNERS_OU": "corners", "CARDS_OU": "cards", "SHOTS_OU": "shots"}
_FIGHT: Final[dict[str, Pair]] = {"relegation": ("por no descender", "relegation"), "title": ("por el título", "the title"), "promotion": ("por ascender", "promotion")}


def idea(i: Idea, team: str) -> Pair:
    return (f"{team} saca más córners", f"{team} take more corners") if i.key == "mas_corners" else IDEAS[i.key]


def market(p: Price, home: str, away: str, num: Callable[[Any, bool], str]) -> Pair | None:
    """«más de 9,5 córners», «Braga saca más córners»; None for a market that is none of these."""
    if p.market == "CORNERS_1X2" and p.selection in ("Home", "Away"):
        team = home if p.selection == "Home" else away
        return f"{team} saca más córners", f"{team} to take more corners"
    count = COUNT_OF.get(p.market)
    if count is None or p.selection not in ("Over", "Under"):
        return None
    more, (es, en) = p.selection == "Over", NAMES[count]
    return f"{'más' if more else 'menos'} de {num(p.line, True)} {es}", f"{'over' if more else 'under'} {num(p.line, False)} {en}"


def _seen(s: Signal) -> Pair:
    es, en = NAMES[str(s.params["count"])]
    way = ("más", "more than") if s.points == "more" else ("menos", "fewer than")
    return (f"hubo {way[0]} de {{line}} {es} en {{home}} de los últimos {{n}} partidos de {{home_team}} y en {{away}} de los de {{away_team}}, "
            "cuando lo habitual en esta competencia es {usual} de cada 100",
            f"there were {way[1]} {{line}} {en} in {{home}} of the last {{n}} matches of {{home_team}} and in {{away}} of those of {{away_team}}, "
            "when the usual in this competition is {usual} in 100")


def _volume(s: Signal) -> Pair:
    more = s.points == "more"
    return (f"en los últimos partidos de los dos se tira {'mucho' if more else 'poco'}: {{mean}} tiros en promedio, con {{line}} como referencia de esta competencia",
            f"there is {'a lot of' if more else 'little'} shooting in the last matches of the two: {{mean}} shots on average, with {{line}} as this competition's mark")


def _chances(s: Signal) -> Pair:
    return "en los partidos de los dos hay ocasiones para {total} goles en promedio", "the matches of the two have chances worth {total} goals on average"


_STANDS: Final[dict[tuple[str, str], Pair]] = {
    ("corners", "most"): ("más córners saca", "take the most corners"), ("corners", "least"): ("menos córners saca", "take the fewest corners"),
    ("sot_for", "most"): ("más tiros al arco hace", "have the most shots on target"), ("sot_for", "least"): ("menos tiros al arco hace", "have the fewest shots on target"),
    ("sot_against", "most"): ("más tiros al arco recibe", "face the most shots on target"), ("sot_against", "least"): ("menos tiros al arco recibe", "face the fewest shots on target")}


def _stands_out(s: Signal) -> Pair:
    es, en = _STANDS[str(s.params["metric"]), str(s.params["end"])]
    return f"{{team}} es el que {es} de su tabla: {{value}} por partido", f"{{team}} {en} in their table: {{value}} a match"


def _referee(s: Signal) -> Pair:
    return ("el árbitro, {referee}, saca {cards} tarjetas por partido en {matches} partidos, con {line} como referencia de esta competencia",
            "the referee, {referee}, shows {cards} cards a match over {matches} matches, with {line} as this competition's mark")


def _rivalry(s: Signal) -> Pair:
    return f"es {s.params['es']}", f"it is {s.params['en']}"


def _same_fight(s: Signal) -> Pair:
    es, en = _FIGHT[str(s.params["pressure"])]
    return f"los dos pelean {es}", f"both are fighting for {en}" if s.params["pressure"] != "relegation" else "both are fighting relegation"


def _both_settled(s: Signal) -> Pair:
    return "ninguno de los dos se juega ya nada en la tabla", "neither side has anything left to play for in the table"


def _chase(s: Signal) -> Pair:
    one = int(s.params["gap"]) == 1
    return (f"{{team}} llega {'un gol' if one else '{gap} goles'} abajo de la ida y tiene que ir a buscarlo",
            f"{{team}} are {'a goal' if one else '{gap} goals'} down from the first leg and have to go and get it")


def _only_a_win(s: Signal) -> Pair:
    return "a {team} solo le sirve ganar", "only a win will do for {team}"


def _ahead(s: Signal) -> Pair:
    return ("{team} saca {made} córners por partido y concede {allowed}; {rival}, {rival_made} y {rival_allowed}",
            "{team} take {made} corners a match and allow {allowed}; {rival}, {rival_made} and {rival_allowed}")


def _ground(s: Signal) -> Pair:
    here, there = (("en casa", "at home"), ("fuera", "away")) if s.params["ground"] == "home" else (("fuera", "away"), ("en casa", "at home"))
    return (f"{{team}} saca {{made}} córners por partido {here[0]} y {{rival}}, {{rival_made}} {there[0]}, en los últimos cinco de cada uno",
            f"{{team}} take {{made}} corners a match {here[1]} and {{rival}} {{rival_made}} {there[1]}, over the last five of each")


CLAUSES: Final[Mapping[str, Callable[[Signal], Pair]]] = {
    "count_seen": _seen, "shots_volume": _volume, "chances_volume": _chances, "count_stands_out": _stands_out, "referee": _referee, "rivalry": _rivalry,
    "same_fight": _same_fight, "both_settled": _both_settled, "chase": _chase, "only_a_win": _only_a_win, "corners_ahead": _ahead, "corners_ground": _ground}
"""Every code ``counts`` writes, with its words (a test holds the two together)."""
