"""The words of an idea, of its reasons and of its market, in the two languages (IA-635). Pure, and nothing else: which reasons there are is ``reasons``.

Each fact is a clause that can stand after «Además,» or after a colon, with the figures and the matches it comes from: «Marítimo sumó apenas 1 de los últimos 15
puntos». As an analyst of here says it (tiros al arco, arquero, técnico, cuota), in the past tense, with no adjective a figure does not hold. Two ways of saying
the most repeated ones, by the match, so that a day's picks do not read as one text.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from decimal import Decimal
from typing import Any, Final

from fbi.core import spoken
from fbi.picks.ideas import catalogue as cat
from fbi.picks.ideas import count_words
from fbi.picks.ideas.catalogue import Idea, Layer
from fbi.picks.ideas.prices import Price, least_odds
from fbi.picks.ideas.reasons import Note, Signal
from fbi.statmath import formulas as fx

VERSION: Final = "idea-words-v2"
Pair = tuple[str, str]
"""Spanish and English."""

LAYER_NAMES: Final[dict[Layer, Pair]] = {
    "formato": ("el formato del torneo", "the format of the competition"), "en_juego": ("lo que se juega cada uno", "what each side plays for"),
    "llegada": ("la forma con la que llegan", "the form they arrive with"), "estadistica": ("las estadísticas", "the statistics"),
    "noticias": ("las noticias", "the news")}
UNKNOWN: Final[dict[str, Pair]] = {
    "lineups": ("las alineaciones oficiales", "the official line-ups"), "absences": ("la lista de bajas", "the list of absences"),
    "news": ("noticias de los dos equipos", "news of either side"), "news_one": ("noticias de uno de los dos equipos", "news of one of the two sides"),
    "h2h": ("cruces anteriores entre los dos", "earlier meetings between the two"),
    "table": ("la tabla", "the table"), "referee": ("el árbitro", "the referee"), "stats": ("las estadísticas de sus partidos", "the statistics of their matches")}
STATUS: Final[dict[str, Pair]] = {"CONFIRMED": ("confirmada", "confirmed"), "PROBABLE": ("probable", "probable"),
                                  "CONTRADICTORY": ("hay versiones distintas", "sources disagree"), "RUMOR": ("rumor", "rumour")}
DOUBT_CONFIRMED: Final[Pair] = ("duda confirmada", "a confirmed doubt")
KINDS: Final[dict[str, Pair]] = {"injury": ("lesión", "injury"), "suspension": ("sanción", "suspended"), "illness": ("enfermedad", "illness"),
                                 "fitness": ("condición física", "fitness")}
ROLES: Final[dict[str, Pair]] = {"keeper": ("arquero titular", "first-choice goalkeeper"), "scorer": ("goleador", "top scorer"), "starter": ("titular", "regular starter")}
COUNT: Final = count_words.COUNT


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


def linked(es: str) -> str:
    """«y» as it is said before the sound of an i: «e Inter», «e Hibernian»; and «y Iago», «y hierro»."""
    return spoken.told(es)


def joined(parts: Sequence[str], spanish: bool) -> str:
    if len(parts) < 2:
        return "".join(parts)
    told = f"{', '.join(parts[:-1])} {'y' if spanish else 'and'} {parts[-1]}"
    return linked(told) if spanish else told


def sentence(text: str) -> str:
    """The clause as a sentence of its own."""
    return f"{text[:1].upper()}{text[1:]}{'' if text.endswith(('.', '?', '!')) else '.'}"


_MADE: Final = ("made", "allowed", "rival_made", "rival_allowed")
AVERAGES: Final[Mapping[str, tuple[int, tuple[str, ...]]]] = {
    "chances_ahead": (2, _MADE), "chances_total": (2, ("total",)), "chances_volume": (2, ("total",)),
    "shots_ahead": (1, _MADE), "shots_total": (1, ("total",)), "shots_volume": (1, ("mean",)), "stands_out": (2, ("value",)), "count_stands_out": (2, ("value",)),
    "referee": (1, ("cards",)), "corners_ahead": (1, _MADE), "corners_ground": (1, ("made", "rival_made")), "rotation": (1, ("repeated_short", "repeated_longer"))}
"""The averages a fact tells, by its code, and with how many decimals: as the reader finds the same figure on the page of the match - the chances with two and the
shots, the corners and the cards with one, in its table; the one a side stands out by with two, in the chronicle. All the averages of a sentence with the same
(IA-702): on 1 Jan 2027 a pick said «saca 7,2 córners por partido y concede 4,4; Auckland, 4,33 y 5,22»."""


def average(x: Any, spanish: bool, places: int) -> str:
    """An average with its decimals, the half up as the page rounds it: 4,25 is 4,3; and «6,0», never «6»."""
    return num(fx.half_up(float(x), places), spanish, places=places)


def averages(code: str, p: Mapping[str, Any], spanish: bool) -> dict[str, str]:
    """The averages of a fact as its sentence tells them."""
    places, keys = AVERAGES.get(code, (0, ()))
    return {k: average(p[k], spanish, places) for k in keys if isinstance(p.get(k), int | float | Decimal)}


def _read(code: str, p: Mapping[str, Any], spanish: bool) -> dict[str, Any]:
    """The figures of a fact as they are read; a distance with its thousands apart."""
    out: dict[str, Any] = {k: num(v, spanish) if isinstance(v, int | float | Decimal) and not isinstance(v, bool) else v for k, v in p.items()}
    if isinstance(p.get("km"), int):
        out["km"] = f"{p['km']:,}".replace(",", "." if spanish else ",")
    return out | averages(code, p, spanish)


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
    if s.params["over"] == s.params["n"]:
        return "los últimos {n} cruces entre los dos tuvieron tres goles o más", "the last {n} meetings between the two had three goals or more"
    only = ("solo ", "only ") if s.points == "closed" else ("", "")
    return (f"{only[0]}{{over}} de los últimos {{n}} cruces entre los dos {'tuvo' if s.params['over'] == 1 else 'tuvieron'} tres goles o más",
            f"{only[1]}{{over}} of the last {{n}} meetings between the two had three goals or more")


def _seen(s: Signal, seed: int) -> Pair:
    p, few = s.params, s.points == "closed"
    home, away = (int(p["home"]), int(p["home_n"]), "home_team"), (int(p["away"]), int(p["away_n"]), "away_team")
    usual = "cuando lo habitual en esta competencia es {usual} de cada 100", "where {usual} in 100 is usual in this competition"
    what = ("marcaron los dos equipos", "both sides scored") if s.code == "both_scored" else ("hubo tres goles o más", "there were three goals or more")
    if few and home[0] == 0 == away[0] and home[1] == away[1]:
        never = ("no marcaron los dos equipos", "both sides did not score") if s.code == "both_scored" else ("no hubo tres goles", "there were not three goals")
        return (f"{never[0]} en ninguno de los últimos {{home_n}} partidos de {{home_team}} ni de {{away_team}}, {usual[0]}",
                f"{never[1]} in any of the last {{home_n}} matches of {{home_team}} or of {{away_team}}, {usual[1]}")
    where = count_words.in_matches(*((away, home) if home[0] == 0 else (home, away)), few=few)  # «solo … en 2 de los de uno y en ninguno de los del otro», in this order
    return f"{'solo ' if few else ''}{what[0]} {where[0]}, {usual[0]}", f"{what[1]} {where[1]}, {usual[1]}"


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
        many = COUNT[more][i] if more < len(COUNT) else str(more)
        if rest and first:
            first += rest if more == len(rest) else [f"otros {many} titulares" if i == 0 else f"{many} other regular starters"]
        elif rest:
            told = (": " if more == len(rest) else ", entre ellos " if i == 0 else ", among them ") + joined(rest, i == 0)
            first = [(f"{many} titulares" if i == 0 else f"{many} regular starters") + told]
        out.append((", ni a " if i == 0 else ", and ").join(first))
    return f"{{team}} no tendrá a {out[0]}", f"{{team}} will be without {out[1]}"


_FIXED: Final[dict[str, Pair]] = {
    "chances_ahead": ("{team} crea ocasiones para {made} goles por partido y concede para {allowed}; {rival}, para {rival_made} y {rival_allowed}",
                      "{team} make chances worth {made} goals a match and allow {allowed}; {rival}, {rival_made} and {rival_allowed}"),
    "shots_ahead": ("{team} hace {made} tiros al arco por partido y recibe {allowed}; {rival}, {rival_made} y {rival_allowed}",
                    "{team} take {made} shots on target a match and face {allowed}; {rival}, {rival_made} and {rival_allowed}"),
    "settled": ("{team} ya no se juega nada en la tabla y {rival} sí", "{team} have nothing left to play for in the table and {rival} do"),
    "draw_enough": ("a {team} le basta con empatar", "a draw is enough for {team}"),
    "needs_win": ("a {team} solo le sirve ganar", "only a win will do for {team}"),
    "both_fear": ("los dos pelean por no descender", "both are fighting relegation"),
    "tie_ahead": ("{team} llega con ventaja de la ida ({goals_for}-{goals_against}) y no necesita ganar",
                  "{team} arrive ahead from the first leg ({goals_for}-{goals_against}) and do not need to win"),
}


def _behind(s: Signal, seed: int) -> Pair:
    es, en = count_words.goals_down(int(s.params["gap"]))
    return f"{{team}} llega a la vuelta {es} abajo y tiene que salir a buscarlo", f"{{team}} go into the second leg {en} down and have to go and get it"


def _one_out(s: Signal, seed: int) -> Pair:
    role = ROLES["keeper" if s.code == "keeper_out" else "scorer"]
    kind = KINDS.get(str(s.params.get("kind")))
    return (f"{{team}} no tendrá a su {role[0]}, {{player}}{'' if kind is None else f' ({kind[0]})'}",
            f"{{team}} will be without their {role[1]}, {{player}}{'' if kind is None else f' ({kind[1]})'}")


def _benched(s: Signal, seed: int) -> Pair:
    role = ROLES[str(s.params["mark"])]
    return f"{{player}}, {role[0]} de {{team}}, no sale desde el inicio", f"{{player}}, {{team}}'s {role[1]}, does not start"


_BY_CODE: Final[dict[str, Any]] = {
    "form_good": _form, "form_bad": _form, "ground_good": _ground, "ground_bad": _ground, "unbeaten": _run, "winless": _run, "similar_good": _similar,
    "similar_bad": _similar, "table_gap": _table, "met_won": _met, "met_goals": _met_goals, "goals_seen": _seen, "both_scored": _seen, "chances_total": _total,
    "shots_total": _total, "absent": _absent, "tie_behind": _behind, "keeper_out": _one_out, "scorer_out": _one_out,
    "not_starting": _benched}
CODES: Final = frozenset({*_BY_CODE, *_FIXED, *count_words.CLAUSES, "stands_out"})
"""Every code a sentence is written for: ``reasons`` writes no other (a test holds the two together)."""


def clause(s: Signal, seed: int = 0) -> Pair:
    """A fact in the two languages, to stand after a colon or a comma."""
    if s.code == "stands_out":
        es, en = _STANDS_OUT[(str(s.params["metric"]), str(s.params["end"]))]
        es, en = f"{{team}} {es}", f"{{team}} {en}"
    else:
        es, en = _BY_CODE[s.code](s, seed) if s.code in _BY_CODE else count_words.CLAUSES[s.code](s) if s.code in count_words.CLAUSES else _FIXED[s.code]
    ranks = {f"{k}_en": ordinal(s.params[k], False) for k in ("rank", "rival_rank", "first", "last") if s.params.get(k) is not None}
    return linked(es.format(**_read(s.code, s.params, True))), en.format(**(_read(s.code, s.params, False) | ranks))


_NOTES: Final[dict[str, Pair]] = {
    "rotation": ("{team} llega con {rested} de descanso, y con tan pocos repite {repeated_short} titulares en promedio en vez de {repeated_longer}",
                 "{team} come {rested} after their last match, and after so few they repeat {repeated_short} starters on average rather than {repeated_longer}"),
    "next_match": ("{team} vuelve a jugar {rested} después ({competition}) y puede rotar", "{team} play again {rested} later ({competition}) and may rotate"),
    "rest": ("{team} descansó {rested} y {rival}, {rival_rested}", "{team} had {rested} of rest and {rival} {rival_rested}"),
    "busy": ("es el {nth_es} partido de {team} en {days} días", "it is the {nth_en} match of {team} in {days} days"),
    "trip": ("{team} juega a {km} km de su estadio", "{team} play {km} km from their ground"),
    "ninety": ("solo cuentan los 90 minutos, sin el tiempo extra", "only the 90 minutes count, without extra time"),
    "houses_lower": ("las casas le dan menos que nosotros, un {houses_pct} %", "the houses give it less than we do, {houses_pct}%"),
    "drift": ("las casas lo daban al {opened_pct} % cuando abrieron y ahora al {houses_pct} %", "the houses had it at {opened_pct}% when they opened and at {houses_pct}% now"),
}


BEFORE_A_MATCH: Final = {2: "segundo", 3: "tercer", 4: "cuarto", 5: "quinto", 6: "sexto"}
"""«es el tercer partido de Benfica en 7 días»: before its noun «3.º» is not how it is written."""


def _days(x: Any, spanish: bool, *, figure: bool = False) -> str:
    """«un día», «tres días», «12 días», as the chronicle says them; ``figure``: with its figure, beside another that has no word («4 días y Farense, 7 días»)."""
    n = int(x)
    told = COUNT[n][0 if spanish else 1] if 0 < n < len(COUNT) and not (figure and n > 1) else str(n)
    return f"{told} {'día' if spanish else 'day'}{'' if n == 1 else 's'}"


def note(n: Note) -> Pair:
    """What a pick depends on or can go wrong with it."""
    p = n.params
    if n.code == "doubt":
        role = ROLES[str(p["mark"])]
        return f"{p['player']}, {role[0]} de {p['team']}, está en duda", f"{p['player']}, {p['team']}'s {role[1]}, is a doubt"
    if n.code == "few_houses":
        books = int(p["books"])
        return ("la cotiza una sola casa", "one house alone prices it") if books == 1 else (f"solo la cotizan {COUNT[books][0]} casas", f"only {COUNT[books][1]} houses price it")
    if n.code == "coach":
        return ((f"{p['team']} cambió de técnico", f"{p['team']} changed their coach") if p.get("firm") else
                (f"hay noticias de un cambio de técnico en {p['team']}", f"there is news of a change of coach at {p['team']}"))
    es, en = _NOTES[n.code]
    nth = p.get("nth")
    ranks = {} if nth is None else {"nth_es": BEFORE_A_MATCH.get(int(nth), ordinal(nth, True)), "nth_en": ordinal(nth, False)}
    figure = any(int(p[f"{who}days"]) >= len(COUNT) for who in ("", "rival_") if p.get(f"{who}days") is not None)
    rested = [{f"{who}rested": _days(p[f"{who}days"], spanish, figure=figure) for who in ("", "rival_") if p.get(f"{who}days") is not None} for spanish in (True, False)]
    return linked(es.format(**(_read(n.code, p, True) | rested[0] | ranks))), en.format(**(_read(n.code, p, False) | rested[1] | ranks))


# ── the idea and its market ────────────────────────────────────────────────────────────────────────────────────────────────────────────

def idea(i: Idea, home: str, away: str) -> Pair:
    """«Braga es superior», «partido con goles»: the goals as the chronicle's «Qué puede esperarse» names them, for whom «un partido abierto» is one of no clear winner."""
    team = home if i.side == "home" else away
    if i.apart:
        return count_words.idea(i, team)
    return {"superior": (f"{team} es superior", f"{team} are the better side"), "abierto": ("partido con goles", "a match with goals"),
            "cerrado": ("partido de pocos goles", "a low-scoring match")}[i.key]


