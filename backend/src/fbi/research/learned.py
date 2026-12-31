"""What a study found, written down the day it ended (IA-674): the conclusions that do not come out of the weekly accounts nor of an experiment of the plan. Each has the rung of the
owner's ladder it stands on, the sample it rests on, what comes next and where it is told whole. The report of the next Monday tells it once (``aftermath.learning``).

A conclusion that moves up the ladder - his yes, its publication, its follow-up - is a new line here with its own day: none is written over. The sentences are for him: plain words, the
sample beside them, and no cause that was not measured."""

from __future__ import annotations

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
)

__all__ = ["STUDIES", "Rung", "Study"]
