"""The «why» of a pick (IA-270, second audit C-01, C-02 and C-18): the sentence of its card (``why-short-v3``) and the whole
justification of its match (``why-full-v1``, IA-541). Pure, over the explanation as it is kept.

Here and not in ``fbi.chronicle`` so that the API (the cards of Picks and Inicio) and the explanations (the pick's and each leg of a parlay's)
read ONE function without the API importing the chronicle package (``tests/unit/test_architecture.py``).

IA-541 (the owner's fourth axis, «redacción más humana, futbolística y atractiva», and his decision of 23-dic-2026: «quiero que los pics
lleven una justificación larga de 4 a 6 frases… mostrarle todos los puntos buenos al usuario de por qué se seleccionó ese pic. Y las
tarjetas… muestran una frase corta de por qué el pic, la que dé más valor… selecciona el pic y que lo dirige al partido para mostrar la
justificación completa con sus argumentos»). Three things change, and nothing of what is chosen:

* the words (``why-short-v3``): a fact is told as an analyst tells it - «Su rival, Morton, ha perdido 12 de sus 18 partidos esta temporada,
  por encima de lo habitual en su liga (40 de cada 100)» where it read «El rival, Morton, perdió 12 de sus 18 partidos esta temporada,
  más que la media de su liga (40 de cada 100)»; a count of all is said as all («ha perdido sus 6 partidos»); what happened in a
  team's matches, as Spanish tells it («en 3 de los 15 partidos de Napoli hubo más de 3,5 goles»);
* the card: ONE sentence, the argument of most weight. What weighs against the pick is told where the whole justification is - its
  match - and the card keeps the mark that there is something (``against``);
* the justification (``full_of``), in the form the match's page draws (UX-431: ``PickWhy.full``): the card's sentence first; every other
  fact in its favour the explanation keeps, leaning on it; what the selection needs, in plain words; and, as what can go wrong, the
  contrary fact of most weight - or that no datum goes against it - and the caution, with the smallest sample. Four to six sentences.

Never the price, the market or the distance to it (C-01), never a reason that was not kept when the selection was chosen: the
justification reads the same explanation the card does. ``argument_size`` and what makes a why ``None`` do not change, so the pick of the
day by its argument (``fbi.picks.argued``) chooses what it chose.
"""

from __future__ import annotations

import re as _re
from collections.abc import Mapping
from typing import Any, Final

SIN_RESPALDO: Final = "sin_respaldo"
"""The verdict of an explanation nothing backs (``fbi.chronicle.pick_explanation.SIN_RESPALDO``, the same word)."""

WHY_VERSION: Final = "why-short-v3"
"""v2 (IA-277, second audit C-01): each fact is written for a reader from its own figures - whose it is (the chosen side or the rival), what,
how often, and against the average of its league - instead of the bare «Sturm Graz II perdió 5 de 7» that read as a defeat counted in
favour. A row kept before v2 (no figures) keeps its own sentence, unless it carries a code no reader reads. v3 (IA-541): the same fact in
the words of the owner's examples."""
FULL_VERSION: Final = "why-full-v1"
SIDES: Final = ("for", "against")
"""What each sentence of the justification is for the page that draws it (``fbi.api.contracts.product.PickArgument.side``): it speaks
for the pick - the first leads, the others follow in one paragraph - or it says what can go wrong, apart."""
MAX_FAVOUR: Final = 3
"""Facts in favour a justification tells - as many as an explanation keeps (``fbi.chronicle.pick_explanation.MAX_FACTS``)."""
SMALL_SAMPLE: Final = 10
"""A fact that rests on fewer matches than this is told with its sample in the caution (rule 21.9: no pattern from a small sample)."""


