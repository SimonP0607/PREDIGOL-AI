"""The Monday report in words, in the two languages (IA-674), and the message the owner gets. Pure.

Every sentence says what was said and what happened, with its sample beside it, and none says why (his first rule: ``say.causal``). The rung of the ladder is said by its name."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, timedelta
from typing import Any, Final

from fbi.api.services.aftermath.say import Pair
from fbi.picks.ideas.words import num

RUNGS: Final[Mapping[str, Pair]] = {
    "observacion": ("Observación", "Observation"), "se_repite": ("Se repite", "It repeats"), "no_se_repite": ("No se repitió", "It did not repeat"),
    "hipotesis": ("Hipótesis con su prueba escrita", "Hypothesis with its test written"), "prueba": ("Prueba terminada", "Test finished"),
    "adelante": ("Prueba hacia adelante", "Forward test"), "su_si": ("Espera su sí", "Waits for the owner"), "publicado": ("Publicado", "Published"), "seguimiento": ("Seguimiento", "Follow-up")}
FOLLOWS: Final[Mapping[str, Pair]] = {
    "observacion": ("Se mira una sola vez más, con partidos nuevos.", "It is looked at only once more, with new matches."),
    "se_repite": ("Ya se vio en partidos distintos. Sigue escribir la hipótesis con su prueba, antes de mirar más datos.",
                  "It has been seen in different matches. The hypothesis comes next, written with its test before looking at more data."),
    "no_se_repite": ("Queda cerrada: en partidos nuevos no volvió a pasar.", "It is closed: it did not happen again in new matches."),
    "seguimiento": ("La página usa la cifra anterior mientras otra pasa la prueba.", "The page uses the earlier figure while another one passes the test.")}
THINGS: Final[Mapping[str, Pair]] = {
    "1X2": ("al resultado más probable", "the likeliest result"), "OU": ("a los goles que anunciaba", "the goals it told of"), "BTTS": ("a que marcaran los dos, o a que no", "both sides scoring, or to not both"),
    "corners": ("a los córners que anunciaba", "the corners it told of"), "cards": ("a las tarjetas que anunciaba", "the cards it told of"),
    "goals_1h": ("a los goles de antes del descanso", "the goals before half-time")}
KINDS: Final = ("tramo", "liga", "idea", "once", "cronica", "inesperado")
"""The six questions, in the order they are told."""
MADE: Final[Mapping[str, Pair]] = {
    "alineacion:con": ("escrita con la alineación oficial", "written with the official line-ups in"),
    "alineacion:sin": ("escrita antes de la alineación oficial", "written before the official line-ups"),
    "noticias:con": ("con noticias del partido", "with news of the match"), "noticias:sin": ("sin noticias del partido", "without news of the match"),
    "autor:modelo": ("escrita por el modelo de lenguaje", "written by the language model"), "autor:codigo": ("escrita por reglas", "written by rules")}
"""How a chronicle had been made."""
NAMELESS: Final[Pair] = ("—", "—")
NAMED: Final[Mapping[str, Pair]] = {
    "1X2": ("Resultado", "Result"), "OU": ("Goles", "Goals"), "BTTS": ("Marcan los dos, o no", "Both to score, or not"), "corners": ("Córners", "Corners"), "cards": ("Tarjetas", "Cards"),
    "goals_1h": ("Goles antes del descanso", "Goals before half-time")}
IDEAS: Final[Mapping[str, Pair]] = {
    "superior": ("de que un equipo era mejor", "one side being better"), "abierto": ("de un partido con más de dos goles", "a match with more than two goals"),
    "cerrado": ("de un partido con menos de tres goles", "a match with fewer than three goals")}
FACTS: Final[Mapping[str, Pair]] = {
    "resultado:form_good": ("llegar con muchos puntos en sus últimos partidos", "arriving with many points from their last matches"),
    "resultado:form_bad": ("que el rival llegue con pocos puntos", "rivals arriving with few points"),
    "resultado:ground_good": ("ser fuerte en casa, o fuera", "being strong at home, or away"), "resultado:ground_bad": ("que el rival sea flojo en ese lado", "rivals who are weak on that side"),
    "resultado:unbeaten": ("llevar varios partidos sin perder", "a run without defeat"), "resultado:winless": ("que el rival lleve varios sin ganar", "rivals on a run without a win"),
    "resultado:similar_good": ("que le vaya bien contra rivales parecidos", "doing well against similar rivals"),
    "resultado:similar_bad": ("que al rival le vaya mal contra equipos parecidos", "rivals who do badly against similar sides"),
    "resultado:table_gap": ("la ventaja en la tabla", "the gap in the table"), "resultado:chances_ahead": ("crear más ocasiones y conceder menos", "making more chances and allowing fewer"),
    "resultado:shots_ahead": ("tirar más al arco y recibir menos", "more shots on target and fewer faced"),
    "resultado:stands_out": ("ser el primero o el último de su liga en algo", "being first or last of their league in something"),
    "resultado:met_won": ("haber ganado los enfrentamientos entre los dos", "having won the meetings of the two"),
    "resultado:settled": ("que el rival ya no se juegue nada", "rivals with nothing left to play for"), "resultado:draw_enough": ("que a uno le baste con empatar", "a draw being enough for one"),
    "resultado:tie_ahead": ("llegar con ventaja de la ida", "arriving ahead from the first leg"), "resultado:not_starting": ("que no salga un jugador clave del rival", "a key man of the rivals not starting"),
    "resultado:absent": ("las bajas del rival", "the men their rivals miss"),
    "goles:goals_seen": ("los goles de sus últimos partidos", "the goals of their last matches"), "goles:both_scored": ("que marcaran los dos, o no, en sus últimos partidos", "both sides scoring, or not, in "
                                                                                                                    "their last matches"),
    "goles:chances_total": ("las ocasiones de los partidos de los dos", "the chances in the matches of the two"), "goles:shots_total": ("los tiros de los partidos de los dos", "the shots in the matches of "
                                                                                                                                  "the two"),
    "goles:met_goals": ("los goles de sus enfrentamientos", "the goals of their meetings"), "goles:stands_out": ("ser el primero o el último de su liga en goles", "being first or last of their league in goals"),
    "goles:both_fear": ("que los dos peleen por no descender", "both fighting relegation"), "goles:needs_win": ("que a uno solo le sirva ganar", "only a win being enough for one"),
    "goles:draw_enough": ("que a uno le baste con empatar, para los goles", "a draw being enough for one, for the goals"), "goles:tie_behind": ("ir abajo en la serie", "being behind in the tie"),
    "goles:keeper_out": ("que falte el arquero titular", "the first-choice goalkeeper missing"), "goles:scorer_out": ("que falte el goleador", "the top scorer missing"),
    "goles:not_starting": ("que no salga un jugador clave, para los goles", "a key man not starting, for the goals")}
"""Each class of fact of the reading (``facts.kind``), as it is called in a sentence."""
MONTHS: Final = (("enero", "January"), ("febrero", "February"), ("marzo", "March"), ("abril", "April"), ("mayo", "May"), ("junio", "June"), ("julio", "July"), ("agosto", "August"),
                 ("septiembre", "September"), ("octubre", "October"), ("noviembre", "November"), ("diciembre", "December"))


def _hundred(p: float) -> Pair:
    return num(round(100 * p, 1), True), num(round(100 * p, 1), False)


def _count(n: int, spanish: bool) -> str:
    return f"{n:,}".replace(",", "." if spanish else ",")


def sample(matches: int) -> Pair:
    return f"{_count(matches, True)} {'partido' if matches == 1 else 'partidos'}", f"{_count(matches, False)} {'match' if matches == 1 else 'matches'}"


def follows(rung: str) -> Pair:
    return FOLLOWS[rung]


def _edges(text: str) -> tuple[int, int]:
    low, high = text.split("-")
    return int(low), int(high)


def _between(text: str) -> Pair:
    low, high = _edges(text)
    if low == 0:
        return f"menos de {high} %", f"under {high}%"
    return (f"{low} % o más", f"{low}% or more") if high == 100 else (f"entre {low} y {high} %", f"between {low} and {high}%")


def place(key: str) -> tuple[int, int]:
    """Where a group stands among the ones of its question: the things in the order the page tells them, and each from its lowest band up."""
    kind, _, rest = key.partition(":")
    if kind == "tramo":
        market, _, edges = rest.partition(":")
        return list(THINGS).index(market), _edges(edges)[0]
    if kind == "idea":
        idea, _, reasons = rest.partition(":")
        return list(IDEAS).index(idea), int(reasons != "con")
    if kind == "cronica":
        return 0, 1 + list(MADE).index(rest) if rest else 0
    return 0, _edges(rest)[0] if kind == "once" else 0


def name(key: str, names: Mapping[int, Pair]) -> Pair:
    """A group by its name: «Resultado, entre 60 y 70 %»."""
    kind, _, rest = key.partition(":")
    if kind == "tramo":
        market, _, edges = rest.partition(":")
        return f"{NAMED[market][0]}, {_between(edges)[0]}", f"{NAMED[market][1]}, {_between(edges)[1]}"
    if kind == "liga":
        return names.get(int(rest), NAMELESS)
    if kind == "idea":
        idea, _, reasons = rest.partition(":")
        with_es, with_en = ("con dos hechos o más", "with two facts or more") if reasons == "con" else ("sin dos hechos", "without two facts")
        return f"La lectura, {with_es} a favor {IDEAS[idea][0]}", f"The reading, {with_en} for {IDEAS[idea][1]}"
    if kind == "once":
        return f"Titulares esperados, {_between(rest)[0]}", f"Expected starters, {_between(rest)[1]}"
    if kind == "cronica":
        es, en = MADE[rest] if rest else ("", "")
        return f"Lo que anunció la crónica {es}".rstrip(), f"What the chronicle {en} announced".replace("  ", " ")
    return "Partidos inesperados", "Unexpected matches"


def group(key: str, figures: Mapping[str, Any], names: Mapping[int, Pair]) -> Pair:
    """What was said of a group and what happened."""
    (said_es, said_en), (was_es, was_en) = _hundred(figures["said"]), _hundred(figures["happened"])
    kind, _, rest = key.partition(":")
    tail = f"pasó {was_es} de cada 100 veces; decía {said_es}.", f"it happened {was_en} times in 100; it said {said_en}."
    if kind == "tramo":
        market, _, edges = rest.partition(":")
        (thing_es, thing_en), (between_es, between_en) = THINGS[market], _between(edges)
        return f"Cuando la página daba {between_es} {thing_es}, {tail[0]}", f"When the page gave {between_en} to {thing_en}, {tail[1]}"
    if kind == "liga":
        league_es, league_en = names.get(int(rest), NAMELESS)
        return f"En {league_es}, lo que la página daba por más probable {tail[0]}", f"In {league_en}, what the page saw likeliest: {tail[1]}"
    if kind == "idea":
        idea, _, reasons = rest.partition(":")
        es, en = IDEAS[idea]
        with_es, with_en = ("tenía dos hechos o más", "had two facts or more") if reasons == "con" else ("no tenía dos hechos", "did not have two facts")
        return (f"Cuando la lectura {with_es} a favor {es}, pasó {was_es} de cada 100 veces; la cifra de la página decía {said_es}.",
                f"When the reading {with_en} for {en}, it happened {was_en} times in 100; the page's figure said {said_en}.")
    if kind == "once":
        es, en = _between(rest)
        return (f"De los jugadores a los que nuestra cuenta de la víspera daba {es} de ser titulares, lo fueron {was_es} de cada 100; decía {said_es}.",
                f"Of the players our estimate of the day before gave {en} of starting, {was_en} in 100 did; it said {said_en}.")
    if kind == "cronica":
        es, en = name(key, names)
        return f"{es} {tail[0]}", f"{en}: {tail[1]}"
    return (f"Fueron inesperados {was_es} de cada 100 partidos; lo normal son {said_es}.", f"{was_en} matches in 100 were unexpected; {said_en} are usual.")


ANSWERS: Final[Mapping[str, Pair]] = {
    "dice_mas": ("Dice algo más que la cifra", "It says more than the figure"), "no_anade": ("No añade nada", "It adds nothing"),
    "al_reves": ("Pasa menos de lo que decía la cifra", "It happens less than the figure said"), "sin_respuesta": ("Todavía no se sabe", "It is not known yet")}


def facts(look: Mapping[str, Any]) -> Pair:
    """What a look at the facts of the reading answered: which say more than the page's figure, which add nothing, which happen less than it said and of how many it is not known."""
    of: dict[str, list[Pair]] = {"dice_mas": [], "no_anade": [], "al_reves": [], "sin_respuesta": []}
    for r in look["rows"]:
        of[r["answer"]].append(FACTS.get(r["key"], (r["key"], r["key"])))
    kinds, unknown = len(look["rows"]) + len(look["few"]), len(of["sin_respuesta"]) + len(look["few"])
    es, en = [], []
    for name, (one_es, many_es), (one_en, many_en) in (
            ("dice_mas", ("dice algo que la cifra de la página no decía ya", "dicen algo que la cifra de la página no decía ya"),
             ("says something the page's figure did not say already", "say something the page's figure did not say already")),
            ("no_anade", ("no añade nada", "no añaden nada"), ("adds nothing", "add nothing")),
            ("al_reves", ("pasa menos de lo que decía la cifra", "pasan menos de lo que decía la cifra"), ("happens less than the figure said", "happen less than the figure said"))):
        told = of[name]
        if told:
            es.append(f"{len(told)} {one_es if len(told) == 1 else many_es} ({_listed([w[0] for w in told], 'y')})")
            en.append(f"{len(told)} {one_en if len(told) == 1 else many_en} ({_listed([w[1] for w in told], 'and')})")
    if unknown:
        es.append(f"de {unknown} todavía no se sabe")
        en.append(f"of {unknown} it is not known yet")
    return (f"De las {kinds} clases de hechos que la lectura usa a favor de una idea, {'; '.join(es)}.", f"Of the {kinds} kinds of fact the reading uses for an idea, {'; '.join(en)}.")


