"""The QUICK READING of a match: four lines written by a TEMPLATE from the plan of six questions (plan RP-7.2, findings H33 and H34;
``quick-reading-v1``).

The approved audit asks for a narrative in two levels. This is the short one: four lines, in Spanish and in English, with no language model -
no free text exists here, so there is nothing to verify sentence by sentence, and it costs nothing. It is written ONLY from a
``content-plan-v2`` (``fbi.chronicle.plan_v2``): the template chooses no fact and computes no figure, it words what the plan already holds.

    seleccion      the selection in plain language with its frequency: «6 de cada 10», never a percentage and never the model's raw number -
                   a figure the plan does not let be stated is not stated, and the line says there is none yet
    a_favor        the statistical facts the plan observes in favour (at most ``MAX_FACTS``), each with its sample - «13 de 18 partidos» - and
                   what its league does («en su liga pasa en 45 de cada 100»): a streak always carries its reference
    en_contra      the plan's contrary fact of most weight, whenever there is one, and what is left of the frequency of the selection
    informacion    what the reading stands on: the market's reference (how many houses, the fair odds; «insufficient» with fewer than three
                   or with no fair odds; an old one says it is old, and one whose age nobody knows says so),
                   whether the web was searched for the match - when it was not, THIS LINE SAYS SO -, whether the line-ups are confirmed, and
                   the conclusion by its template: the state of the decision (none: an informative reading, which recommends nothing) and the
                   level of evidence

A line with nothing to say says so with its own sentence: it is never filled. What each plays for and who is missing are not here: the
plan's «por qué importa» needs a text that weaves it, which is the full analysis (RP-7.3); and a rumour never reaches this level (the plan's
``quick``).

``check`` is the control of the reading against its plan, by code: the four lines in their order; every fact a line names is a fact of the
plan; every number of the text is a number of the facts it names (the frequency rounded by the written rule, a sample, a league's reference,
a line, the houses, the fair odds); no percentage sign; none of the forbidden words of certainty and betting (the verifier's own list,
``fbi.narrative.job.FORBIDDEN``).

Pure: the same plan gives the same four lines.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Final

from fbi.chronicle import plan_v2
from fbi.narrative.job import FORBIDDEN, fold

VERSION: Final = "quick-reading-v1"
LANGS: Final = ("es", "en")
LINES: Final = ("seleccion", "a_favor", "en_contra", "informacion")
MAX_FACTS: Final = 2
"""Facts a line tells at most: the two of most weight the plan observes."""
SURE_ABOVE: Final = 0.95
RARE_BELOW: Final = 0.05
"""Outside these a frequency in tenths would read as «always» or «never»: it is said as «more than 9» or «fewer than 1» in 10."""

ES, EN = 0, 1

SELECTION: Final[Mapping[tuple[str, str], tuple[str, str]]] = {
    ("1X2", "Home"): ("victoria de {home}", "{home} win"),
    ("1X2", "Draw"): ("empate", "draw"),
    ("1X2", "Away"): ("victoria de {away}", "{away} win"),
    ("OU", "Over"): ("más de {line} goles en el partido", "over {line} goals in the match"),
    ("OU", "Under"): ("menos de {line} goles en el partido", "under {line} goals in the match"),
    ("BTTS", "Yes"): ("marcan los dos equipos", "both teams score"),
    ("BTTS", "No"): ("al menos uno de los dos equipos no marca", "at least one of the teams does not score"),
    # IA-286: the markets the plan now relates a trend to have their words too
    ("DC", "1X"): ("{home} gana o empata", "{home} win or draw"),
    ("DC", "X2"): ("{away} gana o empata", "{away} win or draw"),
    ("DC", "12"): ("gana uno de los dos: no hay empate", "either side wins: no draw"),
    ("AH", "Home"): ("{home} con hándicap asiático {signed}", "{home} on an Asian handicap of {signed}"),
    ("AH", "Away"): ("{away} con hándicap asiático {signed}", "{away} on an Asian handicap of {signed}"),
}
"""The selection in plain language. One the table does not know is named by its codes: it is never guessed."""

TREND: Final[Mapping[str, tuple[str, str]]] = {
    "win": ("{team} ganó {hits} de {n} partidos", "{team} won {hits} of {n} matches"),
    "draw": ("{team} empató {hits} de {n} partidos", "{team} drew {hits} of {n} matches"),
    "loss": ("{team} perdió {hits} de {n} partidos", "{team} lost {hits} of {n} matches"),
    "over_1_5": ("en {hits} de {n} partidos de {team} hubo más de {line} goles", "{hits} of {n} matches of {team} had over {line} goals"),
    "over_2_5": ("en {hits} de {n} partidos de {team} hubo más de {line} goles", "{hits} of {n} matches of {team} had over {line} goals"),
    "over_3_5": ("en {hits} de {n} partidos de {team} hubo más de {line} goles", "{hits} of {n} matches of {team} had over {line} goals"),
    "btts": ("en {hits} de {n} partidos de {team} marcaron los dos equipos", "both teams scored in {hits} of {n} matches of {team}"),
    "scores": ("{team} marcó en {hits} de {n} partidos", "{team} scored in {hits} of {n} matches"),
    "scores_first": ("{team} marcó primero en {hits} de {n} partidos", "{team} scored first in {hits} of {n} matches"),
    "clean_sheet": ("{team} no recibió goles en {hits} de {n} partidos", "{team} conceded no goal in {hits} of {n} matches"),
    "ht_over_0_5": ("en {hits} de {n} partidos de {team} hubo más de {line} goles en la primera parte",
                    "{hits} of {n} matches of {team} had over {line} first-half goals"),
    "ht_over_1_5": ("en {hits} de {n} partidos de {team} hubo más de {line} goles en la primera parte",
                    "{hits} of {n} matches of {team} had over {line} first-half goals"),
    "corners_over_8_5": ("en {hits} de {n} partidos de {team} hubo más de {line} córneres", "{hits} of {n} matches of {team} had over {line} corners"),
    "corners_over_9_5": ("en {hits} de {n} partidos de {team} hubo más de {line} córneres", "{hits} of {n} matches of {team} had over {line} corners"),
    "corners_over_10_5": ("en {hits} de {n} partidos de {team} hubo más de {line} córneres", "{hits} of {n} matches of {team} had over {line} corners"),
    "cards_over_3_5": ("en {hits} de {n} partidos de {team} hubo más de {line} tarjetas", "{hits} of {n} matches of {team} had over {line} cards"),
    "cards_over_4_5": ("en {hits} de {n} partidos de {team} hubo más de {line} tarjetas", "{hits} of {n} matches of {team} had over {line} cards"),
}
"""A trend of a team as a sentence, with its sample. Every trend the documents count has one (a test holds the two lists equal)."""

PERIOD: Final[Mapping[tuple[str, str], tuple[str, str]]] = {
    ("season", "all"): (" esta temporada", " this season"),
    ("season", "home"): (" en casa esta temporada", " at home this season"),
    ("season", "away"): (" fuera de casa esta temporada", " away this season"),
}
RECENT: Final[Mapping[str, tuple[str, str]]] = {"all": (", los más recientes", ", its latest"),
                                                "home": (", los más recientes en casa", ", its latest at home"),
                                                "away": (", los más recientes fuera", ", its latest away")}
"""The period of a fact's document, as it follows the sample. A window of the last matches is said as such; its size is the sample the
sentence already gives («3 de 5 partidos, los más recientes»)."""
LEAGUE: Final = ("en su liga pasa en {pct} de cada 100", "in its league it happens in {pct} of 100")

LEVEL: Final[Mapping[str, tuple[str, str]]] = {"alta": ("alto", "high"), "media": ("medio", "medium"), "baja": ("bajo", "low")}
CONCLUSION: Final[Mapping[str, tuple[str, str]]] = {
    "informativo": ("Lectura informativa con respaldo {level}: no es una recomendación.",
                    "An informative reading with {level} support: it is not a recommendation."),
    "recomendada": ("El motor de decisión la aprueba; respaldo {level}.", "The decision engine approves it; {level} support."),
    "cautela": ("El motor de decisión pide cautela; respaldo {level}.", "The decision engine asks for caution; {level} support."),
    "en_estudio": ("El motor de decisión la mantiene en estudio; respaldo {level}.", "The decision engine keeps it under study; {level} support."),
    "rechazada": ("El motor de decisión la rechaza; respaldo {level}.", "The decision engine rejects it; {level} support."),
    "abstencion": ("El motor de decisión se abstiene; respaldo {level}.", "The decision engine abstains; {level} support."),
}
"""The conclusion by the state of the decision, with the level of evidence. A state the plan cannot give has no sentence (a test)."""
DESCRIPTIVE: Final = ("Lectura descriptiva: no habla de ninguna selección.", "A descriptive reading: it is about no selection.")

COVERAGE: Final[Mapping[str, tuple[str, str]]] = {
    plan_v2.COVERED: ("con búsqueda de noticias", "the news was searched"),
    plan_v2.NOT_COVERED: ("sin búsqueda de noticias para este partido", "no news search was made for this match"),
    plan_v2.NO_RECORD: ("no consta si se buscaron noticias para este partido", "there is no record of a news search for this match"),
}
LINEUPS: Final = ("alineaciones sin confirmar", "line-ups not confirmed")
OLD_PRICE: Final = (", de hace más de tres horas", ", more than three hours old")
UNDATED_PRICE: Final = (", de antigüedad desconocida", ", of unknown age")
"""A reference whose age nobody knows is not called fresh, and it is not called old either: it says what is not known."""


@dataclass(frozen=True, slots=True)
class Line:
    code: str
    text: str
    facts: tuple[str, ...] = ()
    """What the line states: ids of the plan's items, ``F:<reading>`` for the figure and ``P:consenso_vigente`` for the price."""

    def as_json(self) -> dict[str, Any]:
        return {"code": self.code, "text": self.text, "facts": list(self.facts)}