SUBJECT: Final[dict[str | None, tuple[str, str]]] = {
    "chosen": ("{team}", "{team}"),
    "rival": ("su rival, {team},", "the opponent, {team},"),
    None: ("{team}", "{team}"),
}
"""Whose the fact is. The card names the selection («victoria de Ayr Utd»), so its side is told by its name and the other as its rival."""
NONE_OF: Final[dict[str, tuple[str, str]]] = {
    "win": ("no ha ganado ninguno de sus {n} partidos", "has won none of its {n} matches"),
    "draw": ("no ha empatado ninguno de sus {n} partidos", "has drawn none of its {n} matches"),
    "loss": ("no ha perdido ninguno de sus {n} partidos", "has lost none of its {n} matches"),
    "scores": ("no ha marcado en ninguno de sus {n} partidos", "has scored in none of its {n} matches"),
    "btts": ("no ha visto marcar a los dos equipos en ninguno de sus {n} partidos", "has seen both teams score in none of its {n} matches"),
    "over": ("no ha visto más de {line} goles en ninguno de sus {n} partidos", "has seen over {line} goals in none of its {n} matches"),
}
"""IA-286: a count of none, said as a reader says it."""
ALL_OF: Final[dict[str, tuple[str, str]]] = {
    "win": ("ha ganado sus {n} partidos", "has won all {n} of its matches"),
    "draw": ("ha empatado sus {n} partidos", "has drawn all {n} of its matches"),
    "loss": ("ha perdido sus {n} partidos", "has lost all {n} of its matches"),
    "scores": ("ha marcado en sus {n} partidos", "has scored in all {n} of its matches"),
    "clean_sheet": ("ha dejado su arco en cero en sus {n} partidos", "has kept a clean sheet in all {n} of its matches"),
    "btts": ("ha visto marcar a los dos equipos en sus {n} partidos", "has seen both teams score in all {n} of its matches"),
    "over": ("ha visto más de {line} goles en sus {n} partidos", "has seen over {line} goals in all {n} of its matches"),
}
"""IA-541: a count of all, said as all: «ha perdido sus 6 partidos fuera de casa», never «perdió 6 de sus 6»."""
ALL_FROM: Final = 2
VERB: Final[dict[str, tuple[str, str]]] = {
    "win": ("ha ganado {hits} de sus {n} partidos", "has won {hits} of its {n} matches"),
    "draw": ("ha empatado {hits} de sus {n} partidos", "has drawn {hits} of its {n} matches"),
    "loss": ("ha perdido {hits} de sus {n} partidos", "has lost {hits} of its {n} matches"),
    "scores": ("ha marcado en {hits} de sus {n} partidos", "has scored in {hits} of its {n} matches"),
    "scores_first": ("ha marcado primero en {hits} de sus {n} partidos", "has scored first in {hits} of its {n} matches"),
    "clean_sheet": ("ha dejado su arco en cero en {hits} de sus {n} partidos", "has kept a clean sheet in {hits} of its {n} matches"),
    "btts": ("ha visto marcar a los dos equipos en {hits} de sus {n} partidos", "has seen both teams score in {hits} of its {n} matches"),
    "over": ("ha visto más de {line} goles en {hits} de sus {n} partidos", "has seen over {line} goals in {hits} of its {n} matches"),
    "ht_over": ("ha visto más de {line} goles en la primera parte en {hits} de sus {n} partidos",
                "has seen over {line} first-half goals in {hits} of its {n} matches"),
    "corners_over": ("ha visto más de {line} córners en {hits} de sus {n} partidos", "has seen over {line} corners in {hits} of its {n} matches"),
    "cards_over": ("ha visto más de {line} tarjetas en {hits} de sus {n} partidos", "has seen over {line} cards in {hits} of its {n} matches"),
}
PERIOD: Final[dict[tuple[str, str], tuple[str, str]]] = {
    ("season", "all"): (" esta temporada", " this season"), ("season", "home"): (" en casa esta temporada", " at home this season"),
    ("season", "away"): (" fuera de casa esta temporada", " away this season"),
}
RECENT: Final[dict[str, tuple[tuple[str, str], tuple[str, str]]]] = {
    "all": ((" más recientes", ""), (" most recent", "")),
    "home": ((" más recientes en casa", ""), (" most recent", " at home")),
    "away": ((" más recientes fuera de casa", ""), (" most recent", " away")),
}
"""What goes after and before the word of the matches when the count is of the latest ones: «sus 5 partidos más recientes en casa»,
"its 5 most recent matches at home"."""
LEAGUE: Final[dict[str, tuple[str, str]]] = {
    "mas_que_la_liga": (", por encima de lo habitual en su liga ({pct} de cada 100)", ", above what is usual in its league ({pct} in 100)"),
    "menos_que_la_liga": (", por debajo de lo habitual en su liga ({pct} de cada 100)", ", below what is usual in its league ({pct} in 100)"),
}
MATCH_WHAT: Final[dict[str, str]] = {
    "btts": "marcaron los dos equipos", "over": "hubo más de {line} goles", "ht_over": "hubo más de {line} goles en la primera parte",
    "corners_over": "hubo más de {line} córners", "cards_over": "hubo más de {line} tarjetas",
}
"""IA-541: what happened in a match, as Spanish tells it - «en 3 de los 15 partidos de Napoli esta temporada hubo más de 3,5 goles», the
words of «mercados a mirar» - and not what a team «vio». The fact is of a team's matches, never of one side of the selection."""
MATCH_COUNT: Final = ("En ninguno de los {n} partidos", "En los {n} partidos", "En {hits} de los {n} partidos")
MATCH_RECENT: Final[dict[str, str]] = {"all": " más recientes", "home": " más recientes en casa", "away": " más recientes fuera de casa"}
CODES: Final = _re.compile(r"\b[WDLGEP]{4,}\b|\b[A-Z_]{3,}:[\w.]+|\bP:|\bE:\d|[{}]")
"""What no reader reads: a run of result letters («PEEEEE», «WDLWW»), a reference or a code of the system, a placeholder."""