def after_facts(look: Mapping[str, Any], again: bool) -> Pair:
    given = {r["answer"] for r in look["rows"]}
    if given & {"no_anade", "al_reves"}:
        return ("Sigue la propuesta para su sí: contarlos como siempre, y que dejen de sumar para un pick.", "The proposal for the owner comes next: to tell them as always, and to count them no longer for a pick.")
    if "dice_mas" in given:
        return "Sigue otra prueba: si con ellos la cifra acierta más.", "Another test comes next: whether the figure does better with them."
    return ("Se mira una vez más, con 9.000 partidos.", "It is looked at once more, with 9,000 matches.") if again else ("Queda cerrada: no se vuelve a mirar.", "It is closed: it is not looked at again.")


def both(look: Mapping[str, Any]) -> Pair:
    """What a look at both teams to score answered, with the matches where the page gave it most."""
    high = look["high"]
    told: Pair = ("", "")
    if high:
        (said_es, said_en), (was_es, was_en) = _hundred(high["said"]), _hundred(high["happened"])
        told = (f" Cuando dio 65 % o más, decía {said_es} de cada 100 y pasó {was_es}.", f" When it gave 65% or more, it said {said_en} in 100 and {was_en} happened.")
    es, en = {
        "se_propone": ("«Ambos marcan» se sigue diciendo con más seguridad de la que tiene, y la corrección escrita en diciembre lo arregla en partidos nuevos.",
                       "Both teams to score is still said with more confidence than it comes in, and the correction written in December puts it right in new matches."),
        "no_la_arregla": ("«Ambos marcan» se sigue diciendo con más seguridad de la que tiene, y la corrección escrita en diciembre no lo arregla.",
                          "Both teams to score is still said with more confidence than it comes in, and the correction written in December does not put it right."),
        "se_queda": ("«Ambos marcan» cumple en los partidos nuevos: lo que exageraba en noviembre no se repitió.",
                     "Both teams to score keeps its word in the new matches: what it exaggerated in November did not come again."),
        "sin_respuesta": ("Todavía no se sabe si «ambos marcan» se dice con más seguridad de la que tiene.", "It is not known yet whether both teams to score is said with more confidence than it comes in."),
    }[look["answer"]]
    return es + told[0], en + told[1]