@dataclass(frozen=True, slots=True)
class Reading:
    fixture_id: int
    lang: str
    lines: tuple[Line, ...]
    plan_hash: str
    version: str = VERSION

    @property
    def text(self) -> str:
        return "\n".join(line.text for line in self.lines)

    def line(self, code: str) -> Line:
        return next(x for x in self.lines if x.code == code)

    def as_json(self) -> dict[str, Any]:
        return {"version": self.version, "fixture_id": self.fixture_id, "lang": self.lang, "plan_hash": self.plan_hash,
                "lines": [x.as_json() for x in self.lines]}


# ── the numbers, as they are written ────────────────────────────────────────────────────────────────────────

def number(value: float, lang: str) -> str:
    """A line or an odds as its language writes it: 2,5 in Spanish, 2.5 in English; a whole number without decimals."""
    text = f"{value:g}"
    return text.replace(".", ",") if lang == "es" else text


def tenths(p: float) -> int:
    """A probability as «N de cada 10», rounded half up and held between 1 and 9 (the ends are worded apart)."""
    return min(9, max(1, int((Decimal(str(p)) * 10).quantize(Decimal(1), rounding=ROUND_HALF_UP))))


def frequency(p: float, lang: str, *, complement: bool = False) -> str:
    """How often, in tenths. ``complement``: how often NOT - what is left of the frequency as it was stated, so that the two lines of a
    reading always add up to ten."""
    high, low = p >= SURE_ABOVE, p < RARE_BELOW
    if complement:
        high, low = low, high
    if high:
        return "más de 9 de cada 10" if lang == "es" else "more than 9 in 10"
    if low:
        return "menos de 1 de cada 10" if lang == "es" else "fewer than 1 in 10"
    n = 10 - tenths(p) if complement else tenths(p)
    if lang == "es":
        return "una de cada 10" if n == 1 else f"unas {n} de cada 10"
    return f"about {n} in 10"