def sought(i: Idea, home: str, away: str) -> Pair:
    """An idea that gave no pick, called as what was looked for and not as something said of the match (IA-651): under «No hay pick en este partido», Aston Villa -
    Liverpool of 30 Dec 2026 told «Aston Villa es superior» and, two lines down, «Liverpool es superior»."""
    team = home if i.side == "home" else away
    if i.apart:
        return count_words.sought(i, team)
    return {"superior": (f"que gane {team}", f"{team} to win"), "abierto": ("que haya goles", "goals"), "cerrado": ("que haya pocos goles", "few goals")}[i.key]


def favoured(team: str) -> Pair:
    """What an idea of a side is called when nothing told of it makes it the better one (IA-649): «el partido favorece a Kilmarnock»."""
    return linked(f"el partido favorece a {team}"), f"the match favours {team}"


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
    if (counted := count_words.market(p, home, away, num)) is not None:
        return counted
    if p.market == "BTTS":
        return ("marcan los dos equipos", "both teams to score") if p.selection == "Yes" else ("no marcan los dos equipos", "both teams not to score")
    raise ValueError(f"no words for {p.market} {p.selection} {p.line}")


def layers(of: Sequence[Layer]) -> Pair:
    return joined([LAYER_NAMES[x][0] for x in of], True), joined([LAYER_NAMES[x][1] for x in of], False)