def _verb_key(key: str) -> str | None:
    if key in VERB:
        return key
    for prefix in ("ht_over", "corners_over", "cards_over"):
        if key.startswith(prefix + "_"):
            return prefix
    return "over" if key.startswith("over_") else None


def _num(value: Any, lang: str) -> str:
    text = f"{float(value):g}"
    return text.replace(".", ",") if lang == "es" else text


def sentence(params: Mapping[str, Any], lang: str) -> str | None:
    """A statistical fact as a reader's sentence, from its own figures; None when a figure is missing (never guessed). Pure."""
    k = 0 if lang == "es" else 1
    verb = _verb_key(str(params.get("key") or ""))
    team, hits, n = params.get("team"), params.get("hits"), params.get("n")
    if verb is None or not team or not isinstance(hits, int) or not isinstance(n, int) or n <= 0:
        return None
    line = params.get("line")
    if "{line}" in VERB[verb][k] and line is None:
        return None
    subject = params.get("subject") if params.get("subject") in ("chosen", "rival") else None
    who = SUBJECT[subject][k].format(team=team)
    said = "" if line is None else _num(line, lang)
    scope, context = str(params.get("scope") or "season"), str(params.get("context") or "all")
    league = ""
    pct, direction = params.get("league_pct"), params.get("direction")
    if isinstance(pct, (int, float)) and not isinstance(pct, bool) and direction in LEAGUE:
        league = LEAGUE[str(direction)][k].format(pct=_num(round(float(pct)), lang))
    if k == 0 and verb in MATCH_WHAT:
        count = MATCH_COUNT[0 if hits == 0 else 1 if hits == n >= ALL_FROM else 2].format(hits=hits, n=n)
        when = PERIOD.get((scope, context), PERIOD[("season", "all")])[0] if scope == "season" else ""
        recent = "" if scope == "season" else MATCH_RECENT.get(context, MATCH_RECENT["all"])
        return f"{count}{recent} de {team}{when} {MATCH_WHAT[verb].format(line=said)}{league}."
    # IA-286: «no ha empatado ninguno de sus 9 partidos», never «empató 0 de sus 9»; IA-541: «ha perdido sus 6 partidos», never «6 de sus 6»
    template = NONE_OF.get(verb) if hits == 0 else ALL_OF.get(verb) if hits == n >= ALL_FROM else None
    what = (template or VERB[verb])[k].format(hits=hits, n=n, line=said)
    if scope == "season":
        when = PERIOD.get((scope, context), PERIOD[("season", "all")])[k]
    else:
        word = " partidos" if k == 0 else " matches"
        before, after = RECENT.get(context, RECENT["all"])[k]
        what = what.replace(word, f"{word}{before}" if k == 0 else f"{before}{word}{after}")
        when = ""
    text = f"{who} {what}{when}{league}."
    return text[0].upper() + text[1:]


def _text(statement: Mapping[str, Any], lang: str) -> str | None:
    raw = statement.get("params")
    params: Mapping[str, Any] = raw if isinstance(raw, Mapping) else {}
    built = sentence(params, lang) if params.get("key") else None
    text = built or str(statement.get(lang) or "")
    return None if not text or CODES.search(text) else text


_COMMON_START: Final = _re.compile(r"Su rival,|The opponent,|El equipo elegido|El rival|The chosen side|En \d+ de los |En ninguno de los "
                                   r"|En los \d+ partidos")
