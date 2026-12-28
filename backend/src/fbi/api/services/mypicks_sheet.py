"""The reader's picks and parlays as a sheet they can read (UX-499): the same rows as the CSV files of ``mypicks`` - under the same filter,
only their own -, in the words of Mis picks instead of codes («Más de 2,5 goles», «Gana Colombia», «Medio ganado»), with the hours of
their time zone and their clock, and each number as a number. The CSV stays as it is for whoever reads it with a program.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from datetime import datetime
from decimal import Decimal
from typing import Any, Final
from zoneinfo import ZoneInfo

from fbi.api.repositories import Conn, fetch_all
from fbi.api.services import competition_words, match_words, xlsx
from fbi.api.services.mypicks import EXPORT_PARLAYS_SQL, EXPORT_PICKS_SQL, language_of, params
from fbi.api.services.pick_filter import PickFilter
from fbi.core import selection_words as words
from fbi.core.clock import now
from fbi.core.country_names import club_side
from fbi.market import closing_value

Column = xlsx.Column

PICKS: Final[dict[words.Language, tuple[Column, ...]]] = {
    "es": (Column("Fecha del partido", "moment"), Column("Liga"), Column("País"), Column("Local"), Column("Visitante"), Column("Mercado"),
           Column("Selección"), Column("Quién lo eligió"), Column("Cuota mostrada", "price"), Column("Casa"), Column("Tu cuota", "price"),
           Column("Resultado"), Column("Unidades", "units"), Column("Valor de línea", "share"), Column("Guardado", "moment"),
           Column("Terminó", "moment")),
    "en": (Column("Match date", "moment"), Column("League"), Column("Country"), Column("Home"), Column("Away"), Column("Market"),
           Column("Selection"), Column("Who chose it"), Column("Price shown", "price"), Column("Bookmaker"), Column("Your price", "price"),
           Column("Result"), Column("Units", "units"), Column("Line value", "share"), Column("Saved", "moment"),
           Column("Ended", "moment")),
}
PARLAYS: Final[dict[words.Language, tuple[Column, ...]]] = {
    "es": (Column("Parlay"), Column("Creado", "moment"), Column("Cuota combinada", "price"), Column("Resultado"), Column("Unidades", "units"),
           Column("N.º", "count"), Column("Fecha del partido", "moment"), Column("Liga"), Column("Local"), Column("Visitante"),
           Column("Mercado"), Column("Selección"), Column("Cuota", "price"), Column("Resultado de la selección"),
           Column("Terminó", "moment")),
    "en": (Column("Parlay"), Column("Created", "moment"), Column("Combined odds", "price"), Column("Result"), Column("Units", "units"),
           Column("No.", "count"), Column("Match date", "moment"), Column("League"), Column("Home"), Column("Away"), Column("Market"),
           Column("Selection"), Column("Odds", "price"), Column("Selection's result"), Column("Ended", "moment")),
}
SHEETS: Final[words.Words] = {"picks": ("Mis picks", "My picks"), "parlays": ("Mis parlays", "My parlays")}
UNNAMED: Final = (("Parlay de {count} selección", "Parlay de {count} selecciones"), ("Parlay of {count} selection", "Parlay of {count} selections"))
"""A parlay without a name of its own, as Mis picks calls it (``records.mine.parlays.unnamed``)."""
CHOSE: Final[words.Words] = {"predigol_pick": ("PrediGol", "PrediGol"), "market": ("Tú", "You")}
RESULTS: Final[words.Words] = {
    "PENDING": ("Pendiente", "Pending"), "WIN": ("Ganado", "Won"), "LOSS": ("Perdido", "Lost"), "PUSH": ("Devuelto", "Refunded"),
    "VOID": ("Anulado", "Void"), "HALF_WIN": ("Medio ganado", "Half won"), "HALF_LOSS": ("Medio perdido", "Half lost"),
}
ENDS: Final[words.Words] = {
    "BUILDING": ("En construcción", "Being built"), "READY": ("Pendiente", "Pending"), "ACTIVE": ("En juego", "In play"),
    "WON": ("Ganado", "Won"), "LOST": ("Perdido", "Lost"), "VOID": ("Anulado", "Void"),
    "PARTIAL_VOID": ("Ganado con parciales o anuladas", "Won with partial or void legs"),
}
"""How a pick and a parlay ended, as Mis picks says it (``records.status`` and ``records.parlayStatus``; a test compares them)."""


def _say(table: words.Words, code: object, lang: words.Language) -> str:
    found = table.get(str(code))
    return str(code) if found is None else found[0 if lang == "es" else 1]


def _language(language: str | None) -> words.Language:
    return "en" if language_of(language) == "en" else "es"


def _moment(lang: words.Language, time_format: str) -> str:
    """How the sheet shows a moment: the day as it is written in the reader's language, and their 24 or 12 hours."""
    return f"{'dd/mm/yyyy' if lang == 'es' else 'd mmm yyyy'} {'h:mm AM/PM' if time_format == '12h' else 'hh:mm'}"


