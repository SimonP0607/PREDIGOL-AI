"""IA-590 (the owner's review of 26-dic-2026, «que no se te salte nada»: «Mercados a mirar» only told the goals; and his request of the same day, «todo tiene
que ir entrelazado, tanto el análisis del mercado, la crónica, las noticias y el pick»): THE CORNERS, THE CARDS, THE SHOTS AND THE FIRST HALF in the
chronicle, written by the code in the two paragraphs that already argue the goals.

``counts_seen``     in the markets to watch: the counts in which the last matches of the two sides point the same way (``story.count_facts``), at most
                    two of them - in how many of each side's ten, how many a match on average, what is usual in their competition, and what the matches
                    whose sides came like that went on to be (``fbi.api.services.count_patterns``). When they agree in none, one sentence that says so
                    with what the last matches of each side brought.
``counts_expected`` in what may be expected: PrediGol's own calibrated figure of the corners, the cards and a goal before half-time - the very number the
                    page puts beside those prices (``fbi.api.services.count_outlook``) - said at the line it holds six times in ten or more.

The first counts what has happened and is no forecast; the second is one and says so in its paragraph's last sentence. No price, no pick, no word of
advice. Pure: facts and figures in, sentences out."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any, Final

from fbi.ai import count_form
from fbi.api.services import count_patterns
from fbi.api.services import story as story_service
from fbi.api.services.story import Fact

Pair = tuple[str, str]
"""A sentence in Spanish and in English."""

NAMES: Final[dict[str, Pair]] = {"corners": ("córners", "corners"), "cards": ("tarjetas", "cards"), "shots": ("tiros", "shots"),
                                 "goals_1h": ("goles del primer tiempo", "first-half goals")}
_LEAD: Final[dict[tuple[str, str], tuple[Pair, Pair]]] = {
    ("corners", "many"): (("Los córners también son un argumento", "Corners are an argument too"),
                          ("Donde sí coinciden es en los córners", "Where the two do agree is on corners")),
    ("corners", "few"): (("También coinciden en llegar con pocos córners", "They also agree in coming with few corners"),
                         ("Donde sí coinciden es en los pocos córners", "Where the two do agree is on few corners")),
    ("cards", "many"): (("Las tarjetas también son un argumento", "Cards are an argument too"),
                        ("Donde sí coinciden es en las tarjetas", "Where the two do agree is on cards")),
    ("cards", "few"): (("También coinciden en llegar con pocas tarjetas", "They also agree in coming with few cards"),
                       ("Donde sí coinciden es en las pocas tarjetas", "Where the two do agree is on few cards")),
    ("shots", "many"): (("Los tiros también son un argumento", "Shots are an argument too"),
                        ("Donde sí coinciden es en los tiros", "Where the two do agree is on shots")),
    ("shots", "few"): (("También coinciden en llegar con pocos tiros", "They also agree in coming with few shots"),
                       ("Donde sí coinciden es en los pocos tiros", "Where the two do agree is on few shots")),
    ("goals_1h", "many"): (("Sus primeros tiempos también suelen traer goles", "Their first halves tend to bring goals as well"),
                           ("Donde sí coinciden es en los primeros tiempos con goles", "Where the two do agree is on first halves with goals")),
    ("goals_1h", "few"): (("También coinciden en primeros tiempos cortos de goles", "They also agree on first halves short of goals"),
                          ("Donde sí coinciden es en primeros tiempos cortos de goles", "Where the two do agree is on first halves short of goals")),
}
"""How the sentence of a count opens, by the way the two sides point: beside another market in which they agree, and as the first one."""
WHERE: Final[Pair] = ("en su competición", "in their competition")
_FIRST_HALF: Final[dict[tuple[float, str], Pair]] = {
    (0.5, "many"): ("hubo gol antes del descanso", "there was a goal before half-time"),
    (0.5, "few"): ("no hubo gol antes del descanso", "there was no goal before half-time"),
    (1.5, "many"): ("hubo dos goles o más antes del descanso", "there were two goals or more before half-time"),
    (1.5, "few"): ("hubo un gol o ninguno antes del descanso", "there was one goal or none before half-time"),
}
_ABOVE: Final[tuple[tuple[int, Pair], ...]] = ((25, ("muy por encima de lo habitual", "well above what is usual")),
                                               (0, ("por encima de lo habitual", "above what is usual")))
_WENT: Final[dict[bool, Pair]] = {
    True: ("Cuando dos equipos llegaron así, volvió a pasar en {x} de cada 100 partidos ({n} desde {month} de {year}), por {y} en general{worth}.",
           "When two sides came like that, it happened again in {x} of every 100 matches ({n} since {month} {year}), against {y} overall{worth}."),
    False: ("En partidos así volvió a pasar en {x} de cada 100 ({n} desde {month} de {year}), por {y} en general.",
            "In such matches it happened again in {x} of every 100 ({n} since {month} {year}), against {y} overall."),
}
"""What the matches whose two sides came like that went on to be, by whether the paragraph tells it for the first time (then with what it is worth)."""
_WORTH: Final[tuple[tuple[int, Pair], ...]] = (
    (10, (": el antecedente pesa, aunque no decide el partido", ": the precedent carries weight, though it settles nothing")),
    (4, (": el antecedente acompaña, pero no decide el partido", ": the precedent leans that way, but it settles nothing")),
    (1, (": la diferencia es pequeña", ": the difference is small")),
    (-100, (": el recuento, por sí solo, no inclina nada", ": the count alone tips nothing")))
_APART: Final[tuple[Pair, ...]] = (
    ("En {counts} no hay un patrón común: los últimos {n} partidos{only} de {home} dejaron de media {mine}, y los de {away}, {other}.",
     "On {counts} there is no common pattern: the last {n} matches{only} of {home} brought {mine} on average, and those of {away}, {other}."),
    ("Los últimos {n} partidos{only} de {home} dejaron de media {mine}, y los de {away}, {other}: {none}.",
     "The last {n} matches{only} of {home} brought {mine} on average, and those of {away}, {other}: {none}."),
)
"""Two sides that agree in none of the counts: which were looked at, and what the last matches of each brought in the first of them. By the match, for
two matches in three say it."""
_NONE: Final[tuple[Pair, Pair]] = (("ahí no hay un patrón común", "there is no common pattern there"),
                                   ("ni ahí ni en {rest} hay un patrón común", "neither there nor on {rest} is there a common pattern"))
"""That there is none, after the figures: in those counts, and in the others that were looked at."""
_EXPECTS: Final[tuple[Pair, ...]] = (("También espera {what}.", "It also expects {what}."), ("En otros mercados, espera {what}.", "In other markets, it expects {what}."),
                                     ("Espera, además, {what}.", "It expects, besides, {what}."))
_BROUGHT: Final[dict[str, Pair]] = {**NAMES, "goals_1h": ("goles antes del descanso", "goals before half-time")}
"""A count after its figure: «1,3 goles antes del descanso»."""
_ONLY: Final[tuple[Pair, Pair]] = ((" con ese dato", " with that figure"), (" con esos datos", " with those figures"))
"""Which matches the ten are when one of a side's last had to be left out for want of the count, by whether one count is told or several."""
_BESIDE: Final[dict[bool, Pair]] = {True: (", como apuntan sus últimos partidos", ", as their last matches point to"),
                                    False: (", aunque sus últimos partidos apuntan a lo contrario", ", though their last matches point the other way")}
