"""What a study found, written down the day it ended (IA-674): the conclusions that do not come out of the weekly accounts nor of an experiment of the plan. Each has the rung of the
owner's ladder it stands on, the sample it rests on, what comes next and where it is told whole. The report of the next Monday tells it once (``aftermath.learning``).

A conclusion that moves up the ladder - his yes, its publication, its follow-up - is a new line here with its own day: none is written over, and the report tells only the last one of each
(``standing``). The sentences are for him: plain words, the sample beside them, and no cause that was not measured."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from typing import Final, Literal

Rung = Literal["observacion", "se_repite", "no_se_repite", "hipotesis", "prueba", "adelante", "su_si", "publicado", "seguimiento"]


@dataclass(frozen=True, slots=True)
class Study:
    key: str
    on: date
    rung: Rung
    es: str
    en: str
    sample_es: str
    sample_en: str
    next_es: str
    next_en: str
    where: str
    """The document that tells it whole."""


STUDIES: Final[tuple[Study, ...]] = (
    Study("estudio:lineas_del_club", date(2026, 12, 31), "publicado",
          "De lo que distingue a un club de su liga se mantienen dos cosas: cuántas ocasiones crea y cuántas concede. Que marquen los dos, los goles, los córners, las tarjetas o la falta "
          "de un titular no se mantienen: se cuentan, y no se llaman tendencia.",
          "Of what sets a club apart from its league two things go on: how many chances it makes and how many it allows. Both sides scoring, goals, corners, cards or the lack of one "
          "regular do not: they are counted and never called a tendency.",
          "173.254 líneas de 11.316 hojas de club", "173,254 lines of 11,316 club sheets",
          "La hoja de cada club ya lo usa. Se vuelve a medir con partidos que este estudio no vio.", "The sheet of each club uses it already. It is measured again with matches this study did not see.",
          "docs/intelligence/IA_671_MEMORIA_DEL_CLUB.md"),
    Study("estudio:alarma_de_calibracion", date(2026, 12, 31), "publicado",
          "La alarma que retiraba correcciones medía azar: de 100 buenas retiraba 96 en catorce días. La nueva retira 2, y en ese mismo tiempo encuentra 59 de cada 100 con cinco puntos de error.",
          "The alarm that withdrew corrections measured chance: of 100 good ones it withdrew 96 in fourteen days. The new one withdraws 2, and in that same time finds 59 of every 100 that are five "
          "points off.",
          "97.740 selecciones de 130 días de partidos", "97,740 selections of 130 days of matches",
          "Corre cada noche. Si retira una corrección, este informe lo dice.", "It runs every night. When it withdraws a correction this report says so.",
          "src/fbi/intel/calibration_watch.py"),
    Study("estudio:ambos_marcan_alto", date(2026, 12, 31), "su_si",
          "Cuando la página da 65 % o más a que marquen los dos, pasa menos de lo que dice: decía 68,4 y pasó 63,0.",
          "When the page gives 65% or more to both sides scoring, it happens less than it says: it said 68.4 and 63.0 happened.",
          "584 partidos", "584 matches",
          "La corrección está probada y espera su sí.", "The correction is tested and waits for his yes.",
          "claude/ANALISIS_EJE_8_POSTPARTIDO_Y_APRENDIZAJE_20261231.md"),
    Study("estudio:hipotesis_sin_prueba", date(2026, 12, 31), "su_si",
          "De las 21 hipótesis que usted aceptó entre octubre y diciembre, nueve tienen su prueba escrita y esperan su muestra. Las otras doce son de antes de los picks de la lectura y ninguna tiene "
          "prueba.",
          "Of the 21 hypotheses the owner accepted between October and December, nine have their test written and wait for their sample. The other twelve are from before the picks of the reading and "
          "none has a test.",
          "21 hipótesis", "21 hypotheses",
          "Propongo archivar las doce: quedan guardadas con su historia y se pueden volver a abrir.", "The proposal is to put the twelve away: they are kept with their history and can be opened again.",
          "src/fbi/research/exp_protocol.py"),
    Study("estudio:ambos_marcan_alto", date(2026, 12, 31), "adelante",
          "Cuando la página daba 65 % o más a que marcaran los dos, antes de diciembre decía 68,7 y pasó 62,1. Desde el 1 de diciembre casi cumple: decía 67,9 y pasó 64,9.",
          "When the page gave 65% or more to both sides scoring, before December it said 68.7 and 62.1 happened. Since 1 December it nearly keeps its word: it said 67.9 and 64.9 happened.",
          "584 partidos, 191 de ellos desde diciembre", "584 matches, 191 of them since December",
          "La corrección que parecía arreglarlo no aguantó su prueba y no se publicó. Se mira otra vez en partidos que nadie ha visto, con la regla ya escrita: la respuesta, hacia finales de enero.",
          "The correction that seemed to put it right did not pass its test and was not published. It is looked at again in matches nobody has seen, with the rule already written: the answer, around "
          "the end of January.",
          "docs/owner/IA_674_EL_INFORME_DE_LOS_LUNES.md"),
    Study("estudio:hipotesis_sin_prueba", date(2027, 1, 1), "seguimiento",
          "Con su sí del 1 de enero se archivaron las doce hipótesis de antes que no tenían prueba, cada una con lo que la contestó después. Quedaron nueve, todas con su prueba escrita.",
          "With the owner's yes of 1 January the twelve hypotheses of before that had no test were put away, each with what has answered it since. Nine were left, all with their test written.",
          "21 hipótesis", "21 hypotheses",
          "Ninguna se borró: usted puede sacar del archivo la que quiera.", "None was deleted: the owner can take any of them out of the archive.",
          "docs/owner/IA_669_APRENDER_SIN_CONFUNDIR_EL_AZAR.md"),
    Study("estudio:lo_que_acompana_a_los_goles", date(2027, 1, 1), "publicado",
          "Cuando hay más goles de los que la página veía más probables, o menos, cambian las ocasiones y los tiros al arco. Lo demás es igual en los dos lados: los córners, la posesión y las "
          "expulsiones por partido; el gol temprano, el penalti y el autogol por cada 100 goles.",
          "When there are more goals than the page saw as likelier, or fewer, the chances and the shots on target change. The rest is the same on both sides: corners, possession and sendings-off a "
          "match; early goals, penalties and own goals in every 100 goals.",
          "6.008 partidos, igual en las dos mitades de sus fechas", "6,008 matches, the same in both halves of their dates",
          "La cuenta de cada partido lo pone al lado de lo que se esperaba. Ninguna cifra de la página cambia.", "The account of each match puts it beside what was expected. No figure of the page "
          "changes.",
          "docs/owner/IA_704_QUE_HUBO_DE_CADA_COSA.md"),
    Study("estudio:lo_que_la_pagina_no_mira", date(2027, 1, 1), "prueba",
          "Siete cosas que la página no mira no dicen nada que su cifra no diga ya: la puntería de cada equipo, lo que le entra de más, venir con un expulsado, un técnico nuevo, venir de perder "
          "como favorito claro, venir de ganar con menos ocasiones que el rival y haberse visto hace menos de un mes.",
          "Seven things the page does not look at say nothing its figure does not say already: the finishing of each side, what goes in against it beyond its rivals' chances, coming with a man sent "
          "off, a new coach, coming from a defeat as clear favourites, coming from a win with fewer chances than the rivals and having met less than a month ago.",
          "2.652 partidos, con la regla escrita antes de mirarlos", "2,652 matches, with the rule written before looking at them",
          "Nada cambia. Un efecto pequeño no se vería con tan pocos casos: se pregunta otra vez en marzo, con el doble de partidos.",
          "Nothing changes. A small effect would not be seen in so few cases: it is asked again in March, with twice the matches.",
          "claude/PROTOCOLO_SA_IA706_LO_QUE_LA_PAGINA_NO_MIRA_20270101.md"),
    Study("estudio:la_cifra_de_ayer", date(2027, 1, 1), "publicado",
          "Un pick ya no nace de una cifra de ayer. Cuando las casas bajan una probabilidad 1,5 puntos o más después de que se hizo la nuestra, la nuestra promete de más: decía 46,1 y pasó 42,1. "
          "La siguiente decía 43,3.",
          "A pick is no longer born of yesterday's figure. When the houses bring a probability down 1.5 points or more after ours was made, ours promises too much: it said 46.1 and 42.1 happened. "
          "The next one said 43.3.",
          "3.560 partidos desde el 23 de octubre, igual en las dos mitades", "3,560 matches since 23 October, the same in both halves",
          "Ese pick no sale con la cifra vieja. Los que salgan con esta regla se miden aparte, desde cero.", "That pick is not given with the old figure. The ones given with this rule are measured "
          "apart, from scratch.",
          "docs/owner/IA_712_UN_PICK_ESPERA_A_SU_CIFRA.md"),
    Study("estudio:la_cifra_hasta_la_ultima_hora", date(2027, 1, 1), "adelante",
          "Si la página renovara su cifra hasta la última hora, acertaría más en quién gana. Cuando las casas bajaban algo en las tres últimas horas, la página decía 41,6 %, habría dicho 38,5 % y "
          "pasó 37,1 %. En los goles casi no cambia.",
          "If the page renewed its figure up to the last hour it would hit more on who wins. When the houses came down on something in the last three hours the page said 41.6%, it would have said "
          "38.5% and 37.1% happened. In the goals it hardly changes.",
          "922 partidos del 27 de noviembre al 1 de enero", "922 matches from 27 November to 1 January",
          "Se guarda al lado de la de ahora, sin enseñarse, y se mide con partidos nuevos: 400 como mínimo. Si cumple, usted decide.",
          "It is kept beside the one of now, shown to no one, and measured with new matches: 400 at least. If it holds, the owner decides.",
          "docs/owner/IA_715_LA_CIFRA_CON_LAS_CUOTAS_DE_AHORA.md"),
    Study("estudio:la_cronica_y_quien_juega", date(2027, 1, 1), "se_repite",
          "De los jugadores que la crónica da por fuera antes de la alineación oficial, 92 de cada 100 no están en la lista. En la League One de Inglaterra son 81; en las demás ligas juntas, 95.",
          "Of the players the chronicle has out before the official line-ups, 92 in 100 are not in the squad. In England's League One they are 81; in the other leagues together, 95.",
          "802 jugadores; las mismas 92 de cada 100 del 18 al 30 de diciembre y en los dos días siguientes con partidos",
          "802 players; the same 92 in 100 from 18 to 30 December and on the two days that followed",
          "La cuenta de cada partido dice ya a quién dio por fuera y estaba. Busqué qué tienen en común los que fallan y nada se sostuvo: se mira otra vez con el doble de casos.",
          "The account of each match now says who it had out and was there. What the ones it got wrong have in common was looked for and nothing held: it is looked at again with twice the cases.",
          "docs/owner/IA_672_LA_CUENTA_DEL_PARTIDO.md"),
    Study("estudio:lo_que_paga_la_cuota", date(2027, 1, 1), "adelante",
          "Lo que dice si a un pick se le pone una unidad entera es lo que paga su cuota frente a las casas. Las que pagaban lo mismo que dicen ellas, o más, dejaron 5,7 de cada 100; las que se quedaban "
          "cortas más de 2 %, \u22123,7. La ventaja que ve nuestra cifra no sirve para eso: cuanta más veía, más fallaba.",
          "What says whether a pick is given a whole unit is what its price pays against the houses. The ones that paid what they say, or more, left 5.7 in every 100; the ones more than 2% short, "
          "\u22123.7. The advantage our figure sees is no good for it: the more it saw, the more it missed.",
          "26.514 selecciones de 6.183 partidos, igual en las dos mitades", "26,514 selections of 6,183 matches, the same in both halves",
          "Cada pick lleva ya su unidad por dentro, 1, 0,5 o 0,25, y solo la ve usted. Se mide con partidos nuevos: el precio, hacia mediados de marzo; el reparto, a los 400 picks.",
          "Each pick now carries its unit inside, 1, 0.5 or 0.25, and only the owner sees it. It is measured with new matches: the price, around the middle of March; the sharing out, at 400 picks.",
          "docs/owner/IA_722_UNIDADES_Y_RIESGO.md"),
)


def standing(studies: Iterable[Study]) -> list[Study]:
    """Of each conclusion, where it stands: its last line. On 31 December one waited for the owner's yes in the morning and had failed its second test by the evening, and the first report
    was going to tell him both (IA-703)."""
    last = {s.key: s for s in sorted(studies, key=lambda s: s.on)}
    return list(last.values())


__all__ = ["STUDIES", "Rung", "Study", "standing"]
