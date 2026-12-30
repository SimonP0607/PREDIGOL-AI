"""The owner's bot, in words (UX-603): the hours he lives in, how long something lasted, and what a part of PrediGol that stops means for his
readers. Pure: nothing here reads the database, and the messenger loads it too."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Final
from zoneinfo import ZoneInfo

ZONE: Final = ZoneInfo("America/Bogota")
MONTHS: Final = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")
DAYS: Final = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
_NB: Final = "\u00a0"
DASH: Final = "\u2013"
"""Between two sides and in a score, as the page writes them."""


def n(count: int, one: str, many: str) -> str:
    """«1 pago», «3 pagos»."""
    return f"{count} {one if count == 1 else many}"


def listed(words: Sequence[str]) -> str:
    """«a», «a y b», «a, b y c»."""
    return words[0] if len(words) == 1 else f"{', '.join(words[:-1])} y {words[-1]}"


def _half(d: datetime) -> str:
    return "m." if (d.hour, d.minute) == (12, 0) else f"{'a.' if d.hour < 12 else 'p.'}{_NB}m."


def clock(at: datetime, *, half: bool = True) -> str:
    """«2:10 p. m.», «12:00 m.»; without its half, «2:10»."""
    d = at.astimezone(ZONE)
    said = f"{d.hour % 12 or 12}:{d:%M}"
    return f"{said}{_NB}{_half(d)}" if half else said


def the_hour(at: datetime) -> str:
    """«las 2:10 p. m.», «la 1:05 p. m.»."""
    return f"{'la' if at.astimezone(ZONE).hour % 12 == 1 else 'las'} {clock(at)}"


def day(d: date) -> str:
    """«5 de febrero»."""
    return f"{d.day} de {MONTHS[d.month - 1]}"


def when(at: datetime, now: datetime) -> str:
    """After «desde» or «hasta»: «las 2:10 p. m.» today; «ayer a las …», «mañana a las …»; «el 3 de enero a las …»."""
    away = (at.astimezone(ZONE).date() - now.astimezone(ZONE).date()).days
    if away == 0:
        return the_hour(at)
    return f"{ {-1: 'ayer', 1: 'mañana'}.get(away, f'el {day(at.astimezone(ZONE).date())}') } a {the_hour(at)}"


def sentence(text: str) -> str:
    """Closes a sentence with its point, unless «p. m.» has already left one."""
    return text if text.endswith((".", "?", "!")) else f"{text}."


def lasted(took: timedelta) -> str:
    """«14 minutos», «1 hora», «2 horas y 5 minutos», «3 días y 2 horas»."""
    minutes = max(1, round(took.total_seconds() / 60))
    days, hours = minutes // 1440, minutes % 1440 // 60
    parts = ([n(days, "día", "días"), *([n(hours, "hora", "horas")] if hours else [])] if days else
             [*([n(hours, "hora", "horas")] if hours else []), *([n(minutes % 60, "minuto", "minutos")] if minutes % 60 else [])])
    return listed(parts)


def span(since: datetime, until: datetime) -> str:
    """«de 2:10 a 2:22 p. m.», «de 11:50 a. m. a 12:20 p. m.»; across midnight, each with its day: «del 30 de diciembre a las 11:50 p. m. al …»."""
    a, b = since.astimezone(ZONE), until.astimezone(ZONE)
    if a.date() != b.date():
        return f"desde el {day(a.date())} a {the_hour(since)} hasta el {day(b.date())} a {the_hour(until)}"
    return f"de {clock(since, half=_half(a) != _half(b))} a {clock(until)}"


def week_words(first: date, last: date) -> str:
    """«Del 11 al 17 de enero», «Del 28 de diciembre al 3 de enero»."""
    return f"Del {first.day}{'' if first.month == last.month else f' de {MONTHS[first.month - 1]}'} al {day(last)}"


def number(x: Decimal | float, places: int = 2) -> str:
    """«1,92»."""
    return format(Decimal(str(x)).quantize(Decimal(1).scaleb(-places), ROUND_HALF_UP), "f").replace(".", ",")


def units(x: Decimal) -> str:
    """«+1,84 unidades», and with a minus when they were lost."""
    q = x.quantize(Decimal("0.01"), ROUND_HALF_UP)
    return f"{'+' if q > 0 else '\u2212' if q < 0 else ''}{number(abs(q))} unidades"


def pesos(x: Decimal) -> str:
    """«$ 150.000»."""
    return f"${_NB}{int(x.quantize(Decimal(1), ROUND_HALF_UP)):,}".replace(",", ".")


def dollars(x: Decimal | float) -> str:
    """«US$ 24», «US$ 0,40» under a dollar."""
    d = Decimal(str(x))
    return f"US${_NB}{number(d, 2 if 0 < d < 1 else 0)}"


# ── what stops, and what that means ──────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class Stop:
    """A part of PrediGol whose failure a reader notices."""

    stopped: str
    means: str
    """What his readers see meanwhile."""
    works: str
    was: str
    """How it was: «Estuvieron quietas 12 minutos»."""


_ODDS: Final = Stop("Las cuotas dejaron de actualizarse", "Tus lectores ven los precios de esa hora.", "Las cuotas ya se actualizan", "Estuvieron quietas")
STOPS: Final[dict[str, Stop]] = {
    "odds_capture": _ODDS,
    "odds_book_refresh": _ODDS,
    "live_odds_capture": Stop("Las cuotas en vivo dejaron de actualizarse", "En los partidos en juego, tus lectores ven los precios de esa hora.",
                              "Las cuotas en vivo ya se actualizan", "Estuvieron quietas"),
    "live_match_capture": Stop("Los partidos en juego dejaron de actualizarse", "Tus lectores ven el marcador de esa hora, y no les llegan los goles.",
                               "Los partidos en juego ya se actualizan", "Estuvieron quietos"),
    "results_sync": Stop("Los resultados dejaron de llegar", "Los partidos que terminan siguen sin su marcador final.", "Los resultados ya llegan", "Faltaron durante"),
    "fixtures_sync": Stop("El calendario dejó de actualizarse", "Si un partido cambia de hora, tus lectores no lo ven.", "El calendario ya se actualiza", "Estuvo quieto"),
    "lineup_watch": Stop("Las alineaciones dejaron de llegar", "Tus lectores no ven quién juega hasta que vuelvan.", "Las alineaciones ya llegan", "Faltaron durante"),
    "pick_ideas": Stop("Los picks dejaron de revisarse", "Quedan como estaban a esa hora, y no sale ninguno nuevo.", "Los picks ya se revisan", "Estuvieron quietos"),
    "pick_settlement": Stop("Los picks no reciben su resultado", "Los que terminan siguen «por jugar» en Mis picks.", "Los picks ya reciben su resultado", "Esperaron"),
    "chronicle_v4": Stop("Las crónicas dejaron de escribirse", "Los partidos que faltan salen sin la suya.", "Las crónicas ya se escriben", "Estuvieron paradas"),
    "news_stories": Stop("Las noticias dejaron de actualizarse", "Tus lectores ven las de esa hora.", "Las noticias ya se actualizan", "Estuvieron quietas"),
    "messenger_cycle": Stop("Los correos y los avisos a tus lectores no salen", "Los que esperan salen cuando vuelva.", "Los correos y los avisos ya salen", "Estuvieron parados"),
}
"""By the job that keeps it alive. Any other failure is told by the name of its task."""
TELL_PM: Final = "Qué hacer: avísale a PM."
TELL_SECURITY: Final = "Qué hacer: avísale a Seguridad."
DO_HEAD: Final = "Qué hacer:"
NOTHING_TO_DO: Final = "No tienes que hacer nada."