"""How a sentence starts when its first word is no name (a row kept before v3 says «El equipo elegido», «El rival»): lowered after a
colon or a connector («En contra: su rival, Morton, …», «A su favor: en 3 de los 15 partidos…»). A name is never lowered («The New
Saints», «El Gouna», «En Avant Guingamp»)."""


def _lower_first(text: str) -> str:
    return text[0].lower() + text[1:] if _COMMON_START.match(text) else text


def _again(statement: Mapping[str, Any], lang: str, named: set[str]) -> str:
    """A statement's sentence where its team was already told as the rival: by its name alone («Además, Morton ha empatado…»)."""
    raw = statement.get("params")
    params: Mapping[str, Any] = raw if isinstance(raw, Mapping) else {}
    if params.get("key") and params.get("subject") == "rival" and params.get("team") in named:
        return sentence({**params, "subject": None}, lang) or str(_text(statement, lang))
    return str(_text(statement, lang))


def _parts(explanation: Mapping[str, Any]) -> tuple[list[Mapping[str, Any]], list[Mapping[str, Any]]]:
    """(the statements in favour, the contrary ones) of a kept explanation, as they are kept."""
    parts = {str(p.get("code")): p for p in explanation.get("parts") or [] if isinstance(p, Mapping)}
    favour = [s for s in (parts.get("fundamento") or {}).get("statements") or [] if s.get("code") == "hecho_a_favor"]
    against = [s for s in (parts.get("en_contra") or {}).get("statements") or [] if s.get("code") == "hecho_en_contra"]
    return favour, against


def why_short_of(explanation: Mapping[str, Any]) -> dict[str, Any] | None:
    """The pick's «why» for its card, ONE sentence per language: the strongest football fact in its favour (the first of ``fundamento``,
    with its sample), written for a reader (``sentence``). ``against`` says whether the plan holds a contrary fact a reader can be told:
    IA-541, it is told where the whole justification is (``full_of``), not on the card. Never the price, the market or the distance to
    it: a difference with the market is not a reason. ``None`` when nothing backs the selection (``sin_respaldo``) or nothing in its
    favour can be told without a code: there is no why, and without a why there is no pick (C-18). Reads the explanation as stored, so
    an old row and a new one go through the same code: one source for Picks, Inicio and every leg of a parlay."""
    favour, against = _parts(explanation)
    first = next((s for s in favour if _text(s, "es") and _text(s, "en")), None)
    if first is None:
        return None
    es, en = str(_text(first, "es")), str(_text(first, "en"))
    contrary = any(_text(s, "es") and _text(s, "en") and _text(s, "es") != es for s in against)
    return {"version": WHY_VERSION, "es": es, "en": en, "facts": [str(f) for f in first.get("facts") or []], "against": contrary}


def argument_size(explanation: Mapping[str, Any]) -> tuple[int, bool]:
    """(the football facts in favour a reader can be told, whether a contrary fact can be told) of a kept explanation - the statements
    ``why_short_of`` chooses from, counted. IA-477: the pick of the day by its argument orders by it (``fbi.picks.argued``). Pure."""
    favour, against = _parts(explanation)
    told = {str(_text(s, "es")) for s in favour if _text(s, "es") and _text(s, "en")}
    return len(told), any(_text(s, "es") and _text(s, "en") and str(_text(s, "es")) not in told for s in against)


# ── IA-541: the justification of the match ─────────────────────────────────────────────────────

_SIDE: Final = {("1X2", "Home"): "home", ("1X2", "Away"): "away", ("DC", "1X"): "home", ("DC", "X2"): "away", ("AH", "Home"): "home",
                ("AH", "Away"): "away"}
"""The side a selection backs (``fbi.picks.news_link``, the same table)."""
_WINS: Final = ("La selección pide que {team} gane el partido: el empate no le sirve.",
                "The selection needs {team} to win the match: a draw is not enough.")
_NOT_LOSE: Final = ("La selección pide que {team} no pierda: le vale ganar o empatar.",
                    "The selection needs {team} not to lose: a win or a draw will do.")