"""What PrediGol expects of a count beside what the last matches of the two sides have been, by whether both go the same way."""
_MONTHS: Final = (("enero", "January"), ("febrero", "February"), ("marzo", "March"), ("abril", "April"), ("mayo", "May"), ("junio", "June"),
                  ("julio", "July"), ("agosto", "August"), ("septiembre", "September"), ("octubre", "October"), ("noviembre", "November"),
                  ("diciembre", "December"))


def _number(x: float, lang: int, places: int = 1) -> str:
    text = f"{x:.{places}f}"
    return text.replace(".", ",") if lang == 0 else text


def _listed(words: Sequence[str], lang: int) -> str:
    last = ("y", "and")[lang]
    return words[0] if len(words) == 1 else f"{', '.join(words[:-1])} {last} {words[-1]}"


def in_last(n: int, of: int, lang: int, *, last: bool = True) -> str:
    """In how many of a side's last matches, after «en» / "in": «8 de los últimos 10», and at the two ends «ninguno de los últimos 10» and «los últimos 10»
    (IA-637: «en 10 de los últimos 10» and «en 0 de los últimos 10» are what a table says). ``last``: False once the paragraph has said which ones they are:
    «9 de los 10», «los 10»."""
    these = (f"los últimos {of}" if last else f"los {of}") if lang == 0 else f"the last {of}" if last else f"the {of}"
    if lang == 0:
        return these if n == of else f"{'ninguno' if n == 0 else n} de {these}"
    return f"{'all' if n == of else 'none' if n == 0 else n} of {these}"


def _what(count: str, way: str, line: float, lang: int) -> str | None:
    """What happened in a match, in the count's own terms - and of two sides at the low end, in those of its other side."""
    if count == "goals_1h":
        said = _FIRST_HALF.get((line, way))
        return None if said is None else said[lang]
    more = (("más", "menos"), ("over", "under"))[lang][way == "few"]
    return f"hubo {more} de {_number(line, 0)}" if lang == 0 else f"there were {more} {_number(line, 1)}"