# ── why there is no pick, and the life of one ──────────────────────────────────────────────────────────────────────────────────────────

CONDITIONS: Final[dict[str, Pair]] = {
    "hecho_confirmado": ("un hecho confirmado de este partido", "a confirmed fact of this match"), "partidos": ("ocho partidos de cada equipo", "eight matches of each side"),
    "del_mercado": ("razones de lo que mide ese mercado", "reasons of what that market measures"),
    "en_contra_escrito": ("algo en contra que se pueda decir", "something against it that can be told"),
    "valor": ("una cifra tres puntos sobre las casas y una cuota 2 % sobre lo justo", "a figure three points over the houses and a price 2% over fair")}
_WHY_NOT: Final[dict[str, Pair]] = {
    "amistoso": ("Es un amistoso, y de los amistosos no damos picks.", "It is a friendly, and we give no picks of friendlies."),
    "sin_estadistica": ("De los partidos de esta liga no tenemos tiros ni ocasiones, y sin esos datos no hay pick.",
                        "We do not have the shots or the chances of this league's matches, and without them there is no pick."),
    "sin_buscar": ("Todavía falta información para leer el partido.", "There is not enough information yet to read the match."),
    "sin_razones": ("No hay dos razones de distinto tipo a favor.", "There are not two reasons of different kinds for it."),
    "en_contra": ("Hay tanto en contra como a favor.", "There is as much against it as for it."),
    "razones_ajenas": ("Las razones no hablan de lo que mide ese mercado.", "The reasons do not speak of what that market measures."),
    "sin_cifra": ("La página no tiene una cifra calibrada para esto.", "The page has no calibrated figure for it."),
    "cifra_en_contra": ("La lectura lo dice y nuestra cifra no: {pct}.", "The reading says so and our figure does not: {pct}."),
    "contra_cronica": ("«Qué puede esperarse» de este partido se inclina por lo contrario.", "“What to expect” of this match leans the other way."),
    "sin_cuota": ("Ninguna casa lo cotiza ahora.", "No house prices it now."),
    "pocas_casas": ("Lo cotizan menos de tres casas.", "Fewer than three houses price it."),
    "cuota_vieja": ("La cuota no se ha actualizado hace horas.", "The price has not been updated for hours."),
    "cuota_atipica": ("Una casa paga muy por encima de las demás: parece un error suyo.", "One house pays far more than the others: it looks like a mistake of theirs."),
    "cuota_baja": ("Paga {odds}, menos de {lowest}: no sale como pick suelto.", "It pays {odds}, under {lowest}: it is no pick by itself."),
    "precio_corto": ("Lectura clara, sin pick: la mejor cuota es {odds} y lo justo es {least}.", "A clear reading, no pick: the best price is {odds} and the fair one {least}."),
    "cifra_atrasada": ("Las casas le bajaron {fall} puntos desde que se hizo nuestra cifra, y un pick no sale con una cifra atrasada.",
                       "The houses have come down {fall} points on it since our figure was made, and no pick is given with a figure that is behind."),
    "condiciones": ("De {priority} a {highest} pedimos más, y le falta {unmet}.", "From {priority} to {highest} we ask for more, and it lacks {unmet}."),
    "en_estudio": ("Paga más de {highest}: queda en estudio.", "It pays over {highest}: it is kept to be studied."),
    "en_duda": ("Depende de que juegue {waits}: espera a la alineación oficial.", "It depends on {waits} playing: it waits for the official line-ups."),
    "otra_idea": ("Otra idea de este partido tiene más respaldo.", "Another idea of this match has more behind it.")}