NEEDS: Final[dict[tuple[str, str], tuple[str, str]]] = {
    ("1X2", "Home"): _WINS, ("1X2", "Away"): _WINS,
    ("1X2", "Draw"): ("La selección pide que el partido termine en empate, con el marcador que sea.",
                      "The selection needs the match to end in a draw, whatever the score."),
    ("DC", "1X"): _NOT_LOSE, ("DC", "X2"): _NOT_LOSE,
    ("DC", "12"): ("La selección pide que el partido tenga ganador: le vale la victoria de cualquiera de los dos, no el empate.",
                   "The selection needs the match to have a winner: either side's win will do, a draw will not."),
    ("BTTS", "Yes"): ("La selección pide que marquen los dos equipos, gane quien gane.",
                      "The selection needs both teams to score, whoever wins."),
    ("BTTS", "No"): ("La selección pide que al menos uno de los dos equipos se quede sin marcar.",
                     "The selection needs at least one of the two teams not to score."),
}
"""What a selection needs, in plain words: what has to happen, what the line admits and what it does not depend on."""
NEEDS_GOALS: Final[dict[tuple[str, str], tuple[str, str]]] = {
    ("Over", "one"): ("La selección pide al menos un gol en el partido, lo marque quien lo marque.",
                      "The selection needs at least one goal in the match, whoever scores it."),
    ("Over", "many"): ("La selección pide {k} goles o más en el partido, los marque quien los marque.",
                       "The selection needs {k} goals or more in the match, whoever scores them."),
    ("Over", "line"): ("La selección pide más de {line} goles en el partido, los marque quien los marque.",
                       "The selection needs over {line} goals in the match, whoever scores them."),
    ("Under", "none"): ("La selección pide que el partido termine sin goles.", "The selection needs the match to end without a goal."),
    ("Under", "one"): ("La selección pide que el partido termine con un gol como mucho.",
                       "The selection needs the match to end with one goal at most."),
    ("Under", "many"): ("La selección pide que el partido termine con {k} goles como mucho.",
                        "The selection needs the match to end with {k} goals at most."),
    ("Under", "line"): ("La selección pide menos de {line} goles en el partido.", "The selection needs under {line} goals in the match."),
}
"""A total: a half line is told as the goals it asks for (over 2.5 is three or more); so is a line of quarters, with what happens on the one total just
short of it (``GOALS_WITH``); any other, as the line it is."""
GOALS_WITH: Final = (("sin goles", "con uno", "con {n}"), ("with none", "with one", "with {n}"))
"""IA-588 (UX, 24-dic-2026: «menos de 1 goles» asks a reader to know how a whole line settles): «La selección pide que el partido termine sin goles; con uno,
queda sin efecto.»; under 2.25, «... con un gol como mucho; con dos, sale a medias.»"""
NEEDS_HANDICAP: Final[dict[float, tuple[str, str]]] = {-0.5: _WINS, 0.5: _NOT_LOSE}
"""The two Asian lines that are a result of the match: giving half a goal is winning it, receiving half a goal is not losing it."""
_COUNT: Final = ({1: "uno", 2: "dos", 3: "tres", 4: "cuatro", 5: "cinco"}, {1: "one", 2: "two", 3: "three", 4: "four", 5: "five"})
HANDICAP_FULL: Final = (
    ("gane por {n} goles o más", "to win by {n} goals or more"),  # it has to win by two or more
    ("gane", "to win"),
    ("no pierda", "not to lose"),
    ("no pierda por más de {goals}", "not to lose by more than {goals}"),  # it may lose, by so many at most
)
HANDICAP_EDGE: Final = (("si gana por {n}", "if it wins by {n}"), ("si empatan", "if they draw"), ("si pierde por {n}", "if it loses by {n}"))
HANDICAP_HALF: Final = {"half_win": ("sale a medias", "it comes in by half"), "push": ("queda sin efecto", "it is void"),
                        "half_loss": ("se pierde la mitad", "half of it is lost")}
HANDICAP_SAID: Final = (("La selección pide que {team} {full}.", "The selection needs {team} {full}."),
                        ("La selección pide que {team} {full}; {edge}, {half}.", "The selection needs {team} {full}; {edge}, {half}."))
"""IA-542: an Asian handicap on the selection's side, by its line (that side's own: ``fbi.picks.settlement``), for ANY line of quarters:
what the side has to do for the selection to come in whole (``handicap_rule``) and, on the one result just short of that, whether it
comes in by half, is void or loses half - «La selección pide que X no pierda por más de un gol; si pierde por dos, sale a medias»."""
NEEDS_HANDICAP_OTHER: Final = ("La selección es {team} con un hándicap asiático de {signed} goles.",
                               "The selection is {team} on an Asian handicap of {signed} goals.")
