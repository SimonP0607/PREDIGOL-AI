"""The date a web page gives ITSELF (IA-585, fifth axis «Noticias, investigación y fuentes», 8.2 «Procedencia y vigencia»): ``page-dates-v1``. Pure: no
database, no clock, no setting, no model call.

WHY. A search gives every page a date (``published_at``), and it is sometimes the day the page was COPIED, not the day of the news. In the sample of
general news (24 to 27 Dec 2026, 298 pages) one that said «Messi, injured» came stamped with that very morning, to the second, from a site that writes
«11 Feb» under its own section: ten months old, and read as the front page of the day. Neither the model nor the hand that labelled the pages saw it.
What a page writes about itself settles it: with this rule 21 pages of the 298 say they are old, and the 21 are; none of the 187 true stories does.

WHAT IT DOES. It finds the dates written at the HEAD of a page - its byline, its section line, its first lines -, in the ways the press writes them in ten
languages, and answers one question: is the page old by its own date (``old_by_its_own_date``)? It is when a line of its own - the date opens it, or it is
short - says a day gone by long ago and nothing in the head says a day near the one it was seen («hace 3 horas» does). A date in a sentence («firmó el 6 de
agosto de 2026») never makes a page old, and it can save one. A day still to come says nothing, and a page with no date is the reader's to judge.

ONLY THE GENERAL NEWS ASK IT. Measured the same day on the 6,208 pages the research of the matches read in ten days: only four that the search called
recent say they are old, and three of them are the preview of that day's match - a query with two clubs and a day does not bring old pages -, so nothing
changes there.

WHAT IT NEVER DOES: it gives no page a date - it only tells an old one."""

from __future__ import annotations

import re
import unicodedata
from datetime import date, timedelta
from typing import Final

VERSION: Final = "page-dates-v1"
HEAD: Final = 700
"""How much of a page is its head: 151 of the 187 true stories of the sample have a date of those days inside."""
OPENS: Final = 40
"""A date with its year this near the beginning of a line opens it («26/10/26 | 9:15 am | ...»)."""
SHORT: Final = 60
"""A line this short that has a date is a date line («#### Deportes | 11 Feb», «16:57, 22-ago»); the only one a date with no year makes old."""
BACK: Final = timedelta(days=4)
"""A page whose own date is older than this is old news (the window of the sweep is three days, and one more for the hours of the world)."""

_NAMES: Final[tuple[tuple[str, ...], ...]] = (
    ("january", "jan", "enero", "ene", "janeiro", "gennaio", "gen", "janvier", "januar", "januari", "ocak", "stycznia", "ianuarie"),
    ("february", "feb", "febrero", "fevereiro", "fev", "febbraio", "fevrier", "februar", "februari", "subat", "lutego", "februarie"),
    ("march", "mar", "marzo", "marco", "mars", "marz", "maart", "mart", "marca", "martie", "maret"),
    ("april", "apr", "abril", "abr", "aprile", "avril", "nisan", "kwietnia", "aprilie"),
    ("may", "mayo", "maio", "maggio", "mag", "mai", "mei", "mayis", "maja", "maj"),
    ("june", "jun", "junio", "junho", "giugno", "giu", "juin", "juni", "haziran", "czerwca", "iunie"),
    ("july", "jul", "julio", "julho", "luglio", "lug", "juillet", "juli", "temmuz", "lipca", "iulie"),
    ("august", "aug", "agosto", "ago", "aout", "augustus", "agustos", "sierpnia", "agustus", "augusti"),
    ("september", "sep", "sept", "septiembre", "setiembre", "setembro", "set", "settembre", "septembre", "eylul", "wrzesnia", "septembrie"),
    ("october", "oct", "octubre", "outubro", "out", "ottobre", "ott", "octobre", "oktober", "okt", "ekim", "pazdziernika", "octombrie"),
    ("november", "nov", "noviembre", "novembro", "novembre", "kasim", "listopada", "noiembrie"),
    ("december", "dec", "diciembre", "dic", "dezembro", "dez", "dicembre", "decembre", "dezember", "desember", "aralik", "grudnia", "decembrie"))