_NO_PAGE: Final[Pair] = ("La lectura lo dice y nuestra cifra no.", "The reading says so and our figure does not.")
_OF_THE_RIVAL: Final[Pair] = ("Las razones son los problemas del rival, y ninguna es de lo que este equipo hace bien.",
                              "The reasons are what is wrong with the rival, and none is what this side does well.")


def why_not(row: Mapping[str, Any]) -> Pair:
    """Why an idea gave no pick, from its row of a kept reading (``store.as_row``)."""
    price, code = row.get("price") or {}, str(row["why_not"])
    page = price.get("page")
    out = []
    for i, spanish in ((0, True), (1, False)):
        said = {"odds": odds(price["odds"], spanish) if price.get("odds") else "", "least": odds(least_odds(page), spanish) if page else "",
                "pct": pct(int(fx.half_up(page * 100)), spanish) if page else "", "lowest": odds(cat.LOWEST, spanish), "priority": odds(cat.PRIORITY_TO, spanish),
                "fall": average(100 * float(price.get("behind") or 0), spanish, 1),
                "highest": odds(cat.HIGHEST, spanish), "unmet": joined([CONDITIONS[c][i] for c in row.get("unmet") or ()], spanish),
                "waits": joined([str(n) for n in row.get("waits_for") or ()], spanish)}
        text = (_NO_PAGE if code == "cifra_en_contra" and not page else _OF_THE_RIVAL if code == "razones_ajenas" and str(row.get("idea") or "").startswith("superior")
                else _WHY_NOT[code])[i]
        out.append(text.format(**said))
    return out[0], out[1]


