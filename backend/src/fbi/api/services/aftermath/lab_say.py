"""The questions of the parlay laboratory in the owner's words (IA-727): what each one supposed, and what came of it on the Monday it was answered. Pure: templates, no model.

Most of them ask whether the method the parlays were made with until 1 January 2027 overstates more with one kind of combination than with another. They were written in December, before the
combinations that answer them were drawn (``fbi.parlaylab.preregistered``), and are told as they were written: what they supposed, whether it holds. The excess is in points, and two points of
three per cent are more than six of twenty-four: that is why an answer comes with what was said and what came on each side (``sides``).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Final

from fbi.api.services.aftermath.say import Pair

MOST: Final = 3
"""Named of each kind of answer: the rest are counted."""
SUPPOSED: Final[Mapping[str, Pair]] = {
    "control_mas_selecciones_aciertan_menos": ("los de 3 selecciones se ganan menos que los de 2", "3 selections are won less often than 2"),
    "optimismo_crece_con_las_selecciones": ("el método de antes exagera en más puntos con 4 selecciones o más que con 2", "the method of before overstates by more points with 4 selections or more than with 2"),
    "optimismo_en_cuotas_combinadas_altas": ("el método de antes exagera en más puntos con cuota final de 25 o más que entre 2,5 y 5", "the method of before overstates by more points at total odds of 25 or more than between 2.5 and 5"),
    "mismo_partido_difiere_de_partidos_distintos": ("el método de antes no exagera lo mismo con dos cosas de un mismo partido", "the method of before overstates otherwise with two things of one match"),
    "multidia_difiere_del_mismo_dia": ("los de varios días se ganan distinto que los de un día", "those over several days are not won as often as those of one day"),
    "elegibles_menos_optimistas_que_exploratorias": ("el método de antes exagera en menos puntos con las reglas de la página que sin ellas", "the method of before overstates by fewer points with the page's rules than without them"),
    "ambos_marcan_optimista": ("el método de antes exagera en más puntos con «ambos marcan» que sin él", "the method of before overstates by more points with both teams to score than without it"),
    "handicap_asiatico_optimista": ("el método de antes exagera en más puntos con hándicap que sin él", "the method of before overstates by more points with a handicap than without one"),
    "goles_totales_optimista": ("el método de antes exagera en más puntos con el total de goles que sin él", "the method of before overstates by more points with the total of goals than without it"),
    "retorno_hipotetico_elegibles_difiere": ("con las reglas de la página se pierde distinto que sin ellas", "with the page's rules one does not lose as much as without them"),
    "una_seleccion_menos_optimista_que_dos": ("el método de antes exagera en menos puntos con una selección que con 2", "the method of before overstates by fewer points with one selection than with 2"),
    "largas_mas_optimistas_que_cortas": ("el método de antes exagera en más puntos con 6 selecciones o más que con 2 a 5", "the method of before overstates by more points with 6 selections or more than with 2 to 5"),
    "conjunta_baja_mas_optimista": ("el método de antes exagera en más puntos donde decía 10 % o menos que donde decía 30 % o más", "the method of before overstates by more points where it said 10 % or less than where it said 30 % or more"),
    "cuota_combinada_baja_acierta_mas": ("los de cuota final menor de 2,5 se ganan más que los de 5 a 10", "total odds under 2.5 are won more often than those of 5 to 10"),
    "doble_oportunidad_menos_optimista": ("el método de antes exagera en menos puntos con doble oportunidad que sin ella", "the method of before overstates by fewer points with double chance than without it"),
    "pocas_selecciones_mejor_retorno": ("los de 1 o 2 selecciones pierden menos que los de 4 o más", "1 or 2 selections lose less than 4 or more")}
"""What each question supposed, by its key."""
STATES: Final[Mapping[str, Pair]] = {"en_marcha": ("En marcha", "Under way"), "sustentada": ("Se cumple", "It holds"), "al_reves": ("Salió al revés", "It came out the other way"),
                                     "no_sustentada": ("No se ve diferencia", "No difference is seen"), "sin_un_lado": ("Sin datos de un lado", "No data on one side")}
KINDS: Final[Mapping[tuple[str, str], Pair]] = {
    **{("selecciones", k): (f"{k} selección" if k == "1" else f"{k} selecciones".replace("-", " a "), f"{k} selection" if k == "1" else f"{k} selections".replace("-", " to ")) for k in ("1", "2", "3", "4-5", "6-9", "10-20")},
    ("cuota", "lt2_5"): ("Cuota final menor de 2,5", "Total odds under 2.5"), ("cuota", "2_5_to_5"): ("De 2,5 a 5", "2.5 to 5"), ("cuota", "5_to_10"): ("De 5 a 10", "5 to 10"),
    ("cuota", "10_to_25"): ("De 10 a 25", "10 to 25"), ("cuota", "ge25"): ("De 25 en adelante", "25 and over"),
    ("mercado", "1X2"): ("Con un resultado", "With a result"), ("mercado", "DC"): ("Con doble oportunidad", "With double chance"), ("mercado", "OU"): ("Con un total de goles", "With a total of goals"),
    ("mercado", "BTTS"): ("Con «ambos marcan»", "With both teams to score"), ("mercado", "AH"): ("Con hándicap", "With a handicap"),
    ("dias", "same_day"): ("De un solo día", "Of one day"), ("dias", "multiday"): ("De varios días", "Over several days")}


def _named(keys: Sequence[str]) -> Pair:
    """Three of them in words, and how many more."""
    es, en = zip(*(SUPPOSED[k] for k in keys[:MOST]), strict=True)
    more = len(keys) - MOST
    return "; ".join(es) + (f"; y {more} más" if more > 0 else ""), "; ".join(en) + (f"; and {more} more" if more > 0 else "")


def answered(new: Sequence[Mapping[str, Any]], total: int) -> Pair:
    """What the questions answered this Monday came to."""
    n = len(new)
    es = [f"El laboratorio de parlays contestó {'una' if n == 1 else n} de sus {total} preguntas."]
    en = [f"The parlay laboratory answered {'one' if n == 1 else n} of its {total} questions."]
    for state, told, told_en in (("sustentada", "Se cumple que {}.", "It holds that {}."), ("al_reves", "Se suponía que {}, y es al revés.", "It was supposed that {}, and it is the other way round."),
                                 ("no_sustentada", "Se suponía que {}, y no se ve.", "It was supposed that {}, and it is not seen.")):
        if keys := [str(q["key"]) for q in new if q["state"] == state]:
            named = _named(keys)
            es.append(told.format(named[0]))
            en.append(told_en.format(named[1]))
    return " ".join(es), " ".join(en)


def sample(new: Sequence[Mapping[str, Any]]) -> Pair:
    least = min(min(int(q["group"]), int(q["baseline"])) for q in new)
    days = min(int(q["days"]) for q in new)
    return (f"{least} combinaciones o más de cada lado, sin ningún partido en común, en {days} días o más", f"{least} combinations or more on each side, with no match in common, in {days} days or more")


def after(left: int) -> Pair:
    es = "No cambia nada por sí solo."
    en = "It changes nothing by itself."
    if left:
        es += " Sigue abierta una." if left == 1 else f" Siguen abiertas {left}."
        en += " One is still open." if left == 1 else f" {left} are still open."
    return es, en


def have(q: Mapping[str, Any]) -> Pair:
    """«116 y 204 de 200, en 19 de 28 días»: how far a question is."""
    return f"{q['group']} y {q['baseline']} de {q['asked']} de cada lado, en {q['days']} de {q['asked_days']} días", f"{q['group']} and {q['baseline']} of {q['asked']} on each side, in {q['days']} of {q['asked_days']} days"


def _one(x: float, spanish: bool) -> str:
    """To one decimal, as its language writes it."""
    said = f"{x:.1f}"
    return f"{said.replace('.', ',')} %" if spanish else f"{said}%"


def _money(one: float, other: float, spanish: bool) -> str:
    """«se perdieron 6,4; en el otro lado, 25,1»: what became of a hundred staked on each side."""
    first, second = (f"{abs(100 * x):.1f}".replace(".", "," if spanish else ".") for x in (one, other))
    alike = (one > 0) == (other > 0)
    if spanish:
        verb = {True: "se ganaron", False: "se perdieron"}
        return f"{verb[one > 0]} {first}; en el otro lado{',' if alike else ' ' + verb[other > 0]} {second}"
    ending = {True: "were won", False: "were lost"}
    return f"{first} {ending[one > 0]}; on the other side, {second}{'' if alike else ' ' + ending[other > 0]}"


def sides(q: Mapping[str, Any]) -> Pair | None:
    """What came on each side of a question that was answered, the one it asks about first; none of one that was not."""
    if "mean_group" not in q:
        return None
    told = []
    for spanish in (True, False):
        if q["metric"] == "hit_rate":
            one, other = (_one(100 * q[m], spanish) for m in ("mean_group", "mean_baseline"))
            told.append(f"Se ganó el {one}, contra el {other}" if spanish else f"{one} were won, against {other}")
        elif q["metric"] == "roi":
            told.append(f"{'De cada 100 puestas' if spanish else 'Of every 100 staked'} {_money(q['mean_group'], q['mean_baseline'], spanish)}")
        else:
            one, other = (f"{_one(100 * q[s], spanish)} {'y se ganó el' if spanish else 'and'} {_one(100 * (q[s] - q[m]), spanish)}{'' if spanish else ' were won'}"
                          for s, m in (("said_group", "mean_group"), ("said_baseline", "mean_baseline")))
            told.append(f"Decía {one}. En el otro lado decía {other}" if spanish else f"It said {one}. On the other side it said {other}")
    return told[0], told[1]


__all__ = ["KINDS", "STATES", "SUPPOSED", "after", "answered", "have", "sample", "sides"]