# ── the sentences ───────────────────────────────────────────────────────────────────────────────────────────

def _lang(lang: str) -> int:
    if lang not in LANGS:
        raise ValueError(f"lang must be one of {LANGS}, not {lang!r}")
    return LANGS.index(lang)


def selection_text(plan: plan_v2.Plan, lang: str) -> str:
    """The plan's focus in plain language."""
    focus = plan.focus
    if focus is None:
        raise ValueError("the plan has no focus")
    template = SELECTION.get((focus.market, focus.selection))
    if template is None:
        return f"{focus.market} {focus.selection} {number(focus.line, lang)}"
    signed = ("+" if focus.line > 0 else "") + number(focus.line, lang)
    return template[_lang(lang)].format(home=plan.home, away=plan.away, line=number(focus.line, lang), signed=signed)


def fact_text(item: plan_v2.Item, lang: str) -> str:
    """A statistical fact as a sentence: who, how often of how many, when, and what its league does."""
    p = item.params
    template = TREND.get(str(p.get("key")))
    if item.kind != "stat.trend" or template is None:
        raise ValueError(f"no sentence for {item.kind} {p.get('key')!r}")
    k = _lang(lang)
    line = p.get("line")
    said = template[k].format(team=p["team"], hits=p["hits"], n=p["n"], line="" if line is None else number(float(line), lang))
    scope, context = str(p.get("scope")), str(p.get("context"))
    period = PERIOD.get((scope, context)) or RECENT.get(context) or RECENT["all"]
    return f"{said}{period[k]} ({LEAGUE[k].format(pct=p['league_pct'])})"


