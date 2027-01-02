"""The words of what the Monday report asks of the matches themselves and not of their accounts (IA-724): the tests that wait for a sample, and the risks of a pick. Pure.

In the two languages, each with its sample beside it, and none says why (``say.causal``). A test is told by what it found out and not by its name: nobody has to know its protocol."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

from fbi.api.services.aftermath.say import Pair

MATCH: Final[tuple[Pair, Pair]] = (("partido", "match"), ("partidos", "matches"))
PICK: Final[tuple[Pair, Pair]] = (("pick", "pick"), ("picks", "picks"))
SELECTION: Final[tuple[Pair, Pair]] = (("selección", "selection"), ("selecciones", "selections"))
PARLAY: Final[tuple[Pair, Pair]] = (("parlay", "parlay"), ("parlays", "parlays"))
"""What a test counts: one of them, and many."""


@dataclass(frozen=True, slots=True)
class Told:
    name: Pair
    asks: Pair
    """«si la cifra acierta más…»: what nobody knows while it has no answer."""
    passed: Pair
    then: Pair
    failed: Pair
    otherwise: Pair
    unit: tuple[Pair, Pair]
    his: bool
    """What passes waits for the owner's yes, and is told first."""


_UNITS: Final[Pair] = ("Es una de las tres pruebas para proponerle las unidades.", "It is one of the three tests before the units are proposed.")
TESTS: Final[Mapping[str, Told]] = {
    "SA-IA715-HORA": Told(
        ("La cifra con las cuotas de última hora", "The figure with the odds of the last hour"),
        ("si la cifra de la página acierta más con las cuotas de última hora", "whether the page's figure does better with the odds of the last hour"),
        ("Con las cuotas de última hora la cifra de la página acierta más en quién gana, y en los goles no empeora.",
         "With the odds of the last hour the page's figure does better on who wins, and no worse on the goals."),
        ("Espera su sí para publicarse.", "It waits for the owner's yes to be published."),
        ("Con las cuotas de última hora la cifra de la página no acierta más en quién gana.", "With the odds of the last hour the page's figure does no better on who wins."),
        ("La página se queda como está.", "The page stays as it is."), MATCH, True),
    "SA-IA712-IDEAS2": Told(
        ("Los picks de la lectura", "The picks of the reading"), ("si los picks de la lectura cumplen", "whether the picks of the reading keep their word"),
        ("Los picks de la lectura cumplen: pasa lo que decimos, y la cuota a la que se dan vale al cierre lo que se pagó.",
         "The picks of the reading keep their word: what we say happens, and the price they are given at is worth at the close what was paid."),
        ("Siguen su revisión y su sí para que los vea un lector.", "The owner's review and his yes come next, for a reader to see them."),
        ("Los picks de la lectura no cumplen", "The picks of the reading do not keep their word"),
        ("Siguen solo en su vista. Otra regla lleva su propia prueba.", "They stay in his view alone. Another rule takes a test of its own."), PICK, True),
    "SA-IA636-COUNTS": Told(
        ("Los picks de córners, tarjetas y tiros", "The picks of corners, cards and shots"),
        ("si los picks de córners, tarjetas y tiros cumplen", "whether the picks of corners, cards and shots keep their word"),
        ("Los picks de córners, tarjetas y tiros cumplen: pasa lo que decimos, y la cuota a la que se dan vale al cierre lo que se pagó.",
         "The picks of corners, cards and shots keep their word: what we say happens, and the price they are given at is worth at the close what was paid."),
        ("Para un lector falta firmar la cifra de cada mercado, y su sí.", "For a reader the figure of each market has still to be signed, and the owner has to say yes."),
        ("Los picks de córners, tarjetas y tiros no cumplen", "The picks of corners, cards and shots do not keep their word"),
        ("Siguen en evaluación. Otra regla lleva su propia prueba.", "They stay in evaluation. Another rule takes a test of its own."), PICK, True),
    "SA-IA598-COUNTS": Told(
        ("Las cuotas de córners, tarjetas y tiros de un día antes", "The prices of corners, cards and shots a day before"),
        ("si las cuotas de córners, tarjetas y tiros que elegimos un día antes ganan más de lo que decían las casas",
         "whether the prices of corners, cards and shots we choose a day before win more than the houses said"),
        ("Las cuotas de córners, tarjetas y tiros que elegimos un día antes ganan más de lo que decían las casas.",
         "The prices of corners, cards and shots we choose a day before win more than the houses said."),
        ("Espera su sí para que puedan ser su pick del día.", "It waits for the owner's yes, for them to be his pick of the day."),
        ("Las cuotas de córners, tarjetas y tiros que elegimos un día antes no ganan más de lo que decían las casas.",
         "The prices of corners, cards and shots we choose a day before win no more than the houses said."),
        ("La regla no se usa.", "The rule is not used."), MATCH, True),
    "SA-IA722-PRECIO": Told(
        ("Lo que paga la cuota", "What the price pays"), ("si la cuota que paga más que las casas sigue dejando más", "whether the price that pays more than the houses goes on leaving more"),
        ("La cuota que paga más que las casas sigue dejando más en partidos nuevos.", "The price that pays more than the houses goes on leaving more in new matches."), _UNITS,
        ("La cuota que paga más que las casas no deja más en partidos nuevos.", "The price that pays more than the houses leaves no more in new matches."),
        ("La unidad deja de salir del precio. Otra regla lleva su propia prueba.", "The unit stops coming from the price. Another rule takes a test of its own."), SELECTION, False),
    "SA-IA722-RAZONES": Told(
        ("Lo que la lectura le añade a la cuota", "What the reading adds to the price"),
        ("si en los picks las casas acaban acercándose a nuestra cifra más que en lo demás", "whether on the picks the houses end up coming closer to our figure than on the rest"),
        ("En los picks, las casas acaban acercándose a nuestra cifra más que en lo demás.", "On the picks, the houses end up coming closer to our figure than on the rest."),
        ("Sigue una regla de la unidad en que nuestra cifra pese más, con su propia prueba.", "A rule of the unit where our figure weighs more comes next, with a test of its own."),
        ("En los picks, las casas no acaban acercándose a nuestra cifra más que en lo demás.", "On the picks, the houses do not end up coming closer to our figure than on the rest."),
        ("Nuestra cifra sigue contando lo mismo en la unidad.", "Our figure goes on counting the same in the unit."), PICK, False),
    "SA-IA722-UNITS": Told(
        ("Repartir 1, 0,5 y 0,25 unidades", "Sharing out 1, 0.5 and 0.25 units"),
        ("si repartir 1, 0,5 y 0,25 unidades deja al menos lo mismo que poner siempre una", "whether sharing out 1, 0.5 and 0.25 units leaves at least what always one leaves"),
        ("Repartir 1, 0,5 y 0,25 unidades no deja 4 menos de cada 100 puestas que poner siempre una.", "Sharing out 1, 0.5 and 0.25 units does not leave 4 less of every 100 staked than always one."),
        _UNITS, ("Repartir 1, 0,5 y 0,25 unidades deja menos que poner siempre una.", "Sharing out 1, 0.5 and 0.25 units leaves less than always one."),
        ("Las unidades no se proponen para los lectores.", "The units are not proposed for the readers."), PICK, False),
    "SA-IA726-PARLAYS": Told(
        ("Los parlays de la lectura", "The parlays of the reading"), ("si los parlays de la lectura se ganan tan seguido como decimos", "whether the parlays of the reading are won as often as we say"),
        ("Los parlays de la lectura se ganan tan seguido como decimos, con 2 puntos de diferencia como mucho.", "The parlays of the reading are won as often as we say, within 2 points."),
        ("Es lo que pidió para enseñar parlays: espera su sí para que los vea un lector.", "It is what the owner asked for before showing parlays: it waits for his yes, for a reader to see them."),
        ("Los parlays de la lectura no se ganan tan seguido como decimos.", "The parlays of the reading are not won as often as we say."),
        ("Siguen solo en su vista. Otra forma de armarlos lleva su propia prueba.", "They stay in his view alone. Another way of making them takes a test of its own."), PARLAY, True),
    "SA-IA731-JUNTAS": Told(
        ("Varias cosas de un mismo partido", "Several things of one match"),
        ("si varias cosas de un mismo partido se dan juntas tan seguido como dice Mi parlay", "whether several things of one match come in together as often as My parlay says"),
        ("Varias cosas de un mismo partido se dan juntas tan seguido como dice Mi parlay, con 2 puntos de diferencia como mucho.",
         "Several things of one match come in together as often as My parlay says, within 2 points."),
        ("Mi parlay sigue igual.", "My parlay stays as it is."),
        ("Varias cosas de un mismo partido no se dan juntas tan seguido como dice Mi parlay.", "Several things of one match do not come in together as often as My parlay says."),
        ("La ven los lectores: hay que corregir la cuenta.", "The readers see it: the count has to be put right."), MATCH, False)}