def after_both(look: Mapping[str, Any]) -> Pair:
    return {
        "se_propone": ("Espera su sí para publicarse, con versión nueva.", "It waits for the owner's yes to be published, as a new version."),
        "no_la_arregla": ("Queda cerrada. Otra corrección lleva su propia prueba.", "It is closed. Another correction takes a test of its own."),
        "se_queda": ("Queda cerrada: la cifra de la página no cambia.", "It is closed: the page's figure does not change."),
        "sin_respuesta": ("Se mira una vez más, con 5.000 partidos.", "It is looked at once more, with 5,000 matches."),
    }[look["answer"]]


ANSWERED: Final[Mapping[str, tuple[Pair, Pair]]] = {
    "EXP-E1": (("En alguna clase de liga el modelo, sin leer ninguna cuota, acierta casi lo mismo que las casas.",
                "In some class of league the model, without reading any odds, does almost as well as the houses."),
               ("En ninguna clase de liga el modelo, sin leer ninguna cuota, acierta casi lo mismo que las casas.",
                "In no class of league does the model, without reading any odds, do almost as well as the houses.")),
    "EXP-E2": (("Una baja clave en la alineación oficial cambia el resultado más de lo que ya decían las cuotas de antes.",
                "A key man missing from the official line-up changes the result more than the odds of before it already said."),
               ("Una baja clave en la alineación oficial no cambia el resultado más de lo que ya decían las cuotas de antes.",
                "A key man missing from the official line-up does not change the result more than the odds of before it already said.")),
    "EXP-E3": (("En los córners o en las tarjetas el modelo, sin leer ninguna cuota, acierta casi lo mismo que las casas.",
                "On the corners or on the cards the model, without reading any odds, does almost as well as the houses."),
               ("Ni en los córners ni en las tarjetas el modelo, sin leer ninguna cuota, acierta casi lo mismo que las casas.",
                "Neither on the corners nor on the cards does the model, without reading any odds, do almost as well as the houses.")),
    "EXP-E4": (("El modelo nuevo de tarjetas acierta más que el que usa la página, en la mayoría de las ligas.", "The new model of the cards does better than the one the page uses, in most leagues."),
               ("El modelo nuevo de tarjetas no acierta más que el que usa la página.", "The new model of the cards does no better than the one the page uses.")),
    "EXP-E5": (("Contar con el marcador del descanso acerca la cifra de la segunda mitad a la de las casas.", "Counting on the score at half-time brings the figure of the second half close to the houses'."),
               ("Contar con el marcador del descanso no acerca la cifra de la segunda mitad a la de las casas.",
                "Counting on the score at half-time does not bring the figure of the second half close to the houses'.")),
    "EXP-E6": (("Después de una racha de diez partidos, las cuotas de goles se equivocan siempre hacia el mismo lado.", "After a run of ten matches the odds on goals are always wrong on the same side."),
               ("Después de una racha de diez partidos, las cuotas de goles no se equivocan más de lo normal.", "After a run of ten matches the odds on goals are no more wrong than usual.")),
    "EXP-E9": (("Los picks que la revisión marca con alguna de sus seis señales acaban con peor precio que los demás de su día.",
                "The picks the review marks with one of its six signals end at a worse price than the others of their day."),
               ("Los picks que la revisión marca con alguna de sus seis señales no acaban con peor precio que los demás de su día.",
                "The picks the review marks with one of its six signals do not end at a worse price than the others of their day.")),
    "EXP-E10": (("Contar los titulares que faltan sin aviso mejora la cifra del resultado en esos partidos.", "Counting the regulars who are missing without notice improves the figure of the result in those matches."),
                ("Contar los titulares que faltan sin aviso no mejora la cifra del resultado en esos partidos.",
                 "Counting the regulars who are missing without notice does not improve the figure of the result in those matches.")),
    "EXP-E11": (("Cuando el modelo se aleja mucho de las cuotas en pocos goles o en que no marquen los dos, quedarse a medio camino acierta más que la cifra publicada.",
                 "When the model is far from the odds on few goals or on not both scoring, staying halfway does better than the published figure."),
                ("Cuando el modelo se aleja mucho de las cuotas en pocos goles o en que no marquen los dos, quedarse a medio camino no acierta más que la cifra publicada.",
                 "When the model is far from the odds on few goals or on not both scoring, staying halfway does no better than the published figure."))}