def _first(plan: plan_v2.Plan, lang: str) -> Line:
    k = _lang(lang)
    focus = plan.focus
    if focus is None:
        return Line(LINES[0], (f"Lectura de {plan.home} - {plan.away}: describe el partido, sin selección.",
                               f"Reading of {plan.home} v {plan.away}: it describes the match, with no selection.")[k])
    name = selection_text(plan, lang)
    if not focus.stated or focus.p is None:
        return Line(LINES[0], (f"Selección: {name}. Todavía no hay una cifra que se pueda dar.",
                               f"Selection: {name}. There is no figure that can be given yet.")[k])
    often = frequency(focus.p, lang)
    return Line(LINES[0], (f"Selección: {name}. La estimamos en {often} ocasiones.",
                           f"Selection: {name}. We estimate it happens {often} times.")[k], (f"F:{focus.reading_id}",))


def _favour(plan: plan_v2.Plan, lang: str) -> Line:
    k = _lang(lang)
    answer = plan.answer(plan_v2.QUESTIONS[0])
    told = plan.quick(plan_v2.QUESTIONS[0])[:MAX_FACTS]
    with_focus = plan.focus is not None
    if told:
        head = ("A favor", "In favour")[k] if with_focus else ("Lo que más se aparta de su liga", "What departs most from its league")[k]
        return Line(LINES[1], f"{head}: " + "; ".join(fact_text(i, lang) for i in told) + ".", tuple(i.id for i in told))
    if answer.abstention == plan_v2.NO_STATISTICS:
        return Line(LINES[1], ("No hay estadísticas de estos equipos todavía.", "There are no statistics of these teams yet.")[k])
    if answer.abstention == plan_v2.NO_FAVOUR:
        return Line(LINES[1], ("A favor: ninguna tendencia de los dos equipos respalda esta selección.",
                               "In favour: no trend of the two teams backs this selection.")[k])
    return Line(LINES[1], ("Ninguna tendencia de los dos equipos se aparta de lo habitual en su liga.",
                           "No trend of the two teams departs from what is usual in its league.")[k])