"""Each test by its protocol (``scripts.forward_tests``)."""
OWN: Final[Mapping[str, Pair]] = {"SA-IA675-HECHOS": ("Los hechos de la lectura", "The facts of the reading"), "SA-IA682-AMBOS": ("Ambos marcan", "Both teams to score")}
"""The two the report makes out of its accounts, as they are called in the list of the tests."""
STATES: Final[Mapping[str, Pair]] = {"en_marcha": ("En marcha", "Under way"), "pasa": ("Pasó", "Passed"), "no_pasa": ("No pasó", "Did not pass"), "sin_respuesta": ("Sin respuesta", "No answer"),
                                     "contestada": ("Contestada", "Answered")}


def count(n: int, spanish: bool) -> str:
    return f"{n:,}".replace(",", "." if spanish else ",")


def many(n: int, unit: tuple[Pair, Pair]) -> Pair:
    es, en = unit[0 if n == 1 else 1]
    return f"{count(n, True)} {es}", f"{count(n, False)} {en}"


def listed(parts: Sequence[str], last: str) -> str:
    return parts[0] if len(parts) == 1 else f"{', '.join(parts[:-1])} {last} {parts[-1]}"


def name(protocol: str) -> Pair:
    return OWN[protocol] if protocol in OWN else TESTS[protocol].name