def seen_sentences(f: Fact, *, on: date, agreed: bool, went: bool, where: Pair = WHERE) -> list[Pair] | None:
    """The sentences of one count in which the two sides point the same way, or None when its fact is not one they can be written from. ``agreed``: the
    paragraph has already told a market in which they do; ``went``: and what followed in one; ``where``: where the usual is counted."""
    p = f.params
    count, way, line, usual = str(p.get("count")), str(p.get("way")), p.get("line"), p.get("usual")
    home, away, hn, an = (p.get(k) for k in ("home", "away", "home_n", "away_n"))
    if (count, way) not in _LEAD or not isinstance(line, float) or not isinstance(usual, int) or not all(isinstance(x, int) for x in (home, away, hn, an)):
        return None
    assert isinstance(home, int) and isinstance(away, int) and isinstance(hn, int) and isinstance(an, int)
    if hn != count_form.N or an != count_form.N or not p.get("home_team") or not p.get("away_team"):
        return None
    high = way == "many"
    h, a, u = (home, away, usual) if high else (hn - home, an - away, 100 - usual)
    opening = _LEAD[(count, way)][0 if agreed else 1]
    said: list[Pair] = []
    first: list[str] = []
    for lang in (0, 1):
        what = _what(count, way, line, lang)
        if what is None:
            return None
        means = ""
        totals = (p.get("home_total"), p.get("away_total"))
        if count != "goals_1h" and all(isinstance(x, int) for x in totals):
            each = [_number(float(x) / count_form.N, lang) for x in totals if isinstance(x, int)]
            means = f" ({each[0]} y {each[1]} por partido)" if lang == 0 else f" ({each[0]} and {each[1]} a match)"
        reading = next(words for least, words in _ABOVE if min(h, a) * 10 - u >= least)[lang]
        only = "" if p.get("last") is True else _ONLY[0][lang]
        first.append(
            f"{opening[0]}: {what} en {in_last(h, hn, 0)} partidos{only} de {p['home_team']} y en {in_last(a, an, 0)} de {p['away_team']}{means}, "
            f"{reading} {where[0]} ({u} de cada 100)." if lang == 0 else
            f"{opening[1]}: {what} in {in_last(h, hn, 1)} matches{only} of {p['home_team']} and in {in_last(a, an, 1)} of {p['away_team']}{means}, "
            f"{reading} {where[1]} ({u} of every 100).")
    said.append((first[0], first[1]))
    told = count_patterns.told(count, way, on=on)
    if told is not None:
        worth = next(words for least, words in _WORTH if told.of_100 - told.usual_of_100 >= least)
        month = _MONTHS[told.since.month - 1]
        thousands = f"{told.matches:,}"
        es, en = (_WENT[not went][lang].format(x=told.of_100, y=told.usual_of_100, month=month[lang], year=told.since.year, worth=worth[lang],
                                               n=thousands.replace(",", ".") if lang == 0 else thousands) for lang in (0, 1))
        said.append((es, en))
    return said


def apart_sentence(f: Fact, *, seed: int = 0) -> Pair | None:
    """The sentence of two sides that agree in none of the counts, or None when its fact is not one it can be written from. ``seed``: the match."""
    p = f.params
    looked = [c for c in p.get("counts") or [] if c in NAMES]
    totals, n = p.get("totals"), p.get("n")
    home, away = p.get("home_team"), p.get("away_team")
    if not looked or not isinstance(totals, dict) or n != count_form.N or not home or not away:
        return None
    each = [(c, t) for c, t in totals.items() if c in NAMES and isinstance(t, list | tuple) and len(t) == 2 and all(isinstance(x, int) for x in t)]
    if not each:
        return None
    said = []
    for lang in (0, 1):
        mine = [f"{_number(t[0] / count_form.N, lang)} {_BROUGHT[c][lang]}" for c, t in each]
        other = [_number(t[1] / count_form.N, lang) for _, t in each]
        rest = [NAMES[c][lang] for c in looked if c not in dict(each)]
        said.append(_APART[seed % len(_APART)][lang].format(
            counts=_listed([NAMES[c][lang] for c in looked], lang), n=n, home=home, away=away, mine=_listed(mine, lang), other=_listed(other, lang),
            only="" if p.get("last") is True else _ONLY[len(each) > 1][lang],
            none=_NONE[bool(rest)][lang].format(rest=(" ni en " if lang == 0 else " or ").join(rest))))
    return said[0], said[1]