"""What each test of the plan answers when it meets what it asked and when it does not (``exp_protocol``: its pass rule and its reject rule), in the words of somebody who has not read it
(IA-707). EXP-E7 and EXP-E8 describe and have no such answer."""


def verdict(experiment: str, title: str, passed: bool) -> Pair:
    """What a test answered; one nobody has put in words is told by its title."""
    if (told := ANSWERED.get(experiment)) is not None:
        return told[0 if passed else 1]
    return (f"«{title}»: {'cumplió' if passed else 'no cumplió'} lo que pedía su prueba.", f"«{title}»: it {'met' if passed else 'did not meet'} what its test asked.")


def of_the_test(matches: int) -> Pair:
    """The matches behind a test (IA-688: whatever it counts), which was written before looking at them."""
    es, en = sample(matches)
    return f"{es}, con la prueba escrita antes de mirarlos", f"{en}, with the test written before looking at them"


def after_verdict(passed: bool) -> Pair:
    return ("Sigue la propuesta para su sí.", "The proposal for the owner comes next.") if passed else (
        "La página sigue igual. Se vuelve a mirar solo con datos nuevos.", "The page stays as it is. It is looked at again only with new data.")


def withdrawn(market: str, said: float, happened: float, off: bool) -> Pair:
    """A correction the alarm withdrew, and what it showed."""
    (said_es, said_en), (was_es, was_en) = _hundred(said), _hundred(happened)
    name_es, name_en = {"1X2": ("del resultado", "of the result"), "OU": ("de los goles", "of the goals"), "BTTS": ("de ambos marcan", "of both to score"), "DC": ("de la doble oportunidad", "of the double chance"),
                        "AH": ("del hándicap", "of the handicap")}.get(market, (f"de {market}", f"of {market}"))
    why = ("se apartaba de lo que pasó más de lo que da el azar", "it was further from what happened than chance gives") if off else (
        "acertaba menos que la cifra que corregía", "it did worse than the figure it corrected")
    return (f"La alarma retiró una corrección {name_es}: {why[0]} (decía {said_es} de cada 100 y pasó {was_es}).",
            f"The alarm withdrew a correction {name_en}: {why[1]} (it said {said_en} in 100 and {was_en} happened).")