def _against(plan: plan_v2.Plan, lang: str) -> Line:
    k = _lang(lang)
    focus = plan.focus
    if focus is None:
        return Line(LINES[2], ("Sin selección no hay nada que poner en contra.", "With no selection there is nothing to set against it.")[k])
    answer = plan.answer(plan_v2.QUESTIONS[3])
    by = plan.by_id()
    contrary = by.get(str(answer.block.get("contrary")))
    left = ""
    cited: tuple[str, ...] = ()
    if "complement" in answer.block and focus.p is not None:
        often = frequency(focus.p, lang, complement=True)
        left = (f" No se cumple en {often} ocasiones.", f" It does not happen {often} times.")[k]
        cited = (f"F:{focus.reading_id}",)
    if contrary is not None:
        return Line(LINES[2], ("En contra: ", "Against: ")[k] + fact_text(contrary, lang) + "." + left, (contrary.id, *cited))
    if plan.answer(plan_v2.QUESTIONS[0]).abstention == plan_v2.NO_STATISTICS:
        return Line(LINES[2], ("En contra: no hay estadísticas de estos equipos con las que contrastar la selección.",
                               "Against: there are no statistics of these teams to set against the selection.")[k] + left, cited)
    return Line(LINES[2], ("En contra: ninguna tendencia de los dos equipos va en contra de la selección.",
                           "Against: no trend of the two teams goes against the selection.")[k] + left, cited)


def _price(plan: plan_v2.Plan, lang: str) -> tuple[str, tuple[str, ...]]:
    k = _lang(lang)
    answer = plan.answer(plan_v2.QUESTIONS[4])
    block = answer.block
    if "consensus" not in block:
        return ("sin precio de mercado para esta selección", "no market price for this selection")[k], ()
    books = int(block["books"])
    if answer.abstention == plan_v2.NO_REFERENCE:
        if books >= plan_v2.MIN_BOOKS:  # enough houses and still no fair odds: it is not said to be for the houses
            return ("sin referencia de mercado suficiente", "no sufficient market reference")[k], ("P:consenso_vigente",)
        es = f"solo {books} casa da precio" if books == 1 else f"solo {books} casas dan precio"
        en = f"only {books} bookmaker prices it" if books == 1 else f"only {books} bookmakers price it"
        return (f"{es}: sin referencia de mercado suficiente", f"{en}: no sufficient market reference")[k], ("P:consenso_vigente",)
    age = block.get("age_minutes")
    old = UNDATED_PRICE[k] if age is None else OLD_PRICE[k] if int(age) > plan_v2.MAX_PRICE_AGE_MINUTES else ""
    fair = number(float(block["fair_odds"]), lang)
    return ((f"referencia de precio de {books} casas (cuota justa {fair}{old})",
             f"price reference of {books} bookmakers (fair odds {fair}{old})")[k], ("P:consenso_vigente",))


def _information(plan: plan_v2.Plan, lang: str) -> Line:
    k = _lang(lang)
    parts: list[str] = []
    cited: list[str] = []
    if plan.focus is not None:
        said, ids = _price(plan, lang)
        parts.append(said)
        cited += ids
    parts.append(COVERAGE[plan.coverage][k])
    unknown = [i for i in plan.quick(plan_v2.QUESTIONS[3]) if i.kind == "unknown.lineups"]
    if unknown:
        parts.append(LINEUPS[k])
        cited.append(unknown[0].id)
    block = plan.answer(plan_v2.QUESTIONS[5]).block
    if plan.focus is None:
        closing = DESCRIPTIVE[k]
    else:
        closing = CONCLUSION[str(block["state"])][k].format(level=LEVEL[str(block["level"])][k])
    head = ("Información", "Information")[k]
    return Line(LINES[3], f"{head}: " + "; ".join(parts) + ". " + closing, tuple(cited))


def write(plan: plan_v2.Plan, lang: str) -> Reading:
    """The four lines of a match's quick reading in one language. Pure."""
    _lang(lang)
    return Reading(plan.fixture_id, lang, (_first(plan, lang), _favour(plan, lang), _against(plan, lang), _information(plan, lang)), plan.hash)