def counts_seen(facts: Sequence[Fact], *, on: date, agreed: bool = False, went: bool = False, where: Pair = WHERE,
                seed: int = 0) -> list[tuple[Pair, list[str]]]:
    """The sentences of the counts, each with the reference it rests on, in the order of the facts. ``agreed``, ``went``: whether the goals or both sides
    scoring, told before them, are a market in which the two sides agree and whether what followed was told of it; ``where``: where the usual is counted,
    as the markets before them say it."""
    out: list[tuple[Pair, list[str]]] = []
    for f in facts:
        if f.code == story_service.COUNT_CODE:
            said = seen_sentences(f, on=on, agreed=agreed, went=went, where=where) or []
            out += [(pair, [f.ref]) for pair in said]
            agreed, went = agreed or bool(said), went or len(said) > 1
        elif f.code == story_service.COUNTS_APART_CODE:
            apart = apart_sentence(f, seed=seed)
            if apart is not None:
                out.append((apart, [f.ref]))
    return out


@dataclass(frozen=True, slots=True)
class Expected:
    """What PrediGol expects of a count: the side of a half line it holds ``p`` of the time, as the page says it beside that price."""

    count: str
    over: bool
    line: float
    p: float

    @property
    def ref(self) -> str:
        return f"P:forecast.{self.count}"


def _alike(e: Expected, seen: Mapping[str, Any] | None) -> bool | None:
    """Whether what the last matches of the two sides were in a count goes the way PrediGol expects (True) or cannot come with it (False) - or None:
    they were nothing to tell, or both may be («menos de 5,5 tarjetas» after matches of more than 3.5: four and five are in the two)."""
    line = None if seen is None else seen.get("line")
    if seen is None or not isinstance(line, float) or seen.get("way") not in count_form.WAYS:
        return None
    if (seen["way"] == "many") is e.over:
        return True
    return False if (e.line >= line if e.over else e.line <= line) else None


def counts_expected(expected: Sequence[Expected], times: Callable[[float], Pair], *, facts: Sequence[Fact] = (),
                    seed: int = 0) -> tuple[Pair, list[str]] | None:
    """One sentence with what PrediGol expects of the counts, or None: it says nothing of them for this match. ``times``: how often a probability comes,
    in words (``job._times``). ``facts``: the ones of the chronicle, whose paragraph of the markets may have told what the last matches of the two sides
    were in a count (``story.count_facts``): the sentence says whether that is what is expected, as the one of the goals does."""
    seen = {str(f.params.get("count")): f.params for f in facts if f.code == story_service.COUNT_CODE}
    es: list[str] = []
    en: list[str] = []
    refs: list[str] = []
    for e in expected:
        often = times(e.p)
        if es:  # «(algo más de 6 de cada 10 veces), más de 3,5 tarjetas (casi 7 de cada 10)»
            often = often[0].removesuffix(" veces"), often[1]
        alike = _alike(e, seen.get(e.count))
        if alike is not None:
            often = often[0] + _BESIDE[alike][0], often[1] + _BESIDE[alike][1]
        if e.count == "goals_1h":
            what = _FIRST_HALF.get((e.line, "many" if e.over else "few"))
            if what is None:
                continue
            es.append(f"que {_EXPECTED_HALF[(e.line, e.over)][0]} ({often[0]})")
            en.append(f"{_EXPECTED_HALF[(e.line, e.over)][1]} ({often[1]})")
        elif e.count in NAMES:
            es.append(f"{'más' if e.over else 'menos'} de {_number(e.line, 0)} {NAMES[e.count][0]} ({often[0]})")
            en.append(f"{'over' if e.over else 'under'} {_number(e.line, 1)} {NAMES[e.count][1]} ({often[1]})")
        else:
            continue
        refs += [e.ref, *([] if alike is None else [f"P:markets.{e.count}"])]
    if not es:
        return None
    opening = _EXPECTS[seed % len(_EXPECTS)]
    return (opening[0].format(what=_listed(es, 0)), opening[1].format(what=_listed(en, 1))), refs


_EXPECTED_HALF: Final[dict[tuple[float, bool], Pair]] = {
    (0.5, True): ("haya gol antes del descanso", "a goal before half-time"),
    (0.5, False): ("no haya gol antes del descanso", "no goal before half-time"),
    (1.5, True): ("haya dos goles o más antes del descanso", "two goals or more before half-time"),
    (1.5, False): ("no haya más de un gol antes del descanso", "no more than one goal before half-time"),
}


__all__ = ["NAMES", "Expected", "apart_sentence", "counts_expected", "counts_seen", "seen_sentences"]