def _day(d: date) -> Pair:
    es, en = MONTHS[d.month - 1]
    return f"{d.day} de {es}", f"{d.day} {en}"


def head(content: Mapping[str, Any]) -> Pair:
    """The week, how many matches had their account and how many were unexpected."""
    monday, a = date.fromisoformat(content["week"]), content["accounts"]
    first, last = _day(monday - timedelta(days=8)), _day(monday - timedelta(days=2))
    es, en = f"Del {first[0]} al {last[0]}: {sample(a['matches'])[0]} con cuenta", f"From {first[1]} to {last[1]}: {sample(a['matches'])[1]} with an account"
    if a["with_figures"]:
        share, usual = _hundred(a["unexpected"] / a["with_figures"]), _hundred(a["usual"])
        es += f"; {a['unexpected']} {'inesperado' if a['unexpected'] == 1 else 'inesperados'} ({share[0]} de cada 100; lo normal son {usual[0]})"
        en += f"; {a['unexpected']} unexpected ({share[1]} in 100; {usual[1]} are usual)"
    return f"{es}.", f"{en}."


NOTHING: Final[Pair] = ("Esta semana no hay nada que concluir: ninguna diferencia pasa de lo que da el azar.", "There is nothing to conclude this week: no difference is more than chance gives.")
_MOVING: Final[tuple[tuple[str, Pair, Pair], ...]] = (
    ("waiting", ("una observación espera partidos nuevos para mirarse otra vez", "{n} observaciones esperan partidos nuevos para mirarse otra vez"),
     ("one observation waits for new matches to be looked at again", "{n} observations wait for new matches to be looked at again")),
    ("in_test", ("una hipótesis está en prueba o en cola", "{n} hipótesis están en prueba o en cola"), ("one hypothesis is being tested or queued", "{n} hypotheses are being tested or queued")),
    ("without_test", ("una espera muestra o su prueba escrita", "{n} esperan muestra o su prueba escrita"), ("one waits for its sample or its test", "{n} wait for their sample or their test")),
    ("archived", ("la regla archivó una hipótesis", "la regla archivó {n} hipótesis"), ("the rule put one hypothesis away", "the rule put {n} hypotheses away")),
    ("no_sample", ("una prueba corrió y aún no tiene muestra", "{n} pruebas corrieron y aún no tienen muestra"), ("one test ran without enough sample yet", "{n} tests ran without enough sample yet")),
    ("his_yes", ("un cambio espera su sí", "{n} cambios esperan su sí"), ("one change waits for the owner", "{n} changes wait for the owner")),
    ("held_back", ("una conclusión más queda para el lunes que viene", "{n} conclusiones más quedan para el lunes que viene"),
     ("one more conclusion is left for next Monday", "{n} more conclusions are left for next Monday")))