def unit(protocol: str) -> tuple[Pair, Pair]:
    return MATCH if protocol in OWN else TESTS[protocol].unit


def how_far(row: Mapping[str, Any]) -> Pair:
    """«116 de 400 partidos»; of one that has them and not the days it asks for, the days: «1.240 partidos, en 9 de los 14 días que pide»; and of one that answered, of how many it was."""
    have, asked, of = int(row["have"]), int(row["asked"]), unit(row["protocol"])
    if row["state"] != "en_marcha":
        return many(asked, of)
    if have >= asked and row["asked_days"] is not None and row["days"] < row["asked_days"]:
        (es, en), days, whole = many(have, of), row["days"], row["asked_days"]
        return f"{es}, en {days} de los {whole} días que pide", f"{en}, in {days} of the {whole} days it asks for"
    es, en = many(asked, of)
    return f"{count(have, True)} de {es}", f"{count(have, False)} of {en}"


def _short(answer: Mapping[str, Any]) -> Pair | None:
    """Which of the two things a pick promises did not hold; None for a test that promises one."""
    told = [words for key, words in (("difference_95", ("pasa menos de lo que decimos", "less happens than we say")),
                                     ("value_at_close_95", ("la cuota a la que se dan vale menos al cierre", "the price they are given at is worth less at the close"))) if (answer.get(key) or (0, 0))[1] < 0]
    return None if not told else (listed([w[0] for w in told], "y"), listed([w[1] for w in told], "and"))


def test(row: Mapping[str, Any]) -> Pair:
    """What a test answered. ``row``: where it stands, with its answer (``scripts.forward_tests.ask``)."""
    told, answer = TESTS[row["protocol"]], row["answer"]
    if answer["verdict"] == "pasa":
        return told.passed
    if answer["verdict"] == "no_pasa":
        es, en = told.failed
        short = _short(answer)
        return (f"{es}: {short[0]}.", f"{en}: {short[1]}.") if short else told.failed
    (es, en), sample = told.asks, many(int(answer["n"]), told.unit)
    return (f"Todavía no se sabe {es}.", f"It is not known yet {en}.") if row["state"] == "en_marcha" else (f"Ni con {sample[0]} se sabe {es}.", f"Not even with {sample[1]} is it known {en}.")


