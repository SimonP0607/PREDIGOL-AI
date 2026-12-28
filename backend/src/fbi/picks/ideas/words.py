"""The words of an idea, of its reasons and of its market, in the two languages (IA-635). Pure, and nothing else: which reasons there are is ``reasons``.

Each fact is a clause that can stand after «Además,» or after a colon, with the figures and the matches it comes from: «Marítimo sumó apenas 1 de los últimos 15
puntos». As an analyst of here says it (tiros al arco, arquero, técnico, cuota), in the past tense, with no adjective a figure does not hold. Two ways of saying
the most repeated ones, by the match, so that a day's picks do not read as one text.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from decimal import Decimal
from typing import Any, Final

from fbi.picks.ideas.catalogue import Idea, Layer
from fbi.picks.ideas.prices import Price
from fbi.picks.ideas.reasons import Note, Signal

VERSION: Final = "idea-words-v1"
Pair = tuple[str, str]
"""Spanish and English."""

LAYER_NAMES: Final[dict[Layer, Pair]] = {
    "formato": ("el formato del torneo", "the format of the competition"), "en_juego": ("lo que se juega cada uno", "what each side plays for"),
    "llegada": ("cómo llegan", "how they arrive"), "estadistica": ("las estadísticas", "the statistics"),
    "noticias": ("las noticias", "the news")}
UNKNOWN: Final[dict[str, Pair]] = {
    "lineups": ("las alineaciones oficiales", "the official line-ups"), "absences": ("la lista de bajas", "the list of absences"),
    "news": ("noticias de los dos equipos", "news of either side"), "h2h": ("cruces anteriores entre los dos", "earlier meetings between the two"),
    "table": ("la tabla", "the table"), "stats": ("las estadísticas de sus partidos", "the statistics of their matches")}
STATUS: Final[dict[str, Pair]] = {"CONFIRMED": ("confirmada", "confirmed"), "PROBABLE": ("probable", "probable"),
                                  "CONTRADICTORY": ("hay versiones distintas", "sources disagree"), "RUMOR": ("rumor", "rumour")}
KINDS: Final[dict[str, Pair]] = {"injury": ("lesión", "injury"), "suspension": ("sanción", "suspended"), "illness": ("enfermedad", "illness"),
                                 "fitness": ("condición física", "fitness")}
ROLES: Final[dict[str, Pair]] = {"keeper": ("arquero titular", "first-choice goalkeeper"), "scorer": ("goleador", "top scorer"), "starter": ("titular", "regular starter")}
COUNT: Final[tuple[Pair, ...]] = (("cero", "no"), ("un", "one"), ("dos", "two"), ("tres", "three"), ("cuatro", "four"), ("cinco", "five"), ("seis", "six"))


def num(x: Any, spanish: bool, *, places: int | None = None) -> str:
    """A figure as it is read: 1,95 in Spanish, 1.95 in English; a whole one without decimals unless they are asked for."""
    value = Decimal(str(x))
    text = f"{value:.{places}f}" if places is not None else f"{value.normalize():f}"
    return text.replace(".", ",") if spanish else text


def odds(x: Any, spanish: bool) -> str:
    return num(x, spanish, places=2)


def pct(x: Any, spanish: bool) -> str:
    return f"{num(x, spanish)} %" if spanish else f"{num(x, spanish)}%"


def ordinal(n: Any, spanish: bool) -> str:
    n = int(n)
    if spanish:
        return f"{n}.º"
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def joined(parts: Sequence[str], spanish: bool) -> str:
    if len(parts) < 2:
        return "".join(parts)
    last = parts[-1]
    link = (" e " if last.lower().startswith(("i", "hi")) and not last.lower().startswith("hie") else " y ") if spanish else " and "
    return f"{', '.join(parts[:-1])}{link}{last}"


def sentence(text: str) -> str:
    """The clause as a sentence of its own."""
    return f"{text[:1].upper()}{text[1:]}{'' if text.endswith(('.', '?', '!')) else '.'}"


def _read(p: Mapping[str, Any], spanish: bool) -> dict[str, Any]:
    """The figures of a fact as they are read; a distance with its thousands apart."""
    out = {k: num(v, spanish) if isinstance(v, int | float | Decimal) and not isinstance(v, bool) else v for k, v in p.items()}
    if isinstance(p.get("km"), int):
        out["km"] = f"{p['km']:,}".replace(",", "." if spanish else ",")
    return out


def _of(options: Sequence[Pair], seed: int) -> Pair:
    return options[seed % len(options)]


# ── each fact ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

_GROUND: Final[dict[str, Pair]] = {"home": ("en casa", "at home"), "away": ("como visitante", "away from home")}
_STANDS_OUT: Final[dict[tuple[str, str], Pair]] = {
    ("goals_for", "most"): ("es el que más goles marca de su tabla: {total} en {n} partidos", "have scored the most goals of their table: {total} in {n} matches"),
    ("goals_for", "least"): ("es el que menos goles marca de su tabla: {total} en {n} partidos", "have scored the fewest goals of their table: {total} in {n} matches"),
    ("goals_against", "most"): ("es el que más goles recibe de su tabla: {total} en {n} partidos", "have allowed the most goals of their table: {total} in {n} matches"),
    ("goals_against", "least"): ("es el que menos goles recibe de su tabla: {total} en {n} partidos", "have allowed the fewest goals of their table: {total} in {n} matches"),
    ("sot_for", "most"): ("es el que más tiros al arco hace de su tabla: {value} por partido", "take the most shots on target of their table: {value} a match"),
    ("sot_for", "least"): ("es el que menos tiros al arco hace de su tabla: {value} por partido", "take the fewest shots on target of their table: {value} a match"),
    ("sot_against", "most"): ("es el que más tiros al arco recibe de su tabla: {value} por partido", "face the most shots on target of their table: {value} a match"),
    ("sot_against", "least"): ("es el que menos tiros al arco recibe de su tabla: {value} por partido", "face the fewest shots on target of their table: {value} a match")}

_FORM_GOOD: Final[tuple[Pair, ...]] = (("{team} sumó {points} de los últimos {of} puntos", "{team} took {points} of the last {of} points"),
                                       ("{team} llega con {points} de los últimos {of} puntos", "{team} arrive with {points} of the last {of} points"))
_FORM_BAD: Final[tuple[Pair, ...]] = (("{team} sumó apenas {points} de los últimos {of} puntos", "{team} took only {points} of the last {of} points"),
                                      ("{team} solo consiguió {points} de los últimos {of} puntos", "{team} managed only {points} of the last {of} points"))


def _form(s: Signal, seed: int) -> Pair:
    p = s.params
    if p["points"] == p["of"]:
        return "{team} ganó sus últimos {n} partidos", "{team} won their last {n} matches"
    if p["points"] == 0:
        return "{team} perdió sus últimos {n} partidos", "{team} lost their last {n} matches"
    return _of(_FORM_GOOD if s.code == "form_good" else _FORM_BAD, seed)


def _ground(s: Signal, seed: int) -> Pair:
    p, (here_es, here_en) = s.params, _GROUND[str(s.params["ground"])]
    if p["wins"] == p["n"]:
        return f"{{team}} ganó sus {{n}} partidos {here_es} esta temporada", f"{{team}} won all {{n}} of their matches {here_en} this season"
    if p["wins"] == 0:
        return f"{{team}} no ganó ninguno de sus {{n}} partidos {here_es} esta temporada", f"{{team}} won none of their {{n}} matches {here_en} this season"
    only_es, only_en = ("solo ", "only ") if s.code == "ground_bad" else ("", "")
    return (f"{{team}} ganó {only_es}{{wins}} de sus {{n}} partidos {here_es} esta temporada",
            f"{{team}} won {only_en}{{wins}} of their {{n}} matches {here_en} this season")


def _run(s: Signal, seed: int) -> Pair:
    least_es, least_en = ("al menos ", "at least ") if s.params.get("at_least") else ("", "")
    end = ("sin perder", "without defeat") if s.code == "unbeaten" else ("sin ganar", "without a win")
    return f"{{team}} lleva {least_es}{{n}} partidos {end[0]}", f"{{team}} have gone {least_en}{{n}} matches {end[1]}"


def _similar(s: Signal, seed: int) -> Pair:
    where = ("ante los equipos que están entre el {first}.º y el {last}.º, la zona de {rival}", "against the sides placed {first_en} to {last_en}, where {rival} are")
    if s.params["wins"] == 0:
        return f"{{team}} no ganó ninguno de sus {{played}} partidos {where[0]}", f"{{team}} won none of their {{played}} matches {where[1]}"
    only = ("solo ", "only ") if s.code == "similar_bad" else ("", "")
    return f"{{team}} ganó {only[0]}{{wins}} de {{played}} {where[0]}", f"{{team}} won {only[1]}{{wins}} of {{played}} {where[1]}"


def _table(s: Signal, seed: int) -> Pair:
    if abs(int(s.params["played"]) - int(s.params["rival_played"])) > 1:  # a gap told without the matches each has played would be another one
        return ("{team} es {rank}.º con {points} puntos en {played} partidos y {rival}, {rival_rank}.º con {rival_points} en {rival_played}",
                "{team} are {rank_en} with {points} points from {played} matches and {rival} {rival_rank_en} with {rival_points} from {rival_played}")
    return ("{team} es {rank}.º con {points} puntos y {rival}, {rival_rank}.º con {rival_points}",
            "{team} are {rank_en} with {points} points and {rival} {rival_rank_en} with {rival_points}")


def _met(s: Signal, seed: int) -> Pair:
    if s.params["wins"] == s.params["n"]:
        return "{team} ganó los últimos {n} cruces entre los dos", "{team} won the last {n} meetings between the two"
    return "{team} ganó {wins} de los últimos {n} cruces entre los dos", "{team} won {wins} of the last {n} meetings between the two"


def _met_goals(s: Signal, seed: int) -> Pair:
    if s.params["over"] == 0:
        return "ninguno de los últimos {n} cruces entre los dos tuvo tres goles", "none of the last {n} meetings between the two had three goals"
    only = ("solo ", "only ") if s.points == "closed" else ("", "")
    return (f"{only[0]}{{over}} de los últimos {{n}} cruces entre los dos {'tuvo' if s.params['over'] == 1 else 'tuvieron'} tres goles o más",
            f"{only[1]}{{over}} of the last {{n}} meetings between the two had three goals or more")


def _seen(s: Signal, seed: int) -> Pair:
    only = ("solo ", "only ") if s.points == "closed" else ("", "")
    what = ("marcaron los dos equipos", "both sides scored") if s.code == "both_scored" else ("hubo tres goles o más", "there were three goals or more")
    return (f"{only[0]}{what[0]} en {{home}} de los últimos {{home_n}} partidos de {{home_team}} y en {{away}} de los de {{away_team}}, "
            "cuando lo habitual en esta competencia es {usual} de cada 100",
            f"{what[1]} in {only[1]}{{home}} of the last {{home_n}} matches of {{home_team}} and {{away}} of those of {{away_team}}, "
            "where {usual} in 100 is usual in this competition")


def _total(s: Signal, seed: int) -> Pair:
    few = ("apenas ", "only ") if s.points == "closed" else ("", "")
    what = (("ocasiones para {total} goles", "chances worth {total} goals") if s.code == "chances_total" else ("{total} tiros al arco", "{total} shots on target"))
    return f"en los partidos de los dos {few[0]}hay {what[0]} en promedio", f"the matches of the two have {few[1]}{what[1]} on average"


def _absent(s: Signal, seed: int) -> Pair:
    """Who is missing, by what he is for his side: the goalkeeper and the scorer first, the usual starters together."""
    out: list[str] = []
    for i in (0, 1):
        first, rest = [], []
        for p in s.params["players"]:
            kind = KINDS.get(str(p.get("kind")))
            name = f"{p['name']}{'' if kind is None else f' ({kind[i]})'}"
            if p["mark"] in ("keeper", "scorer"):
                first.append(f"{'su' if i == 0 else 'their'} {ROLES[p['mark']][i]}, {name}")
            else:
                rest.append(name)
        more = int(s.params["count"]) - len(first)
        if rest and first:
            first.append(joined(rest, i == 0) if more == len(rest) else (f"otros {more} titulares" if i == 0 else f"{more} other regular starters"))
        elif rest:
            first = [(f"{more} titulares: " if i == 0 else f"{more} regular starters: ") + joined(rest, i == 0)]
        out.append((", ni a " if i == 0 else ", and ").join(first))
    return f"{{team}} no tendrá a {out[0]}", f"{{team}} will be without {out[1]}"


_FIXED: Final[dict[str, Pair]] = {
    "chances_ahead": ("{team} crea ocasiones para {made} goles por partido y concede para {allowed}; {rival}, para {rival_made} y {rival_allowed}",
                      "{team} make chances worth {made} goals a match and allow {allowed}; {rival}, {rival_made} and {rival_allowed}"),
    "shots_ahead": ("{team} hace {made} tiros al arco por partido y recibe {allowed}; {rival}, {rival_made} y {rival_allowed}",
                    "{team} take {made} shots on target a match and face {allowed}; {rival}, {rival_made} and {rival_allowed}"),
    "settled": ("{team} ya no se juega nada en la tabla y {rival} sí", "{team} have nothing left to play for in the table and {rival} do"),
    "not_starting": ("{player}, goleador de {team}, no sale de titular", "{player}, {team}'s top scorer, does not start"),
    "draw_enough": ("a {team} le basta con empatar", "a draw is enough for {team}"),
    "needs_win": ("a {team} solo le sirve ganar", "only a win will do for {team}"),
    "both_fear": ("los dos pelean por no descender", "both are fighting relegation"),
    "tie_ahead": ("{team} llega con ventaja de la ida ({goals_for}-{goals_against}) y no necesita ganar",
                  "{team} arrive ahead from the first leg ({goals_for}-{goals_against}) and do not need to win"),
}


def _behind(s: Signal, seed: int) -> Pair:
    gap = int(s.params["gap"])
    es, en = COUNT[min(gap, len(COUNT) - 1)]
    return (f"{{team}} llega a la vuelta {es} {'gol' if gap == 1 else 'goles'} abajo y tiene que salir a buscarlo",
            f"{{team}} go into the second leg {en} {'goal' if gap == 1 else 'goals'} down and have to go and get it")


def _one_out(s: Signal, seed: int) -> Pair:
    role = ROLES["keeper" if s.code == "keeper_out" else "scorer"]
    kind = KINDS.get(str(s.params.get("kind")))
    return (f"{{team}} no tendrá a su {role[0]}, {{player}}{'' if kind is None else f' ({kind[0]})'}",
            f"{{team}} will be without their {role[1]}, {{player}}{'' if kind is None else f' ({kind[1]})'}")


_BY_CODE: Final[dict[str, Any]] = {
    "form_good": _form, "form_bad": _form, "ground_good": _ground, "ground_bad": _ground, "unbeaten": _run, "winless": _run, "similar_good": _similar,
    "similar_bad": _similar, "table_gap": _table, "met_won": _met, "met_goals": _met_goals, "goals_seen": _seen, "both_scored": _seen, "chances_total": _total,
    "shots_total": _total, "absent": _absent, "tie_behind": _behind, "keeper_out": _one_out, "scorer_out": _one_out}
CODES: Final = frozenset({*_BY_CODE, *_FIXED, "stands_out"})
"""Every code a sentence is written for: ``reasons`` writes no other (a test holds the two together)."""


def clause(s: Signal, seed: int = 0) -> Pair:
    """A fact in the two languages, to stand after a colon or a comma."""
    if s.code == "stands_out":
        es, en = _STANDS_OUT[(str(s.params["metric"]), str(s.params["end"]))]
        es, en = f"{{team}} {es}", f"{{team}} {en}"
    else:
        es, en = _BY_CODE[s.code](s, seed) if s.code in _BY_CODE else _FIXED[s.code]
    ranks = {f"{k}_en": ordinal(s.params[k], False) for k in ("rank", "rival_rank", "first", "last") if s.params.get(k) is not None}
    return es.format(**_read(s.params, True)), en.format(**(_read(s.params, False) | ranks))


_NOTES: Final[dict[str, Pair]] = {
    "rotation": ("{team} llega con {days} días de descanso, y con tan pocos repite {repeated_short} titulares en promedio en vez de {repeated_longer}",
                 "{team} come {days} days after their last match, and after so few they repeat {repeated_short} starters on average rather than {repeated_longer}"),
    "next_match": ("{team} juega {days} días después en {competition} y puede rotar", "{team} play again {days} days later in {competition} and may rotate"),
    "rest": ("{team} descansó {days} días y {rival}, {rival_days}", "{team} had {days} days of rest and {rival} {rival_days}"),
    "busy": ("es el {nth}.º partido de {team} en {days} días", "it is the {nth_en} match of {team} in {days} days"),
    "trip": ("{team} juega a {km} km de su estadio", "{team} play {km} km from their ground"),
    "ninety": ("solo cuentan los 90 minutos: el tiempo extra no entra", "only the 90 minutes count: extra time does not"),
    "houses_lower": ("las casas lo ven menos probable que nosotros: {houses_pct} %", "the houses see it less likely than we do: {houses_pct}%"),
    "drift": ("las casas lo daban al {opened_pct} % cuando abrieron y ahora al {houses_pct} %", "the houses had it at {opened_pct}% when they opened and at {houses_pct}% now"),
}


def note(n: Note) -> Pair:
    """What a pick depends on or can go wrong with it."""
    p = n.params
    if n.code == "doubt":
        role = ROLES[str(p["mark"])]
        return f"{p['player']}, {role[0]} de {p['team']}, está en duda", f"{p['player']}, {p['team']}'s {role[1]}, is a doubt"
    if n.code == "coach":
        return ((f"{p['team']} cambió de técnico", f"{p['team']} changed their coach") if p.get("firm") else
                (f"hay noticias de un cambio de técnico en {p['team']}", f"there is news of a change of coach at {p['team']}"))
    es, en = _NOTES[n.code]
    ranks = {"nth_en": ordinal(p["nth"], False)} if p.get("nth") is not None else {}
    return es.format(**_read(p, True)), en.format(**(_read(p, False) | ranks))


# ── the idea and its market ────────────────────────────────────────────────────────────────────────────────────────────────────────────

def idea(i: Idea, home: str, away: str) -> Pair:
    team = home if i.side == "home" else away
    return {"superior": (f"{team} es superior", f"{team} are the better side"), "abierto": ("partido abierto", "an open match"),
            "cerrado": ("partido cerrado", "a tight match")}[i.key]


def market(p: Price, home: str, away: str) -> Pair:
    """A selection as a reader says it: «gana Braga», «Braga gana por dos goles o más», «más de 2,5 goles»."""
    team = {"Home": home, "Away": away, "1X": home, "X2": away}.get(p.selection, "")
    if p.market == "1X2" and p.selection in ("Home", "Away"):
        return f"gana {team}", f"{team} to win"
    if p.market == "DC" and p.selection in ("1X", "X2"):
        return f"{team} gana o empata", f"{team} to win or draw"
    if p.market == "AH" and p.selection in ("Home", "Away") and p.line < 0 and p.line % 1 != 0:
        es, en = COUNT[int(-p.line + Decimal("0.5"))]
        return f"{team} gana por {es} goles o más", f"{team} to win by {en} goals or more"
    if p.market == "OU" and p.selection in ("Over", "Under"):
        more = p.selection == "Over"
        return f"{'más' if more else 'menos'} de {num(p.line, True)} goles", f"{'over' if more else 'under'} {num(p.line, False)} goals"
    if p.market == "BTTS":
        return ("marcan los dos equipos", "both teams to score") if p.selection == "Yes" else ("no marcan los dos equipos", "both teams not to score")
    raise ValueError(f"no words for {p.market} {p.selection} {p.line}")


def layers(of: Sequence[Layer]) -> Pair:
    return joined([LAYER_NAMES[x][0] for x in of], True), joined([LAYER_NAMES[x][1] for x in of], False)