_MONTH: Final[dict[str, int]] = {n: i for i, names in enumerate(_NAMES, start=1) for n in names}
_ANY: Final = "|".join(sorted(_MONTH, key=len, reverse=True))
_YEAR_FIRST: Final = re.compile(r"(?<!\d)(20\d{2})(?:[/.\-]\s?|年|년\s?)(\d{1,2})(?:[/.\-]\s?|月|월\s?)(\d{1,2})(?!\d)")
_NUMBERS: Final = re.compile(r"(?<![\d/.\-])(\d{1,2})([/.\-])(\d{1,2})\2(\d{4}|\d{2})(?![\d/])")
_DAY_FIRST: Final = re.compile(rf"(?<![\d.,:])(\d{{1,2}})(?:st|nd|rd|th|er|\.)?(?:\s+de\s+|\s+of\s+|[\s\-/]\s*)({_ANY})\b\.?(?:(?:\s+del?\s+|\s+of\s+|[\s,\-/]\s*)(\d{{4}})\b)?")
_MONTH_FIRST: Final = re.compile(rf"\b({_ANY})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?(?![\d:])(?:\s*,?\s*(\d{{4}})\b)?")
_IN_A_SENTENCE: Final = re.compile(r"(?:^|\s)(?:el|del?|al|on|in|since|until|till|by|from|before|after|for|of|the|am|vom|ab|bis|le|du|au|il|dal|em|no|den|ate|desde|hasta)\s+$")
"""What stands before a date that a sentence says, and not a date line."""
_EAST_ASIA: Final = re.compile(r"[\u1100-\u11ff\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7af]")
_AGO: Final = re.compile(r"\b(?:\d{1,2}|an?)\s*(?:h|hrs?|hours?|mins?|minutes?)\s+ago\b|\bhace\s+(?:\d{1,2}|una?|unos|unas)\s*(?:h|horas?|min|minutos?)\b"
                         r"|\bha\s+\d{1,2}\s*(?:h|horas?|min|minutos?)\b|\b\d{1,2}\s+(?:ore|minuti)\s+fa\b|\bil\s+y\s+a\s+\d{1,2}\s*(?:h|heures?|min)\b"
                         r"|\bvor\s+\d{1,2}\s+(?:stunden|minuten)\b")


def _fold(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)).lower().replace("\u0131", "i")


def _day(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _without_year(month: int, day: int, seen: date) -> date | None:
    """The day a date with no year is, as the page's own: the one near the day it was seen, else the last one that has gone by."""
    every = [d for d in (_day(seen.year + k, month, day) for k in (-1, 0, 1)) if d is not None]
    near = [d for d in every if abs(d - seen) <= BACK]
    return near[0] if near else max((d for d in every if d <= seen), default=None)


def _numbers(a: int, b: int, c: str, *, year_first: bool) -> list[date | None]:
    """The days three numbers can be: day, month and year; month, day and year; and, on a page of Japan, China or Korea, a year of two figures first."""
    year = int(c) if len(c) == 4 else 2000 + int(c)
    out = [_day(year, b, a), _day(year, a, b)]
    return [*out, _day(2000 + a, b, int(c))] if year_first and len(c) == 2 else out


def dates_in(text: str, *, seen: date) -> list[tuple[date, bool]]:
    """The dates written at the head of a page, each with whether its line is one of the page's own (a date line) or a sentence. Numbers alone that can be
    read in more than one way («10/12/2026») are all of them."""
    head = _fold(text[:HEAD])
    found: list[tuple[int, bool, list[date | None]]] = [(m.start(), True, [_day(int(m[1]), int(m[2]), int(m[3]))]) for m in _YEAR_FIRST.finditer(head)]
    rest = _YEAR_FIRST.sub(lambda m: " " * len(m[0]), head)
    year_first = _EAST_ASIA.search(head) is not None
    found += [(m.start(), True, _numbers(int(m[1]), int(m[3]), m[4], year_first=year_first)) for m in _NUMBERS.finditer(rest)]
    for pattern, day, month in ((_DAY_FIRST, 1, 2), (_MONTH_FIRST, 2, 1)):
        for m in pattern.finditer(rest):
            number, name = int(m[day]), _MONTH[m[month]]
            found.append((m.start(), bool(m[3]), [_day(int(m[3]), name, number) if m[3] else _without_year(name, number, seen)]))
    out: list[tuple[date, bool]] = []
    for at, with_year, days in found:
        begins = head.rfind("\n", 0, at) + 1
        ends = head.find("\n", at)
        short = (len(head) if ends < 0 else ends) - begins <= SHORT
        own = (short or (with_year and at - begins <= OPENS)) and _IN_A_SENTENCE.search(head[begins:at]) is None
        out += [(d, own) for d in days if d is not None]
    return out


def old_by_its_own_date(text: str | None, *, seen: date) -> date | None:
    """The date of a page that is old by what it writes at its own head, or None. ``seen``: the day it was found."""
    if not text:
        return None
    found = dates_in(text, seen=seen)
    if any(abs(d - seen) <= BACK for d, _ in found) or _AGO.search(_fold(text[:HEAD])):
        return None
    return max((d for d, own in found if own and d < seen - BACK), default=None)


__all__ = ["BACK", "HEAD", "OPENS", "SHORT", "VERSION", "dates_in", "old_by_its_own_date"]