_BECAUSE: Final[dict[str, Pair]] = {
    "en_contra": ("ya hay tanto en contra como a favor", "there is now as much against it as for it"),
    "sin_razones": ("ya no quedan dos razones de distinto tipo", "two reasons of different kinds are no longer there"),
    "cifra_en_contra": ("nuestra cifra ya no lo respalda", "our figure no longer backs it"),
    "sin_cifra": ("la página ya no da una cifra de esto", "the page no longer gives a figure for it")}
_BY: Final[dict[str, Pair]] = {"alineacion": ("con la alineación oficial", "with the official line-ups"), "noticia": ("tras una novedad sobre quién juega", "after news of who plays"),
                               "dato": ("con los datos nuevos", "with the new data"), "cuota": ("por su cuota", "for its price"), "pase": ("", "")}


_HOW: Final[dict[str, tuple[Pair, Pair]]] = {
    "out": (("no juega", "no juegan"), ("is out", "are out")), "bench": (("no sale desde el inicio", "no salen desde el inicio"), ("does not start", "do not start")),
    "doubt": (("está en duda", "están en duda"), ("is a doubt", "are doubts")), "starts": (("es titular", "son titulares"), ("starts", "start")),
    "back": (("ya no figura entre las bajas", "ya no figuran entre las bajas"), ("is no longer listed as missing", "are no longer listed as missing"))}