def both(plan: plan_v2.Plan) -> dict[str, Reading]:
    """The reading in the two languages: the same lines, the same facts."""
    return {lang: write(plan, lang) for lang in LANGS}


# ── the control of a reading against its plan ───────────────────────────────────────────────────────────────

NUMBER: Final = re.compile(r"(?<![\w.,])\d+(?:[.,]\d+)?")
"""A number as a reading writes it (2,5 or 2.5; 13; 100). A digit inside a name («Schalke 04», «1. FC Köln») is found too: names are
taken out before the numbers are read."""


def _without(text: str, names: Sequence[str]) -> str:
    """The text without the names of the match: a name is never read as a number or as a word of the template («Schalke 04»)."""
    for name in sorted({n for n in names if n}, key=len, reverse=True):
        text = text.replace(name, " ")
    return text


def _numbers(text: str) -> list[str]:
    return [m.group(0).replace(",", ".") for m in NUMBER.finditer(text)]


def _allowed(plan: plan_v2.Plan, line: Line) -> set[str]:
    """The numbers a line may write: the ones of the facts it names."""
    by = plan.by_id()
    out: set[str] = set()
    for fid in line.facts:
        item = by.get(fid)
        if item is not None and item.kind == "stat.trend":
            p = item.params
            out |= {f"{p['hits']}", f"{p['n']}", f"{p['league_pct']}", "100"}
            if p.get("line") is not None:
                out.add(f"{float(p['line']):g}")
        elif fid.startswith("F:") and plan.focus is not None and plan.focus.p is not None:
            out |= {"10", "9", "1", f"{tenths(plan.focus.p)}", f"{10 - tenths(plan.focus.p)}"}
        elif fid == "P:consenso_vigente":
            block = plan.answer(plan_v2.QUESTIONS[4]).block
            out.add(f"{int(block['books'])}")
            if "fair_odds" in block:
                out.add(f"{float(block['fair_odds']):g}")
    if line.code == LINES[0] and plan.focus is not None:
        out.add(f"{float(plan.focus.line):g}")
    return out


def check(reading: Reading, plan: plan_v2.Plan) -> list[str]:
    """What is wrong with a reading against its plan; empty when nothing is. Pure."""
    problems: list[str] = []
    if reading.lang not in LANGS:
        return [f"language {reading.lang!r}"]
    if tuple(x.code for x in reading.lines) != LINES:
        problems.append("the four lines in their order")
    if reading.plan_hash != plan.hash:
        problems.append("another plan")
    known = set(plan.by_id()) | {c["id"] for c in plan.answer(plan_v2.QUESTIONS[2]).block.get("citations", [])}
    names = [plan.home, plan.away, plan.competition, *(str(i.params.get("team") or "") for i in plan.items)]
    for line in reading.lines:
        unknown = [f for f in line.facts if f not in known]
        if unknown:
            problems.append(f"{line.code}: a fact the plan does not hold ({', '.join(unknown)})")
        if "%" in line.text:
            problems.append(f"{line.code}: a percentage sign")
        said = _without(line.text, names)
        m = FORBIDDEN[reading.lang].search(fold(said))
        if m is not None:
            problems.append(f"{line.code}: forbidden word {m.group(0)!r}")
        allowed = _allowed(plan, line)
        loose = [n for n in _numbers(said) if f"{float(n):g}" not in allowed]
        if loose:
            problems.append(f"{line.code}: a number no fact gives ({', '.join(loose)})")
    return problems


__all__ = ["CONCLUSION", "COVERAGE", "DESCRIPTIVE", "LANGS", "LEAGUE", "LEVEL", "LINES", "LINEUPS", "MAX_FACTS", "OLD_PRICE", "PERIOD", "RARE_BELOW", "RECENT", "SELECTION", "SURE_ABOVE", "TREND", "UNDATED_PRICE", "VERSION",
           "Line", "Reading", "both", "check", "fact_text", "frequency", "number", "selection_text", "tenths", "write"]