def moving(content: Mapping[str, Any]) -> Pair | None:
    """What is on its way, in a line; None when nothing is."""
    c = content["counts"]
    many = {"waiting": len(content["waiting"]), "in_test": c.get("in_test", 0), "without_test": c.get("waiting", 0), "archived": c.get("archived", 0),
            "no_sample": content["tests_without_sample"], "his_yes": c.get("his_yes", 0), "held_back": len(content["held_back"])}
    told = [tuple((one if many[key] == 1 else more).format(n=many[key]) for one, more in (es, en)) for key, es, en in _MOVING if many[key]]
    return (f"En camino: {_listed([t[0] for t in told], 'y')}.", f"On its way: {_listed([t[1] for t in told], 'and')}.") if told else None


def _listed(parts: Sequence[str], last: str) -> str:
    return parts[0] if len(parts) == 1 else f"{', '.join(parts[:-1])} {last} {parts[-1]}"


def message(content: Mapping[str, Any]) -> tuple[str, str]:
    """The title and the text the owner gets, in Spanish: the week, the conclusions with their rung, their sample and what comes next, and what is on its way."""
    lines = [head(content)[0]]
    for i, c in enumerate(content["conclusions"], start=1):
        lines += ["", f"{i}. {RUNGS[c['rung']][0]}. {c['es']} ({c['sample_es']}.) {c['next_es']}"]
    if not content["conclusions"]:
        lines += ["", NOTHING[0]]
    tail = moving(content)
    return "Informe de aprendizaje de la semana", "\n".join([*lines, *(["", tail[0]] if tail else [])])


__all__ = ["ANSWERS", "FACTS", "FOLLOWS", "IDEAS", "KINDS", "MADE", "NAMED", "NOTHING", "RUNGS", "THINGS", "after_both", "after_facts", "after_verdict", "both", "facts", "follows", "group", "head", "message", "moving", "name", "place",
           "sample", "verdict", "withdrawn"]