LINEUPS_TO_COME: Final[Pair] = ("Falta la alineación oficial: cuando salga, lo volvemos a mirar.", "The official line-ups are still to come: when they are out we look at it again.")
LINEUPS_IN: Final[Pair] = ("Las alineaciones oficiales ya están y la idea se mantiene.", "The official line-ups are out and the idea stands.")
LINEUPS_NEVER: Final[Pair] = ("El partido empezó antes de que pudiéramos mirarlo con la alineación oficial.", "The match started before we could look at it with the official line-ups.")


def who_is_new(new: Sequence[Mapping[str, Any]]) -> Pair | None:
    """«Lucas Prado (Costa Verde) no juega y Mario Soto (Puerto Azul) es titular»: what a look found of who plays that the last one did not know; None when it was nothing."""
    groups: dict[str, list[tuple[str, str]]] = {}
    for x in new:
        groups.setdefault(str(x["how"]), []).append((str(x["player"]), str(x["team"])))

    def named(of: Sequence[tuple[str, str]], spanish: bool) -> str:  # the side is said once when all are of the same one
        teams = {t for _, t in of}
        return f"{joined([n for n, _ in of], spanish)} ({teams.pop()})" if len(teams) == 1 else joined([f"{n} ({t})" for n, t in of], spanish)

    told = [tuple(f"{named(of, i == 0)} {_HOW[how][i][len(of) > 1]}" for i in (0, 1)) for how, of in groups.items()]
    return (joined([t[0] for t in told], True), joined([t[1] for t in told], False)) if told else None