def _side(r: Mapping[str, Any], side: str, lang: words.Language) -> str:
    """A club by its own name, but for the mark of its women's and age-group sides (UX-550); a national side by its country's, in the reader's
    language."""
    name, national = str(r[side]), bool(r[f"{side}_national"])
    if lang == "es":
        return match_words.team(name, national=national)
    return name if national else club_side(name, "en") or name


def _league(r: Mapping[str, Any], lang: words.Language) -> str:
    return competition_words.told(r["competition"], r["country"])[0 if lang == "es" else 1]


def _country(r: Mapping[str, Any], lang: words.Language) -> str | None:
    """None for a competition of no country («World»)."""
    named = competition_words.country_told(r["country"])
    if named is not None:
        return named[0 if lang == "es" else 1]
    return None if r["country"] in (None, competition_words.WORLD) else str(r["country"])


def _at(value: datetime | None, zone: ZoneInfo) -> datetime | None:
    return None if value is None else value.astimezone(zone)


def _bet(r: Mapping[str, Any], lang: words.Language) -> tuple[str, str]:
    key = str(r["market_key"])
    return words.market(key, lang), words.selection(key, str(r["selection"]), r["line"], home=_side(r, "home", lang),
                                                    away=_side(r, "away", lang), lang=lang)


def picks(conn: Conn, *, user_id: int, flt: PickFilter, tz: str, language: str | None, time_format: str, at: datetime | None = None) -> bytes:
    """Every saved pick of the reader under the filter, the newest kick-off first."""
    lang, zone = _language(language), ZoneInfo(tz)
    rows: list[tuple[xlsx.Cell, ...]] = []
    for r in fetch_all(conn, EXPORT_PICKS_SQL, params(user_id, flt, tz, at or now())):
        price = r["user_odds"] if r["user_odds"] is not None else r["odds"]
        value = (closing_value.clv(Decimal(price), Decimal(r["p_close"])).quantize(Decimal("0.0001"))
                 if price is not None and r["p_close"] is not None else None)
        market, chosen = _bet(r, lang)
        rows.append((_at(r["kickoff_at"], zone), _league(r, lang), _country(r, lang), _side(r, "home", lang), _side(r, "away", lang), market,
                     chosen, _say(CHOSE, r["origin"], lang), r["odds"], r["bookmaker"], r["user_odds"], _say(RESULTS, r["status"], lang),
                     r["profit_units"], value, _at(r["saved_at"], zone), _at(r["settled_at"], zone)))
    return xlsx.workbook(_say(SHEETS, "picks", lang), PICKS[lang], rows, moment=_moment(lang, time_format))


def parlays(conn: Conn, *, user_id: int, tz: str, language: str | None, time_format: str) -> bytes:
    """Every parlay of the reader, the newest first, one line per selection."""
    lang, zone = _language(language), ZoneInfo(tz)
    rows: list[tuple[xlsx.Cell, ...]] = []
    legs = list(fetch_all(conn, EXPORT_PARLAYS_SQL, {"user": user_id}))
    sizes = Counter(r["id"] for r in legs)
    for r in legs:
        market, chosen = _bet(r, lang)
        unnamed = UNNAMED[0 if lang == "es" else 1][0 if sizes[r["id"]] == 1 else 1].format(count=sizes[r["id"]])
        rows.append((r["name"] or unnamed, _at(r["created_at"], zone), r["combined_odds"],
                     _say(ENDS, r["status"], lang), r["profit_units"], int(r["leg_no"]), _at(r["kickoff_at"], zone), _league(r, lang),
                     _side(r, "home", lang), _side(r, "away", lang), market, chosen, r["odds"], _say(RESULTS, r["leg_status"], lang),
                     _at(r["settled_at"], zone)))
    return xlsx.workbook(_say(SHEETS, "parlays", lang), PARLAYS[lang], rows, moment=_moment(lang, time_format))