ALSO: Final = (("Además, {said}", "Besides, {said}"), ("A eso se suma que {said}", "On top of that, {said}"))
"""How the facts in favour after the first open: they lean on the one that leads (the card's sentence, as it is)."""
AGAINST: Final = ("En contra pesa que {said}", "Against it: {said}")
NO_AGAINST: Final = ("Entre los datos de los dos equipos, ninguno va en contra de la selección.",
                     "Among the data of the two teams, none goes against the selection.")
CAUTION: Final = ("Con prudencia: son partidos ya jugados, que acompañan la selección pero no deciden este.",
                  "With caution: these are matches already played; they go with the selection but do not decide this one.")
CAUTION_SMALL: Final = (
    "Con prudencia: el dato con menos partidos se apoya en solo {n}, y lo ya jugado no decide este partido.",
    "With caution: the datum with the fewest matches rests on only {n}, and what has been played does not decide this match.")


def handicap_rule(line: float) -> tuple[int, str | None] | None:
    """How an Asian handicap of ``line`` (the selected side's) settles, by that side's margin in the match (its goals less the other's):
    (the margin from which the selection wins whole, what happens on the margin right below it - ``half_win``, ``push``, ``half_loss`` or
    None when that margin already loses whole). None for a line that is not of quarters. The side's margin plus the line decides: half a
    goal or more wins, a quarter wins half, level is void, a quarter under loses half. Pure."""
    quarters = line * 4
    if quarters != int(quarters):
        return None
    whole = -int((quarters - 2) // 4)  # the smallest margin m with m + line >= 0.5
    short = (whole - 1) + line
    return whole, {0.25: "half_win", 0.0: "push", -0.25: "half_loss"}.get(short)


def _count(n: int, lang: int) -> str:
    return _COUNT[lang].get(n, str(n))


def _handicap(line: float, team: str) -> tuple[str, str] | None:
    """What an Asian handicap of ``line`` on ``team`` needs, in Spanish and in English (``handicap_rule``), or None for a line that is
    not of quarters."""
    if line in NEEDS_HANDICAP:
        es, en = NEEDS_HANDICAP[line]
        return es.format(team=team), en.format(team=team)
    rule = handicap_rule(line)
    if rule is None:
        return None
    whole, short = rule
    out = []
    for k in (0, 1):
        if whole >= 2:
            full = HANDICAP_FULL[0][k].format(n=_count(whole, k))
        elif whole == 1:
            full = HANDICAP_FULL[1][k]
        elif whole == 0:
            full = HANDICAP_FULL[2][k]
        else:
            goals = (("un gol", "one goal")[k] if whole == -1 else f"{_count(-whole, k)} {('goles', 'goals')[k]}")
            full = HANDICAP_FULL[3][k].format(goals=goals)
        if short is None:
            out.append(HANDICAP_SAID[0][k].format(team=team, full=full))
            continue
        margin = whole - 1
        edge = HANDICAP_EDGE[0 if margin > 0 else 1 if margin == 0 else 2][k].format(n=_count(abs(margin), k))
        out.append(HANDICAP_SAID[1][k].format(team=team, full=full, edge=edge, half=HANDICAP_HALF[short][k]))
    return out[0], out[1]


def needs(market_key: str, selection: str, line: float, home: str, away: str) -> tuple[str, str] | None:
    """What the selection needs, in Spanish and in English, or None for a market this module has no words for. Pure."""
    team = {"home": home, "away": away}.get(_SIDE.get((market_key, selection), ""), "")
    line = float(line)
    if market_key == "OU" and selection in ("Over", "Under"):
        rule = handicap_rule(-line if selection == "Over" else line)  # a total is the margin of the goals over the line, or of the line over the goals
        k = 0 if rule is None else rule[0] if selection == "Over" else -rule[0]
        if rule is None or k < (1 if selection == "Over" else 0):
            es, en = NEEDS_GOALS[(selection, "line")]
            return es.format(line=_num(line, "es")), en.format(line=_num(line, "en"))
        case = "none" if k == 0 else "one" if k == 1 else "many"
        es, en = (text.format(k=k) for text in NEEDS_GOALS[(selection, case)])
        if rule[1] is None:
            return es, en
        short = k - 1 if selection == "Over" else k + 1
        edge_es, edge_en = (f"; {GOALS_WITH[i][min(short, 2)].format(n=_count(short, i))}, {HANDICAP_HALF[rule[1]][i]}." for i in (0, 1))
        return es[:-1] + edge_es, en[:-1] + edge_en
    if market_key == "AH" and team:
        said = _handicap(line, team)
        if said is not None:
            return said
        signed = {lang: ("+" if line > 0 else "") + _num(line, lang) for lang in ("es", "en")}
        return (NEEDS_HANDICAP_OTHER[0].format(team=team, signed=signed["es"]), NEEDS_HANDICAP_OTHER[1].format(team=team, signed=signed["en"]))
    found = NEEDS.get((market_key, selection))
    if found is None or ("{team}" in found[0] and not team):
        return None
    return found[0].format(team=team), found[1].format(team=team)


def _sample(statement: Mapping[str, Any]) -> int | None:
    raw = statement.get("params")
    params: Mapping[str, Any] = raw if isinstance(raw, Mapping) else {}
    value = params.get("sample", params.get("n"))
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else None


def full_of(explanation: Mapping[str, Any], *, market_key: str, selection: str, line: float, home: str,
            away: str) -> list[dict[str, Any]] | None:
    """IA-541: the whole justification of a pick, for its match - four to six sentences ``{es, en, refs, side}`` in the order they are
    read. For the pick (``side: for``): the card's sentence, as it is; every other fact in its favour the explanation keeps, at most
    ``MAX_FAVOUR`` in all and in the order they were kept, each leaning on the first (a rival already told as such goes by its
    name: «Además, Morton ha empatado…»); and what the selection needs (``needs``). What
    can go wrong (``side: against``): the contrary fact of most weight, or that no datum of the two teams goes against it; and the
    caution, with the smallest sample of what was told when it is under ``SMALL_SAMPLE``. ``None`` exactly when there is no short
    why: nothing backs the selection, or nothing can be told without a code. Reads only the explanation as stored - never the price,
    never a reason that was not kept when the selection was chosen. Pure."""
    favour, against = _parts(explanation)
    told: list[Mapping[str, Any]] = []
    for s in favour:
        if _text(s, "es") and _text(s, "en") and all(_text(s, "es") != _text(t, "es") for t in told):
            told.append(s)
    told = told[:MAX_FAVOUR]
    if not told:
        return None
    said = {str(_text(s, "es")) for s in told}
    contrary = next((s for s in against if _text(s, "es") and _text(s, "en") and str(_text(s, "es")) not in said), None)
    out: list[dict[str, Any]] = []

    def add(side: str, es: str, en: str, refs: list[str]) -> None:
        out.append({"es": es, "en": en, "refs": refs, "side": side})

    named: set[str] = set()
    for i, s in enumerate(told):
        es, en = _again(s, "es", named), _again(s, "en", named)
        if i:
            es, en = ALSO[i - 1][0].format(said=_lower_first(es)), ALSO[i - 1][1].format(said=_lower_first(en))
        add("for", es, en, [str(f) for f in s.get("facts") or []])
        raw = s.get("params")
        params: Mapping[str, Any] = raw if isinstance(raw, Mapping) else {}
        if params.get("subject") == "rival" and params.get("team"):
            named.add(str(params["team"]))
    need = needs(market_key, selection, line, home, away)
    if need is not None:
        add("for", need[0], need[1], [])
    if contrary is not None:
        add("against", AGAINST[0].format(said=_lower_first(_again(contrary, "es", named))),
            AGAINST[1].format(said=_lower_first(_again(contrary, "en", named))), [str(f) for f in contrary.get("facts") or []])
    else:
        add("against", NO_AGAINST[0], NO_AGAINST[1], [])
    samples = [n for n in (_sample(s) for s in (*told, *([contrary] if contrary is not None else []))) if n is not None]
    smallest = min(samples) if samples else None
    if smallest is not None and smallest < SMALL_SAMPLE:
        add("against", CAUTION_SMALL[0].format(n=smallest), CAUTION_SMALL[1].format(n=smallest), [])
    else:
        add("against", CAUTION[0], CAUTION[1], [])
    return out


__all__ = ["CODES", "FULL_VERSION", "MAX_FAVOUR", "SIDES", "SIN_RESPALDO", "SMALL_SAMPLE", "WHY_VERSION", "argument_size", "full_of",
           "handicap_rule", "needs", "sentence", "why_short_of"]