def after(row: Mapping[str, Any]) -> Pair:
    """What comes next."""
    told, verdict = TESTS[row["protocol"]], row["answer"]["verdict"]
    if verdict == "pasa":
        return told.then
    if verdict == "no_pasa":
        return told.otherwise
    es, en = many(int(row["asked"]), told.unit)
    return (f"Se mira una sola vez más, con {es}.", f"It is looked at only once more, with {en}.") if row["state"] == "en_marcha" else ("Queda cerrada: todo sigue igual.", "It is closed: everything stays the same.")


def sample(row: Mapping[str, Any]) -> Pair:
    es, en = many(int(row["answer"]["n"]), TESTS[row["protocol"]].unit)
    return f"{es}, con la prueba escrita antes de mirarlos" if TESTS[row["protocol"]].unit is not SELECTION else f"{es}, con la prueba escrita antes de mirarlas", f"{en}, with the test written before looking at them"


# ── the risks of a pick ─────────────────────────────────────────────────────────────────────

RISKS: Final[Mapping[str, tuple[Pair, Pair]]] = {
    "data_grade": (("Calidad de los datos", "Quality of the data"), ("datos de la competición sin la nota más alta", "data of the competition below the top grade")),
    "few_stats": (("Calidad de los datos", "Quality of the data"), ("menos de ocho partidos con estadística", "fewer than eight matches with statistics")),
    "season_start": (("Calidad de los datos", "Quality of the data"), ("principio de temporada", "the start of a season")),
    "old_figure": (("Antigüedad", "Age"), ("cifra de más de 12 horas", "a figure over 12 hours old")),
    "few_houses": (("Mercado", "Market"), ("de tres a cinco casas", "three to five houses")),
    "houses_apart": (("Mercado", "Market"), ("casas que no coinciden", "houses that do not agree")),
    "high_margin": (("Mercado", "Market"), ("margen alto de las casas", "a high margin of the houses")),
    "price_rising": (("Mercado", "Market"), ("cuota que viene subiendo", "a price that has been rising")),
    "over_houses": (("Calibración", "Calibration"), ("nuestra cifra tres puntos o más sobre las casas", "our figure three points or more over the houses")),
    "models_apart": (("Calibración", "Calibration"), ("modelos que no coinciden", "models that do not agree")),
    "league_missing": (("Calibración", "Calibration"), ("liga en la que veníamos fallando", "a league where we had been missing")),
    "own_absence": (("Noticias", "News"), ("baja de peso en su equipo", "a weighty man out on its own side")),
    "rival_absence": (("Noticias", "News"), ("baja de peso solo en el rival", "a weighty man out on the rival side alone")),
    "rumours": (("Contradicciones", "Contradictions"), ("más rumores que hechos, o hechos que se contradicen", "more rumours than facts, or facts that contradict each other")),
    "gaps": (("Falta de información", "Missing information"), ("falta parte de la lectura", "part of the reading missing")),
    "doubts": (("Alineaciones", "Line-ups"), ("jugadores en duda en su equipo", "players in doubt on its own side")),
    "next_match": (("Alineaciones", "Line-ups"), ("otro partido en cuatro días o menos", "another match within four days")),
    "short_rest": (("Alineaciones", "Line-ups"), ("tres días de descanso o menos", "three days of rest or fewer")),
    "cup": (("Competición", "Competition"), ("copa, eliminatoria o partido entre países", "a cup, a knockout or a match between countries")),
    "low_league": (("Competición", "Competition"), ("liga de las de menos nivel", "a league of the lowest level")),
    "long_odds": (("Precio", "Price"), ("cuota de 1,80 o más", "odds of 1.80 or more")),
    "league_losing": (("Rentabilidad", "Returns"), ("liga y mercado que venían perdiendo", "a league and market that had been losing"))}
