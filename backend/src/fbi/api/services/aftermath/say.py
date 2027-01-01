"""The account of a match in words, in the two languages (IA-672): the owner's eight questions, what is answered to each, and the hypotheses with their frequencies. Pure.

ONE RULE, his own: «No inventes una explicación causal simplemente porque el resultado ya se conoce. Separa el hecho observado de las hipótesis sobre sus causas.» No sentence here
says why a match ended as it did, nor speaks of luck or of merit. ``causal`` finds the words that would, and a test passes every sentence through it: the ones of this module, with
every answer a question can have, and the ones the web writes for these blocks.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

from fbi.api.services.aftermath import surprise as sp
from fbi.core import spoken
from fbi.knowledge import events as ev
from fbi.picks.ideas.words import num, sentence
from fbi.statmath import formulas as fx

Pair = tuple[str, str]

_WHY_ES: Final = (r"porque|por qu[ée]|por eso|por ello|por esto|por lo que|por culpa|debido a|a causa de|gracias a|causa|caus[óo]|provoc\w*|motiv[oó]|raz[óo]n(?:es)?|explic\w*|se debe a|"
                  r"de ah[íi] que|as[íi] que|ya que|puesto que|dado que|consecuencia|hizo que|suerte|fortuna|merec\w*|injust\w*|just(?:o|amente) por")
_WHY_EN: Final = (r"because|why|due to|thanks to|owing to|caus\w*|led to|reason(?:s)?|explain\w*|so that|therefore|hence|as a result|consequen\w*|luck\w*|unluck\w*|deserv\w*|unfair\w*|fortun\w*|"
                  r"cost them|made them")
_WHY: Final = re.compile(rf"\b(?:{_WHY_ES}|{_WHY_EN})\b", re.IGNORECASE)


def causal(text: str) -> list[str]:
    """The words of a sentence that would say why something happened, or call it luck or merit. None may be told of a match that is over."""
    return [m.group(0) for m in _WHY.finditer(text)]


ASKED: Final[Mapping[str, Pair]] = {
    "expulsiones": ("¿Hubo expulsiones?", "Was anybody sent off?"),
    "bajas": ("¿Tenía bajas importantes?", "Did they miss anybody important?"),
    "gol_temprano": ("¿Recibió un gol temprano?", "Did they concede early?"),
    "domino": ("¿Dominó?", "Did they have more of the match?"),
    "pocas_ocasiones": ("¿El rival aprovechó pocas ocasiones?", "Did their rivals score from few chances?"),
    "senales": ("¿Había señales previas?", "Were there signs beforehand?"),
    "cifra_inflada": ("¿La cifra estaba inflada?", "Was the figure too high?"),
    "variable": ("¿Faltó alguna variable?", "Was something not looked at?"),
}
"""The questions, as the owner wrote them. They are asked of the side that was expected to win."""
NOBODY_KNOWS: Final[Pair] = ("No se sabe.", "It is not known.")
CHANCES: Final = 2
"""The decimals of what the chances were worth: the ones its figure has in the same account (IA-702)."""


def _pct(p: float, spanish: bool) -> str:
    return f"{int(fx.half_up(p * 100))} %" if spanish else f"{int(fx.half_up(p * 100))}%"


_NUMBERS: Final[tuple[Pair, ...]] = (("ningún", "no"), ("un", "one"), ("dos", "two"), ("tres", "three"), ("cuatro", "four"), ("cinco", "five"), ("seis", "six"), ("siete", "seven"),
                                     ("ocho", "eight"), ("nueve", "nine"), ("diez", "ten"))


def number(n: int, spanish: bool) -> str:
    """How many, in words up to ten: what is counted beside a name, and not a figure of the match."""
    return _NUMBERS[n][0 if spanish else 1] if n < len(_NUMBERS) else str(n)


NAMELESS: Final[tuple[Pair, Pair]] = (("un titular habitual", "a regular starter"), ("{n} titulares habituales", "{n} regular starters"))
"""Men known by their number alone."""


def _men(men: Sequence[Mapping[str, Any]], spanish: bool) -> list[str]:
    names, unnamed = [str(m["name"]) for m in men if m["name"]], sum(1 for m in men if not m["name"])
    return [*names, *([NAMELESS[unnamed > 1][0 if spanish else 1].format(n=number(unnamed, spanish))] if unnamed else [])]


def _without(men: Sequence[Mapping[str, Any]]) -> str:
    """«a N. Pijnaker ni a R. Wynne», after «no tuvo»."""
    *first, last = (f"a {name}" for name in _men(men, True))
    return f"{', '.join(first)} ni {last}" if first else last


def _names(men: Sequence[Mapping[str, Any]], spanish: bool) -> str:
    names = _men(men, spanish)
    if len(names) < 2:
        return "".join(names)
    last = f" {spoken.y(names[-1])} " if spanish else " and "
    return ", ".join(names[:-1]) + last + names[-1]


def _score(pair: Sequence[Any]) -> str:
    return f"{pair[0]}-{pair[1]}"


def _minute(f: Mapping[str, Any]) -> str:
    """«29», «90+5»: the account tells it as its list of goals does (IA-702; one made before it has no added time)."""
    return f"{f['minute']}+{f['extra']}" if f.get("extra") else str(f["minute"])


def _of_100(seen: int, of: int, es: str, en: str) -> Pair:
    """«en 41 de cada 100 derrotas»; with fewer than thirty matches, as they were counted."""
    if of < 30:
        return f"en {seen} de {of} {es}", f"in {seen} of {of} {en}"
    n = round(100 * seen / of)
    return f"en {n} de cada 100 {es}", f"in {n} of every 100 {en}"


def _sent_off(f: Mapping[str, Any], teams: Mapping[str, str]) -> Pair:
    if not f["red"]:
        return "Ninguna.", "Nobody was."
    es, en = [], []
    for r in f["red"]:
        team, name = teams[r["side"]], r["player"]["name"]
        es.append(f"{f'{name}, de {team}' if name else f'un jugador de {team}'}, en el minuto {_minute(r)}, con {_score(r['score'])}")
        en.append(f"{name or 'a player'} of {team}, in minute {_minute(r)}, at {_score(r['score'])}")
    return f"Sí: {'; '.join(es)}.", f"Yes: {'; '.join(en)}."


def _were(men: Sequence[Mapping[str, Any]], es: str, en: str) -> Pair:
    """«M. Harris y Peter Kioso estaban» and «M. Harris and Peter Kioso were», with what comes after."""
    many = len(men) > 1
    return f"{_names(men, True)}{es.format(estaba='estaban' if many else 'estaba')}", f"{_names(men, False)}{en.format(was='were' if many else 'was')}"


def _in_doubt(men: Sequence[Mapping[str, Any]]) -> Pair | None:
    """Of the ones a side was without, who had been in doubt until the line-ups (IA-719); None when nobody had."""
    unsure = [m for m in men if m.get("doubt")]
    if unsure and len(unsure) == len(men):
        return ("Estaban en duda.", "They were in doubt.") if len(men) > 1 else ("Estaba en duda.", f"{_names(men, False)} was in doubt.")
    return _were(unsure, " {estaba} en duda.", " {was} in doubt.") if unsure else None


def _known_out(f: Mapping[str, Any], rival: str) -> list[Pair]:
    """How many were known to be out on each side and, of the ones in doubt, how many were on no list."""
    mine, theirs, unsure, their_unsure = (int(f.get(k) or 0) for k in ("out", "rival_out", "doubts_out", "rival_doubts_out"))
    said, doubts = [], unsure + their_unsure
    if mine or theirs:
        def of(n: int, spanish: bool) -> str:
            return ("ninguna" if spanish else "none") if not n else ("una" if spanish else "one") if n == 1 else number(n, spanish)

        said.append((f"Bajas {'seguras' if doubts else 'conocidas'}: {of(mine, True)} {'suyas' if mine > 1 else 'suya'} y {of(theirs, True)} de {rival}.",
                     f"{'Certain' if doubts else 'Known'} absences: {of(mine, False)} of theirs and {of(theirs, False)} of {rival}."))
    else:
        said.append((f"No se conocía ninguna baja{' segura' if doubts else ''}, ni suya ni de {rival}.", f"No {'certain ' if doubts else ''}absence was known, of theirs or of {rival}."))
    if doubts:
        def some(n: int, spanish: bool) -> str:
            return ("uno" if spanish else "one") if n == 1 else number(n, spanish)

        es = [f"{some(unsure, True)} {'suyo' if unsure == 1 else 'suyos'}"] * bool(unsure) + [f"{some(their_unsure, True)} de {rival}"] * bool(their_unsure)
        en = [f"{some(unsure, False)} of theirs"] * bool(unsure) + [f"{some(their_unsure, False)} of {rival}"] * bool(their_unsure)
        was_es, doubt_es, was_en = ("estuvo", "estaba", "was") if doubts == 1 else ("estuvieron", "estaban", "were")
        said.append((f"No {was_es} en la lista {' y '.join(es)} que {doubt_es} en duda.", sentence(f"{' and '.join(en)} who {was_en} in doubt {was_en} on no list")))
    return said


def _nobody_knows_who(f: Mapping[str, Any], doubts: int) -> Pair:
    """Why nobody can tell whether a side was without somebody who weighs: what was not known, and what was."""
    if f.get("unsure"):
        es, en = _were(f["unsure"], ", de los que más pesan en el equipo, {estaba} en duda y la alineación oficial no llegó.",
                       ", among those who weigh most in the side, {was} in doubt and the official line-up did not come.")
        return f"No se sabe: {es}", f"It is not known: {en}"
    if f["line_up_known"]:
        return ("No se sabe: de ninguno de los dos se conocía una baja, y no hay un once calculado antes del partido con el que comparar la alineación oficial.",
                "It is not known: no absence was known at either side, and no eleven had been worked out before the match to set the official line-up against.")
    if doubts:  # the account lists them below, one by one: that nobody was out is not all that was known
        return (f"No se sabe: de ninguno de los dos se conocía una baja segura, había {number(doubts, True) if doubts > 1 else 'uno'} en duda y la alineación oficial no llegó.",
                f"It is not known: no absence was certain at either side, {number(doubts, False)} {'were' if doubts > 1 else 'was'} in doubt and the official line-up did not come.")
    return ("No se sabe: de ninguno de los dos se conocía una baja, y la alineación oficial no llegó.",
            "It is not known: no absence was known at either side, and the official line-up did not come.")


def _missing(f: Mapping[str, Any], teams: Mapping[str, str], answer: str, doubts: int) -> Pair:
    """Who of the ones who weigh was not there, and beside it who the rival was without: «Ninguna de peso» alone stood over eight men out of Al-Nassr, four of them among its heaviest
    (IA-719)."""
    if answer == sp.NOBODY_KNOWS:
        return _nobody_knows_who(f, doubts)
    team, rival = teams[f["side"]], teams[sp.other(f["side"])]
    told: list[Pair] = []
    if f["key"]:
        told.append((f"Sí: {team} no tuvo {_without(f['key'])}, de los que más pesan en el equipo.", f"Yes: {team} were without {_names(f['key'], False)}, among those who weigh most in the side."))
        told += [x for x in (_in_doubt(f["key"]),) if x is not None]
    if f["unannounced"]:
        many = len(f["unannounced"]) > 1
        es = f"{_names(f['unannounced'], True)} no {'estuvieron' if many else 'estuvo'} en la lista de {team}, y nadie lo había anunciado."
        en = f"{_names(f['unannounced'], False)} {'were' if many else 'was'} not in the squad of {team}, and nobody had said so."
        told.append((sentence(es), sentence(en)) if told else (f"Sí: {es}", f"Yes: {en}"))
    if not told:
        told += [(f"Ninguna de peso en {team}.", f"Nobody who weighs much at {team}."), *_known_out(f, rival)]
    if theirs := f.get("rival_key") or ():
        n, men_es, men_en = len(theirs), _names(theirs, True), _names(theirs, False)
        told.append((f"A {rival} le {'faltó uno' if n == 1 else f'faltaron {number(n, True)}'} de los que más pesan: {men_es}.",
                     f"{rival} were without {number(n, False)} of those who weigh most: {men_en}."))
    if not (f["line_up_known"] and f.get("compared", True)):
        told.append(("No se sabe si faltó un titular sin aviso.", "It is not known whether a regular was missing unannounced."))
    return " ".join(es for es, _ in told), " ".join(en for _, en in told)


def _early_goal(f: Mapping[str, Any], teams: Mapping[str, str], answer: str, went_on: bool) -> Pair:
    first, half = f["first_goal"], f["half_time"]
    if first is None:
        return ("No hubo goles en los 90 minutos.", "There were no goals in the 90 minutes.") if went_on else ("No hubo goles.", "There were no goals.")
    team = teams[first["side"]]
    if answer == sp.YES:
        es, en = f"Sí: {team} marcó en el minuto {_minute(first)}.", f"Yes: {team} scored in minute {_minute(first)}."
    else:
        es, en = f"No. El primero fue de {team}, en el minuto {_minute(first)}.", f"No. The first goal was {team}'s, in minute {_minute(first)}."
    if half is not None:
        score = _score((half["home"], half["away"]))
        es, en = f"{es} Al descanso iban {score}.", f"{en} It was {score} at half-time."
    return es, en


ANSWER: Final[Mapping[str, Pair]] = {sp.YES: ("Sí.", "Yes."), sp.NO: ("No.", "No."), sp.HALF: ("A medias.", "In part."), sp.NOBODY_KNOWS: NOBODY_KNOWS}


def _ahead(minutes: int, *, went_on: bool, at_the_end: bool) -> Pair:
    """How long it was ahead. The story of the scoreboard counts ninety minutes, so the winner of a 1-0 with the goal at 90+2 was ahead for none: «nunca» is for who never was."""
    if minutes:
        return (f"Estuvo por delante {'un minuto' if minutes == 1 else f'{minutes} minutos'}.", f"They were ahead for {'one minute' if minutes == 1 else f'{minutes} minutes'}.")
    if at_the_end:
        return "Solo estuvo por delante en el tiempo añadido.", "They were ahead only in stoppage time."
    return ("En los 90 minutos nunca estuvo por delante.", "In the 90 minutes they were never ahead.") if went_on else ("Nunca estuvo por delante.", "They were never ahead.")


def _dominated(f: Mapping[str, Any], answer: str, *, went_on: bool, at_the_end: bool) -> Pair:
    es, en = ([x] for x in ANSWER[answer])
    if "shots" in f:
        a, b = (int(x) for x in f["shots"])
        es.append(f"Tiró {a} veces contra {b}" + (f", y {int(f['on_target'][0])} al arco contra {int(f['on_target'][1])}" if "on_target" in f else "") + ".")
        en.append(f"They had {a} shots to {b}" + (f", {int(f['on_target'][0])} on target to {int(f['on_target'][1])}" if "on_target" in f else "") + ".")
    if "xg" in f:
        a, b = f["xg"]
        es.append(f"Sus ocasiones daban para {num(a, True, places=CHANCES)} goles y las del rival, para {num(b, True, places=CHANCES)}.")
        en.append(f"Their chances were worth {num(a, False, places=CHANCES)} goals and their rivals' {num(b, False, places=CHANCES)}.")
    ball_es = f"Tuvo la pelota el {round(f['possession'][0])} % del tiempo" if "possession" in f else ""
    ball_en = f"They had the ball {round(f['possession'][0])}% of the time" if "possession" in f else ""
    if "corners" in f:
        a, b = (int(x) for x in f["corners"])
        took_es = f"sacó {a} {'córner' if a == 1 else 'córners'} contra {b}" if a else f"no sacó córners; su rival, {b or 'tampoco'}"
        took_en = f"took {a or 'no'} {'corner' if a == 1 else 'corners'} to {b}"
        ball_es, ball_en = (f"{ball_es} y {took_es}", f"{ball_en} and {took_en}") if ball_es else (took_es[:1].upper() + took_es[1:], f"They {took_en}")
    if ball_es:
        es.append(f"{ball_es}.")
        en.append(f"{ball_en}.")
    ahead = f["minutes_ahead"]
    if ahead is not None:
        how_es, how_en = _ahead(int(ahead), went_on=went_on, at_the_end=at_the_end)
        es.append(how_es)
        en.append(how_en)
    return " ".join(es), " ".join(en)


def _few_chances(f: Mapping[str, Any], teams: Mapping[str, str], answer: str) -> Pair:
    team, goals, own, shots, worth = teams[f["side"]], int(f["goals"]), int(f["own"]), f["on_target"], f["xg"]
    goals_es, goals_en = "un gol" if goals == 1 else f"{goals} goles", "one goal" if goals == 1 else f"{goals} goals"
    shots_es, shots_en = ("un tiro al arco", "one shot on target") if shots == 1 else (f"{shots} tiros al arco", f"{shots} shots on target")
    es, en = [], []
    if goals == 0:
        es.append(f"{team} no marcó.")
        en.append(f"{team} did not score.")
    elif worth is not None:
        es.append(f"{'Sí' if answer == sp.YES else 'No'}: {team} marcó {goals_es} y sus ocasiones daban para {num(worth, True, places=CHANCES)}.")
        en.append(f"{'Yes' if answer == sp.YES else 'No'}: {team} scored {goals_en} and their chances were worth {num(worth, False, places=CHANCES)}.")
    elif answer == sp.YES:
        es.append(f"Sí: {team} marcó {goals_es} con {shots_es}.")
        en.append(f"Yes: {team} scored {goals_en} from {shots_en}.")
    else:
        es.append(f"No fueron pocas: {team} tuvo {shots_es} y marcó {goals_es}.")
        en.append(f"They were not few: {team} had {shots_en} and scored {goals_en}.")
    if goals == 0 and worth is not None:
        es.append(f"Sus ocasiones daban para {num(worth, True, places=CHANCES)}.")
        en.append(f"Their chances were worth {num(worth, False, places=CHANCES)}.")
    if shots is not None and (goals == 0 or worth is not None):
        es.append(f"Tuvo {shots_es}." if shots else "No tuvo tiros al arco.")
        en.append(f"They had {shots_en}." if shots else "They had no shots on target.")
    if own:
        rival = teams[sp.other(f["side"])]
        es.append(f"{'Además, u' if goals else 'U'}n autogol de {rival}." if own == 1 else f"{'Además, ' if goals else ''}{own} autogoles de {rival}.")
        en.append(f"{'And a' if goals else 'A'}n own goal of {rival}." if own == 1 else f"{'And ' if goals else ''}{own} own goals of {rival}.")
    return " ".join(es), " ".join(en)


def _facts(n: int, spanish: bool) -> str:
    return f"{number(n, True)} {'dato' if n < 2 else 'datos'}" if spanish else f"{number(n, False)} {'fact' if n == 1 else 'facts'}"


def _and(n: int) -> Pair:
    """The second count of a sentence: «... y ninguno a otra cosa»."""
    return ("ninguno", "none") if n == 0 else ("uno", "one") if n == 1 else (number(n, True), number(n, False))


def _lighter(more: int, fewer: int) -> Pair:
    """What is said of the second count when it is as many as the first or more, and still weighed less."""
    return (", de menos peso", ", of less weight") if fewer >= more else ("", "")


def _to(what: Mapping[str, Any], teams: Mapping[str, str]) -> Pair:
    """What happened, after «apuntaba» and after «las casas le daban un 20 %»: «al empate», «a que ganara Preston», «a más de 2,5 goles»."""
    market, outcomes, line = STATED[str(what["market"])]
    outcome = outcomes[str(what["selection"])]
    if market == "1X2":
        return ("al empate", "the draw") if outcome == "draw" else (f"a que ganara {teams[outcome]}", f"{teams[outcome]} winning")
    if market == "BTTS":
        return ("a que marcaran los dos", "both scoring") if outcome == "yes" else ("a que no marcaran los dos", "not both scoring")
    es, en = thing(market, outcome, line, teams)
    return f"a {es}", en


def _signs(f: Mapping[str, Any], teams: Mapping[str, str], answer: str) -> Pair:
    """What was known before, counted: to which of the things that happened it pointed, named, and what the houses gave it."""
    houses, (to_es, to_en) = f["houses"], _to(f["what"], teams)
    es = "" if houses is None else f" Las casas le daban un {_pct(houses, True)} {to_es}."
    en = "" if houses is None else f" The houses gave {to_en} {_pct(houses, False)}."
    if f["told"] is None:
        return f"No se sabe: de este partido no quedó una lectura.{es}", f"It is not known: no reading of this match was kept.{en}"
    if not f["told"]:
        return f"No se sabe: la lectura no tenía datos de eso.{es}", f"It is not known: the reading had no facts about it.{en}"
    if f["main"]:
        es, en = (f" Lo que más pesaba: {'; '.join(x['es'] for x in f['main'])}.{es}", f" What weighed most: {'; '.join(x['en'] for x in f['main'])}.{en}")
    if f["sides"] is not None:
        home, away = int(f["sides"]["home"]), int(f["sides"]["away"])
        if answer == sp.HALF:
            few_es, few_en = ("Casi no había", "There were hardly any") if not (home and away) else ("Iban repartidas", "They were split")
            first, second = ("home", "away") if home else ("away", "home")
            mine, theirs = (home, away) if home else (away, home)
            told_es = f"{few_es}: {_facts(mine, True)} de antes del partido a favor de {teams[first]} y {_and(theirs)[0]} a favor de {teams[second]}."
            told_en = f"{few_en}: {_facts(mine, False)} from before the match for {teams[first]} and {_and(theirs)[1]} for {teams[second]}."
            return told_es + es, told_en + en
        side = str(f["to"])
        mine, theirs = (home, away) if side == "home" else (away, home)
        less_es, less_en = _lighter(mine, theirs)
        told_es = f"No: apuntaban a {teams[side]}, con {_facts(mine, True)} de antes del partido a su favor y {_and(theirs)[0]} a favor de {teams[sp.other(side)]}{less_es}."
        told_en = f"No: they pointed to {teams[side]}, with {_facts(mine, False)} from before the match for them and {_and(theirs)[1]} for {teams[sp.other(side)]}{less_en}."
        return told_es + es, told_en + en
    there, elsewhere = int(f["there"]), int(f["elsewhere"])
    lead = {sp.YES: ("Sí", "Yes"), sp.NO: ("No", "No"), sp.HALF: ("Iban repartidas", "They were split")}[answer]
    if answer == sp.NO:
        less_es, less_en = _lighter(elsewhere, there)
        counted_es = f"{_facts(elsewhere, True)} de antes del partido {'apuntaba' if elsewhere == 1 else 'apuntaban'} a otra cosa y {_and(there)[0]} {to_es}{less_es}"
        counted_en = f"{_facts(elsewhere, False)} from before the match pointed elsewhere and {_and(there)[1]} to {to_en}{less_en}"
    else:
        less_es, less_en = _lighter(there, elsewhere) if answer == sp.YES else ("", "")
        counted_es = f"{_facts(there, True)} de antes del partido {'apuntaba' if there == 1 else 'apuntaban'} {to_es} y {_and(elsewhere)[0]} a otra cosa{less_es}"
        counted_en = f"{_facts(there, False)} from before the match pointed to {to_en} and {_and(elsewhere)[1]} elsewhere{less_en}"
    return f"{lead[0]}: {counted_es}.{es}", f"{lead[1]}: {counted_en}.{en}"


NOTED: Final[Mapping[str, Pair]] = {
    ev.PENALTY_GOAL: ("{who} marcó de penalti en el minuto {minute}", "{who} scored a penalty in minute {minute}"),
    ev.PENALTY_MISSED: ("{who} falló un penalti en el minuto {minute}, con {score}", "{who} missed a penalty in minute {minute}, at {score}"),
    ev.OWN_GOAL: ("{who} marcó en su propio arco en el minuto {minute}", "{who} scored an own goal in minute {minute}"),
    ev.VAR_GOAL_CANCELLED: ("el VAR anuló un gol de {team} en el minuto {minute}, con {score}", "VAR ruled out a goal of {team} in minute {minute}, at {score}"),
    sp.WENT_OFF: ("{who}, titular, salió en el minuto {minute}", "{who}, a starter, went off in minute {minute}"),
}


def _variable(f: Mapping[str, Any], teams: Mapping[str, str]) -> Pair:
    es, en = [], []
    for n in f["noted"]:
        team = teams[sp.other(n["side"]) if n["kind"] == ev.OWN_GOAL else n["side"]]
        name = (n["player"] or {}).get("name")
        told = {"team": team, "minute": _minute(n), "score": _score(n["score"])}
        es.append(NOTED[n["kind"]][0].format(who=f"{name or 'un jugador'} ({team})", **told))
        en.append(NOTED[n["kind"]][1].format(who=f"{name or 'a player'} ({team})", **told))
    return (f"{NOBODY_KNOWS[0]} Queda anotado, de lo que pasó, lo que nadie mira antes de un partido: {'; '.join(es)}.",
            f"{NOBODY_KNOWS[1]} Noted, of what happened, what nobody looks at before a match: {'; '.join(en)}.")


def _inflated(f: Mapping[str, Any], teams: Mapping[str, str], answer: str, like: int | None) -> Pair:
    team = teams[f["side"]]
    if f["houses"] is None:
        es = f"No se sabe: la página le daba un {_pct(f['p'], True)} a {team} y no hay cifra de las casas para compararla."
        en = f"It is not known: the page gave {team} {_pct(f['p'], False)} and there is no figure of the houses to set it against."
    elif answer == sp.YES:
        es = f"Sí frente a las casas: la página le daba un {_pct(f['p'], True)} a {team} y las casas, un {_pct(f['houses'], True)}."
        en = f"Yes next to the houses: the page gave {team} {_pct(f['p'], False)} and the houses {_pct(f['houses'], False)}."
    else:
        es = f"No frente a las casas: la página le daba un {_pct(f['p'], True)} a {team} y las casas, un {_pct(f['houses'], True)}."
        en = f"Not next to the houses: the page gave {team} {_pct(f['p'], False)} and the houses {_pct(f['houses'], False)}."
    if like is not None:
        es += f" De los equipos a los que la página da algo así ganan {like} de cada 100."
        en += f" Of the teams the page gives something like it, {like} in every 100 win."
    return es, en


@dataclass(frozen=True, slots=True)
class Beside:
    """What stands in the account beside its questions, and no answer may deny (IA-716)."""

    went_on: bool = False
    """The match was not decided in the ninety minutes, which is what the questions are asked of."""
    at_the_end: bool = False
    """The favourite was ahead in the added time, and the story of the scoreboard does not count it."""
    doubts: int = 0
    """The men of the two sides whom the account lists as a doubt."""
    like: int | None = None
    """Of every hundred teams the page gives a figure like the favourite's, how many win: the number that stands beside it among what was expected (IA-710: «se cumplen 44 de cada 100»
    and, below, «ganan 46»)."""


ALONE: Final = Beside()


def answered(question: Mapping[str, Any], teams: Mapping[str, str], beside: Beside = ALONE) -> Pair:
    """What is told of a question: a fact, or that it is not known."""
    key, answer, facts = str(question["key"]), str(question["answer"]), question["facts"]
    if not facts:
        return NOBODY_KNOWS
    if key == "expulsiones":
        return _sent_off(facts, teams)
    if key == "bajas":
        return _missing(facts, teams, answer, beside.doubts)
    if key == "gol_temprano":
        return _early_goal(facts, teams, answer, beside.went_on)
    if key == "domino":
        return _dominated(facts, answer, went_on=beside.went_on, at_the_end=beside.at_the_end)
    if key == "pocas_ocasiones":
        return _few_chances(facts, teams, answer)
    if key == "senales":
        return _signs(facts, teams, answer)
    return _inflated(facts, teams, answer, beside.like) if key == "cifra_inflada" else _variable(facts, teams)


SEEN: Final[Mapping[str, Pair]] = {
    "favourite_sent_off": ("{team} jugó con uno menos.", "{team} had a man sent off."),
    "early_goal_against": ("{rival} marcó en los primeros quince minutos.", "{rival} scored in the first fifteen minutes."),
    "fewer_chances": ("{rival} tuvo más ocasiones que {team}.", "{rival} had more chances than {team}."),
    "rival_over_its_chances": ("{rival} marcó al menos un gol más de los que daban sus ocasiones.", "{rival} scored at least one goal more than their chances were worth."),
    "favourite_under_its_chances": ("{team} marcó al menos un gol menos de los que daban sus ocasiones.", "{team} scored at least one goal fewer than their chances were worth."),
    "scored_with_few_on_target": ("{rival} marcó con tres tiros al arco o menos.", "{rival} scored with three shots on target or fewer."),
}
"""Each hypothesis is a fact of the match, told as such; what makes it one is that it is put beside how the matches with the same fact ended."""


def supposed(h: Mapping[str, Any], teams: Mapping[str, str], side: str) -> Pair:
    """A hypothesis: the fact, and how often the same is seen among the matches of a favourite that ended as this one and among the ones it won."""
    names = {"team": teams[side], "rival": teams[sp.other(side)]}
    es, en = (t.format(**names) for t in SEEN[str(h["key"])])
    who_es, who_en = ("un favorito claro", "a clear favourite") if h["clear"] else ("un favorito", "a favourite")
    ended = h[h["ended"]]
    as_this = _of_100(ended["seen"], ended["of"], f"{'empates' if h['ended'] == 'drew' else 'derrotas'} de {who_es}", f"{'draws' if h['ended'] == 'drew' else 'defeats'} of {who_en}")
    won = _of_100(h["won"]["seen"], h["won"]["of"], "de sus victorias", "of its wins")
    return f"{es} Se ve {as_this[0]} y {won[0]}.", f"{en} It is seen {as_this[1]} and {won[1]}."


# ── the things a page tells by their name ─────────────────────────────────────────────────────────

_COUNTS: Final[Mapping[str, Pair]] = {"OU": ("goles", "goals"), "corners": ("córners", "corners"), "cards": ("tarjetas", "cards")}
_ONE: Final[Mapping[str, Pair]] = {"OU": ("un gol", "one goal"), "corners": ("un córner", "one corner"), "cards": ("una tarjeta", "one card"), "goals_1h": ("un gol", "one goal")}
_NONE: Final[Mapping[str, Pair]] = {"OU": ("ningún gol", "no goals"), "corners": ("ningún córner", "no corners"), "cards": ("ninguna tarjeta", "no cards"), "goals_1h": ("ningún gol", "no goals")}
_BEFORE_HALF: Final[Mapping[tuple[str, float], Pair]] = {
    ("over", 0.5): ("algún gol antes del descanso", "a goal before half-time"), ("under", 0.5): ("ningún gol antes del descanso", "no goal before half-time"),
    ("over", 1.5): ("dos goles o más antes del descanso", "two goals or more before half-time"), ("under", 1.5): ("un gol o ninguno antes del descanso", "one goal or none before half-time")}


def thing(market: str, outcome: str, line: float | None, teams: Mapping[str, str]) -> Pair:
    """What the page saw likelier, named: «gana Preston», «más de 9,5 córners»."""
    if market == "1X2":
        return ("empate", "a draw") if outcome == "draw" else (f"gana {teams[outcome]}", f"{teams[outcome]} to win")
    if market == "BTTS":
        return ("marcan los dos", "both score") if outcome == "yes" else ("no marcan los dos", "not both score")
    if market == "goals_1h":
        return _BEFORE_HALF[(outcome, float(line or 0))]
    es, en = _COUNTS[market]
    return (f"{'más' if outcome == 'over' else 'menos'} de {num(line, True)} {es}", f"{'over' if outcome == 'over' else 'under'} {num(line, False)} {en}")


def unexpected(kept: Mapping[str, Any], teams: Mapping[str, str]) -> Pair:
    """Of a match that was not expected, told from another one: «Fue inesperado: la página le daba un 13 % a que ganara Preston»."""
    es, en = _to(kept, teams)
    return f"Fue un partido inesperado: la página le daba un {_pct(kept['p'], True)} {es}.", f"It was not expected: the page gave {en} {_pct(kept['p'], False)}."


# ── what the chronicle had said of who plays ────────────────────────────────────────────────────

_BECAME: Final[Mapping[str, tuple[Pair, Pair]]] = {
    "titular": (("fue titular", "fueron titulares"), ("started", "started")), "entro": (("entró en el partido", "entraron en el partido"), ("came on", "came on")),
    "suplente": (("se quedó en el banco", "se quedaron en el banco"), ("stayed on the bench", "stayed on the bench"))}
"""What the match was of a man who was in the official list: one of them, and several."""


def _were_there(men: Sequence[Mapping[str, Any]]) -> Pair:
    """«R. Hedges fue titular; S. Dembélé y M. Kouhyar se quedaron en el banco»."""
    es, en = [], []
    for fate, ((one, many), (did, they_did)) in _BECAME.items():
        if of_it := [m for m in men if m["fate"] == fate]:
            es.append(f"{_names(of_it, True)} {many if len(of_it) > 1 else one}")
            en.append(f"{_names(of_it, False)} {they_did if len(of_it) > 1 else did}")
    return "; ".join(es), "; ".join(en)


def _became(men: Sequence[Mapping[str, Any]]) -> Pair:
    """Of the men said to be out, how many were in no list and what the match was of the others, after «dio por fuera a …»: «y no estuvo en la lista.», «y cinco no estuvieron en la
    lista. R. Hedges fue titular.»"""
    n, there = len(men), [t for t in men if not t["held"]]
    missing = n - len(there)
    if n == 1:
        (did_es, _), (did_en, _) = _BECAME[there[0]["fate"]] if there else (("no estuvo en la lista", ""), ("was not in the squad", ""))
        return f"y {did_es}.", f"and he {did_en}."
    if not there:
        return "y ninguno estuvo en la lista.", "and none of them was in the squad."
    one_by_one = [sentence(x) for x in _were_there(there)]
    if not missing:
        return f"y todos estaban en la lista. {one_by_one[0]}", f"and all of them were in the squad. {one_by_one[1]}"
    return (f"y {'uno' if missing == 1 else number(missing, True)} no {'estuvo' if missing == 1 else 'estuvieron'} en la lista. {one_by_one[0]}",
            f"and {number(missing, False)} of them {'was' if missing == 1 else 'were'} not in the squad. {one_by_one[1]}")


def who_played(told: Sequence[Mapping[str, Any]]) -> Pair | None:
    """What the chronicle had said of who plays before the official line-ups were in, beside what the lists said (``played.told``, IA-718): first the men it had out as certain, then the
    ones it told in the mouth of their outlet, and who it said could play. None when it had nobody out nor back, or when no list came. Of who it had in doubt nothing is told: a
    doubt is neither right nor wrong."""
    known = [t for t in told if t["held"] is not None]
    firm, by_outlet = [t for t in known if t["level"] == "out" and t["firm"]], [t for t in known if t["level"] == "out" and not t["firm"]]
    es, en = [], []
    if firm:
        n, (did_es, did_en) = len(firm), _became(firm)
        es.append(f"Antes de la alineación oficial dio por fuera a {_names(firm, True) if n == 1 else f'{number(n, True)} jugadores'}, {did_es}")
        en.append(f"Before the official line-ups it had {_names(firm, False) if n == 1 else f'{number(n, False)} players'} out, {did_en}")
    if by_outlet:
        n, (did_es, did_en) = len(by_outlet), _became(by_outlet)
        who_es = _names(by_outlet, True) if n == 1 else f"otros {number(n, True)}" if firm else f"{number(n, True)} jugadores"
        who_en = _names(by_outlet, False) if n == 1 else f"{number(n, False)} {'more' if firm else 'players'}"
        es.append(f"{'También contó' if firm else 'Antes de la alineación oficial contó'}, citando al medio que lo decía, que {who_es} no {'estaría' if n == 1 else 'estarían'}, {did_es}")
        en.append(f"{'It also told' if firm else 'Before the official line-ups it told'}, naming the outlet that said so, that {who_en} would be missing, {did_en}")
    for t in (t for t in known if t["level"] == "back"):
        es.append(f"Dijo que {_names([t], True)} podía jugar, y {'' if t['held'] else 'no '}estuvo en la lista.")
        en.append(f"It said {_names([t], False)} could play, and he was {'' if t['held'] else 'not '}in the squad.")
    return (" ".join(es), " ".join(en)) if es else None


STATED: Final[Mapping[str, tuple[str, Mapping[str, str], float | None]]] = {
    "1X2": ("1X2", {"Home": "home", "Draw": "draw", "Away": "away"}, None), "OU": ("OU", {"Over": "over", "Under": "under"}, 2.5), "BTTS": ("BTTS", {"Yes": "yes", "No": "no"}, None)}
"""A stated selection as ``thing`` takes it."""


def least(kept: Mapping[str, Any], teams: Mapping[str, str]) -> Pair:
    """Of what happened, what the page gave least (``surprise.least``), named."""
    market, outcomes, line = STATED[kept["market"]]
    return thing(market, outcomes[kept["selection"]], line, teams)


def given_to(kept: Mapping[str, Any], teams: Mapping[str, str]) -> Pair:
    """The same after «la página le daba un 13 %»: «al empate», «a que ganara Preston», «a menos de 2,5 goles»."""
    return _to(kept, teams)


OF_THE_NINETY: Final = frozenset({"1X2", "BTTS", "OU"})
"""What the page and the houses settle on the ninety minutes, and a match that goes on can contradict to the eye."""


def was(market: str, found: str | int, teams: Mapping[str, str], *, went_on: bool = False) -> Pair:
    """What there was of it: «ganó Preston», «15 córners». Of a match that went on, of what it is said: «empataron en los 90 minutos» of a final that Kashima won on penalties (IA-710)."""
    es, en = _was(market, found, teams)
    return (f"{es} en los 90 minutos", f"{en} in the 90 minutes") if went_on and market in OF_THE_NINETY else (es, en)


def _was(market: str, found: str | int, teams: Mapping[str, str]) -> Pair:
    if market == "1X2":
        return ("empataron", "it was a draw") if found == "draw" else (f"ganó {teams[str(found)]}", f"{teams[str(found)]} won")
    if market == "BTTS":
        return ("marcaron los dos", "both scored") if found == "yes" else ("no marcaron los dos", "they did not both score")
    n = int(found)
    if n < 2:
        es, en = (_NONE if n == 0 else _ONE)[market]
    else:
        noun = _COUNTS.get(market, ("goles", "goals"))
        es, en = f"{n} {noun[0]}", f"{n} {noun[1]}"
    return (f"{es} antes del descanso", f"{en} before half-time") if market == "goals_1h" else (es, en)


UNPROVEN: Final[Pair] = ("Son hipótesis sin comprobar: lo que se vio en este partido, y cada cuánto se ve lo mismo en otros. No se afirma nada más.",
                         "These are untested hypotheses: what was seen in this match, and how often the same is seen in others. Nothing more is claimed.")
"""How the block of the hypotheses closes, always."""


__all__ = ["ALONE", "ASKED", "CHANCES", "NOBODY_KNOWS", "SEEN", "UNPROVEN", "Beside", "Pair", "answered", "causal", "least", "number", "supposed", "thing", "unexpected", "was", "who_played"]
