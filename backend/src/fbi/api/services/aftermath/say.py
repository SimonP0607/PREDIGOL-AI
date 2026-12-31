"""The account of a match in words, in the two languages (IA-672): the owner's eight questions, what is answered to each, and the hypotheses with their frequencies. Pure.

ONE RULE, his own: «No inventes una explicación causal simplemente porque el resultado ya se conoce. Separa el hecho observado de las hipótesis sobre sus causas.» No sentence here
says why a match ended as it did, nor speaks of luck or of merit. ``causal`` finds the words that would, and a test passes every sentence through it: the ones of this module, with
every answer a question can have, and the ones the web writes for these blocks.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any, Final

from fbi.api.services.aftermath import surprise as sp
from fbi.core import spoken
from fbi.knowledge import events as ev
from fbi.picks.ideas.words import num, sentence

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


def _pct(p: float, spanish: bool) -> str:
    return f"{round(p * 100)} %" if spanish else f"{round(p * 100)}%"


NAMELESS: Final[tuple[Pair, Pair]] = (("un titular habitual", "a regular starter"), ("{n} titulares habituales", "{n} regular starters"))
"""Men known by their number alone."""


def _names(men: Sequence[Mapping[str, Any]], spanish: bool) -> str:
    names, unnamed = [str(m["name"]) for m in men if m["name"]], sum(1 for m in men if not m["name"])
    if unnamed:
        names.append(NAMELESS[unnamed > 1][0 if spanish else 1].format(n=unnamed))
    if len(names) < 2:
        return "".join(names)
    last = f" {spoken.y(names[-1])} " if spanish else " and "
    return ", ".join(names[:-1]) + last + names[-1]


def _score(pair: Sequence[Any]) -> str:
    return f"{pair[0]}-{pair[1]}"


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
        es.append(f"{f'{name}, de {team}' if name else f'Un jugador de {team}'}, en el minuto {r['minute']}, con {_score(r['score'])}")
        en.append(f"{name or 'A player'} of {team}, in minute {r['minute']}, at {_score(r['score'])}")
    return f"{'; '.join(es)}.", f"{'; '.join(en)}."


def _missing(f: Mapping[str, Any], teams: Mapping[str, str]) -> Pair:
    team, rival = teams[f["side"]], teams[sp.other(f["side"])]
    es, en = [], []
    if not (f["line_up_known"] or f["out"] or f["rival_out"]):
        return ("No se sabe: de ninguno de los dos se conocía una baja, y la alineación oficial no llegó.",
                "It is not known: no absence was known at either side, and the official line-up did not come.")
    if f["key"]:
        es.append(f"{team} no tuvo a {_names(f['key'], True)}, de los que más pesan en el equipo.")
        en.append(f"{team} were without {_names(f['key'], False)}, among those who weigh most in the side.")
    if f["unannounced"]:
        many = len(f["unannounced"]) > 1
        es.append(sentence(f"{_names(f['unannounced'], True)} no {'estuvieron' if many else 'estuvo'} en la lista de {team}, y nadie lo había anunciado."))
        en.append(sentence(f"{_names(f['unannounced'], False)} {'were' if many else 'was'} not in the squad of {team}, and nobody had said so."))
    if not es:
        out, theirs = int(f["out"]), int(f["rival_out"])
        there_es, there_en = ("ninguna", "none") if not theirs else ("una", "one") if theirs == 1 else (str(theirs), str(theirs))
        es.append(f"Ninguna de peso. {'Una baja conocida' if out == 1 else f'{out} bajas conocidas' if out else 'Ninguna baja conocida'} en {team} y {there_es} en {rival}.")
        en.append(f"Nobody who weighs much. {'One known absence' if out == 1 else f'{out} known absences' if out else 'No known absence'} at {team} and {there_en} at {rival}.")
    if not f["line_up_known"]:
        es.append("No se sabe si faltó un titular sin aviso.")
        en.append("It is not known whether a regular was missing unannounced.")
    return " ".join(es), " ".join(en)


def _early_goal(f: Mapping[str, Any], teams: Mapping[str, str], answer: str) -> Pair:
    first, half = f["first_goal"], f["half_time"]
    if first is None:
        return "No hubo goles.", "There were no goals."
    team = teams[first["side"]]
    if answer == sp.YES:
        es, en = f"Sí: {team} marcó en el minuto {first['minute']}.", f"Yes: {team} scored in minute {first['minute']}."
    else:
        es, en = f"No. El primero fue de {team}, en el minuto {first['minute']}.", f"No. The first goal was {team}'s, in minute {first['minute']}."
    if half is not None:
        score = _score((half["home"], half["away"]))
        es, en = f"{es} Al descanso iban {score}.", f"{en} It was {score} at half-time."
    return es, en


def _dominated(f: Mapping[str, Any]) -> Pair:
    es, en = [], []
    if "shots" in f:
        a, b = (int(x) for x in f["shots"])
        es.append(f"Tiró {a} veces contra {b}" + (f", y {int(f['on_target'][0])} al arco contra {int(f['on_target'][1])}" if "on_target" in f else "") + ".")
        en.append(f"They had {a} shots to {b}" + (f", {int(f['on_target'][0])} on target to {int(f['on_target'][1])}" if "on_target" in f else "") + ".")
    if "xg" in f:
        a, b = f["xg"]
        es.append(f"Sus ocasiones daban para {num(a, True, places=1)} goles y las del rival para {num(b, True, places=1)}.")
        en.append(f"Their chances were worth {num(a, False, places=1)} goals and their rivals' {num(b, False, places=1)}.")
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
        es.append("Nunca estuvo por delante." if ahead == 0 else f"Estuvo por delante {ahead} minutos.")
        en.append("They were never ahead." if ahead == 0 else f"They were ahead for {ahead} minutes.")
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
        es.append(f"{'Sí' if answer == sp.YES else 'No'}: {team} marcó {goals_es} y sus ocasiones daban para {num(worth, True, places=1)}.")
        en.append(f"{'Yes' if answer == sp.YES else 'No'}: {team} scored {goals_en} and their chances were worth {num(worth, False, places=1)}.")
    elif answer == sp.YES:
        es.append(f"Sí: {team} marcó {goals_es} con {shots_es}.")
        en.append(f"Yes: {team} scored {goals_en} from {shots_en}.")
    else:
        es.append(f"No fueron pocas: {team} tuvo {shots_es} y marcó {goals_es}.")
        en.append(f"They were not few: {team} had {shots_en} and scored {goals_en}.")
    if goals == 0 and worth is not None:
        es.append(f"Sus ocasiones daban para {num(worth, True, places=1)}.")
        en.append(f"Their chances were worth {num(worth, False, places=1)}.")
    if shots is not None and (goals == 0 or worth is not None):
        es.append(f"Tuvo {shots_es}." if shots else "No tuvo tiros al arco.")
        en.append(f"They had {shots_en}." if shots else "They had no shots on target.")
    if own:
        rival = teams[sp.other(f["side"])]
        es.append(f"{'Además, u' if goals else 'U'}n autogol de {rival}." if own == 1 else f"{'Además, ' if goals else ''}{own} autogoles de {rival}.")
        en.append(f"{'And a' if goals else 'A'}n own goal of {rival}." if own == 1 else f"{'And ' if goals else ''}{own} own goals of {rival}.")
    return " ".join(es), " ".join(en)


def _facts(n: int, spanish: bool) -> str:
    if spanish:
        return "un dato" if n == 1 else f"{n or 'ningún'} {'datos' if n else 'dato'}"
    return "one fact" if n == 1 else f"{n or 'no'} facts"


def _and(n: int) -> Pair:
    """The second count of a sentence: «... y ninguno a otra cosa»."""
    return ("ninguno", "none") if n == 0 else ("uno", "one") if n == 1 else (str(n), str(n))


def _lighter(more: int, fewer: int) -> Pair:
    """What is said of the second count when it is as many as the first or more, and still weighed less."""
    return (", de menos peso", ", of less weight") if fewer >= more else ("", "")


def _signs(f: Mapping[str, Any], teams: Mapping[str, str], answer: str) -> Pair:
    houses = f["houses"]
    es = "" if houses is None else f" A lo que pasó, las casas le daban un {_pct(houses, True)}."
    en = "" if houses is None else f" The houses gave what happened {_pct(houses, False)}."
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
        told_es = f"Apuntaban a {teams[side]}: {_facts(mine, True)} de antes del partido a su favor y {_and(theirs)[0]} a favor de {teams[sp.other(side)]}{less_es}."
        told_en = f"They pointed to {teams[side]}: {_facts(mine, False)} from before the match for them and {_and(theirs)[1]} for {teams[sp.other(side)]}{less_en}."
        return told_es + es, told_en + en
    there, elsewhere = int(f["there"]), int(f["elsewhere"])
    lead = {sp.YES: ("Sí", "Yes"), sp.NO: ("Decían otra cosa", "They said otherwise"), sp.HALF: ("Iban repartidas", "They were split")}[answer]
    if answer == sp.NO:
        less_es, less_en = _lighter(elsewhere, there)
        counted_es = f"{_facts(elsewhere, True)} de antes del partido {'apuntaba' if elsewhere == 1 else 'apuntaban'} a otra cosa y {_and(there)[0]} a lo que pasó{less_es}"
        counted_en = f"{_facts(elsewhere, False)} from before the match pointed elsewhere and {_and(there)[1]} to what happened{less_en}"
    else:
        less_es, less_en = _lighter(there, elsewhere) if answer == sp.YES else ("", "")
        counted_es = f"{_facts(there, True)} de antes del partido {'apuntaba' if there == 1 else 'apuntaban'} a lo que pasó y {_and(elsewhere)[0]} a otra cosa{less_es}"
        counted_en = f"{_facts(there, False)} from before the match pointed to what happened and {_and(elsewhere)[1]} elsewhere{less_en}"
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
        told = {"team": team, "minute": n["minute"], "score": _score(n["score"])}
        es.append(NOTED[n["kind"]][0].format(who=f"{name or 'un jugador'} ({team})", **told))
        en.append(NOTED[n["kind"]][1].format(who=f"{name or 'a player'} ({team})", **told))
    return (f"{NOBODY_KNOWS[0]} Queda anotado, de lo que pasó, lo que nadie mira antes de un partido: {'; '.join(es)}.",
            f"{NOBODY_KNOWS[1]} Noted, of what happened, what nobody looks at before a match: {'; '.join(en)}.")


def _inflated(f: Mapping[str, Any], teams: Mapping[str, str], answer: str) -> Pair:
    team, like = teams[f["side"]], f.get("like_it")
    if f["houses"] is None:
        es = f"No se sabe: la página le daba un {_pct(f['p'], True)} a {team} y no hay cifra de las casas para compararla."
        en = f"It is not known: the page gave {team} {_pct(f['p'], False)} and there is no figure of the houses to set it against."
    elif answer == sp.YES:
        es = f"Sí frente a las casas: la página le daba un {_pct(f['p'], True)} a {team} y las casas un {_pct(f['houses'], True)}."
        en = f"Yes next to the houses: the page gave {team} {_pct(f['p'], False)} and the houses {_pct(f['houses'], False)}."
    else:
        es = f"No frente a las casas: la página le daba un {_pct(f['p'], True)} a {team} y las casas un {_pct(f['houses'], True)}."
        en = f"Not next to the houses: the page gave {team} {_pct(f['p'], False)} and the houses {_pct(f['houses'], False)}."
    if like is not None:
        n = round(100 * like["happened"] / like["matches"])
        low = min(int(f["p"] * 10), 8) * 10
        es += f" De los equipos a los que la página dio entre el {low} y el {'100' if low == 80 else low + 10} % ganan {n} de cada 100."
        en += f" Of the teams the page gave between {low} and {'100' if low == 80 else low + 10}%, {n} in every 100 win."
    return es, en


def answered(question: Mapping[str, Any], teams: Mapping[str, str]) -> Pair:
    """What is told of a question: a fact, or that it is not known."""
    key, answer, facts = str(question["key"]), str(question["answer"]), question["facts"]
    if not facts:
        return NOBODY_KNOWS
    if key == "expulsiones":
        return _sent_off(facts, teams)
    if key == "bajas":
        return _missing(facts, teams)
    if key == "gol_temprano":
        return _early_goal(facts, teams, answer)
    if key == "domino":
        return _dominated(facts)
    if key == "pocas_ocasiones":
        return _few_chances(facts, teams, answer)
    if key == "senales":
        return _signs(facts, teams, answer)
    return _inflated(facts, teams, answer) if key == "cifra_inflada" else _variable(facts, teams)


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


STATED: Final[Mapping[str, tuple[str, Mapping[str, str], float | None]]] = {
    "1X2": ("1X2", {"Home": "home", "Draw": "draw", "Away": "away"}, None), "OU": ("OU", {"Over": "over", "Under": "under"}, 2.5), "BTTS": ("BTTS", {"Yes": "yes", "No": "no"}, None)}
"""A stated selection as ``thing`` takes it."""


def least(kept: Mapping[str, Any], teams: Mapping[str, str]) -> Pair:
    """Of what happened, what the page gave least (``surprise.least``), named."""
    market, outcomes, line = STATED[kept["market"]]
    return thing(market, outcomes[kept["selection"]], line, teams)


def was(market: str, found: str | int, teams: Mapping[str, str]) -> Pair:
    """What there was of it: «ganó Preston», «15 córners»."""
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


__all__ = ["ASKED", "NOBODY_KNOWS", "SEEN", "UNPROVEN", "answered", "causal", "least", "supposed", "thing", "was"]