"""Each risk of a pick (``fbi.research.pick_risks.RISKS``): what it is about, in the words of the owner's list, and how it is called."""
COUNTED: Final[Mapping[str, Pair]] = {"valor": ("Ya cuenta en lo que vale el pick", "It counts already in what the pick is worth"),
                                      "tope": ("Deja el pick en 0,5 unidades como mucho", "It keeps the pick at 0.5 units at most")}
"""How the unit of a pick counts a risk."""
LONG: Final[Pair] = ("Desde 2,20 deja el pick en 0,5 unidades como mucho", "From 2.20 it keeps the pick at 0.5 units at most")
ANSWERS: Final[Mapping[str, Pair]] = {
    "quita": ("Le quita valor que la unidad no contaba", "It takes value the unit did not count"), "suma": ("Le suma valor que la unidad no contaba", "It adds value the unit did not count"),
    "no_pesa": ("No le quita ni 1 de cada 100 puestas", "It does not take even 1 of every 100 staked"), "sin_respuesta": ("Todavía no se sabe", "It is not known yet")}


def counted(risk: str, how: str | None) -> Pair | None:
    return None if how is None else LONG if risk == "long_odds" else COUNTED[how]


def risks_sample(look: Mapping[str, Any]) -> Pair:
    chosen, matches = many(look["selections"], SELECTION), many(look["matches"], MATCH)
    return f"{chosen[0]} de {matches[0]}", f"{chosen[1]} of {matches[1]}"


def risks(look: Mapping[str, Any]) -> Pair:
    """What a monthly look at the risks of a pick answered: which take or add something the unit did not count, how many take nothing, and where the houses move more."""
    of: dict[str, list[Pair]] = {a: [RISKS[r["key"]][1] for r in look["rows"] if r["answer"] == a] for a in ANSWERS}
    es, en = [], []
    for answer, one, more in (("quita", ("le quita valor que su unidad no contaba", "takes value its unit did not count"), ("le quitan valor que su unidad no contaba", "take value its unit did not count")),
                              ("suma", ("le suma", "adds some"), ("le suman", "add some"))):
        if told := of[answer]:
            words = one if len(told) == 1 else more
            es.append(f"{len(told)} {words[0]} ({listed([w[0] for w in told], 'y')})")
            en.append(f"{len(told)} {words[1]} ({listed([w[1] for w in told], 'and')})")
    if n := len(of["no_pesa"]):
        es.append(f"{n} no {'le quita' if n == 1 else 'le quitan'} ni 1 de cada 100 puestas")
        en.append(f"{n} {'does' if n == 1 else 'do'} not take even 1 of every 100 staked")
    if n := len(of["sin_respuesta"]):
        es.append(f"de {n} todavía no se sabe")
        en.append(f"of {n} it is not known yet")
    told_es, told_en = f"De los {len(look['rows'])} riesgos de un pick, {'; '.join(es)}.", f"Of the {len(look['rows'])} risks of a pick, {'; '.join(en)}."
    if less := [RISKS[r["key"]][1] for r in look["rows"] if r["less_sure"]]:
        told_es += f" Lo que dicen las casas se mueve más hasta el partido en {len(less)} ({listed([w[0] for w in less], 'y')})."
        told_en += f" What the houses say moves more until the match in {len(less)} ({listed([w[1] for w in less], 'and')})."
    return told_es, told_en


def after_risks(look: Mapping[str, Any], month: Pair | None) -> Pair:
    """``month``: the one of the next look, None after the last."""
    es, en = (f"Se miden otra vez en el primer informe de {month[0]}.", f"They are measured again in the first report of {month[1]}.") if month else (
        "Era la última medida: con ella se escribe la regla siguiente.", "It was the last measure: the next rule is written with it.")
    if any(r["answer"] in ("quita", "suma") for r in look["rows"]):
        return f"Sigue una regla de la unidad que lo cuente, con su propia prueba. {es}", f"A rule of the unit that counts it comes next, with a test of its own. {en}"
    return es, en


__all__ = ["ANSWERS", "COUNTED", "OWN", "PARLAY", "RISKS", "STATES", "TESTS", "Told", "after", "after_risks", "count", "counted", "how_far", "listed", "many", "name", "risks", "risks_sample", "sample", "test", "unit"]