def step(event: str, moved_by: str, reason: str | None, *, price: Any, least: Any, lineups: bool, new: Sequence[Mapping[str, Any]] = ()) -> Pair:
    """A step of a pick's life, as a reader is told it. ``new``: who it found that plays or does not, which the look before did not know."""
    by, who = _BY[moved_by], who_is_new(new) or ("", "")
    after = (f": {who[0]}", f": {who[1]}") if who[0] else ("", "")
    if event == "publicado":
        return ("Publicado con la alineación oficial.", "Given with the official line-ups.") if lineups else \
            ("Publicado, a la espera de la alineación oficial.", "Given, waiting for the official line-ups.")
    if event == "cambiado":
        return f"Cambiado por otro pick de este partido {by[0]}{after[0]}.", f"Changed for another pick of this match {by[1]}{after[1]}."
    if event == "confirmado":
        return (f"Confirmado: vuelve a pagar lo justo, {odds(price, True)}.", f"Confirmed: it pays what is fair again, {odds(price, False)}.") if moved_by == "cuota" and price is not None \
            else (f"Confirmado {by[0]}{after[0]}.", f"Confirmed {by[1]}{after[1]}.")
    if reason in _BECAUSE:
        said = tuple(f"{who[i]}; {_BECAUSE[reason][i]}" if who[i] else _BECAUSE[reason][i] for i in (0, 1))
        return f"Retirado {by[0]}: {said[0]}.", f"Withdrawn {by[1]}: {said[1]}."
    if price is None or least is None:  # nobody prices it, or the page has no figure for it any more
        return "Retirado: la cuota ya no paga lo justo.", "Withdrawn: the price no longer pays what is fair."
    return (f"Retirado: la cuota bajó a {odds(price, True)} y lo justo es {odds(least, True)}.",
            f"Withdrawn: the price fell to {odds(price, False)} and the fair one is {odds(least, False)}.")
