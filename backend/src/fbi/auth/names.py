"""The name a reader is seen by (SEG-044): one rule for whoever signs up and for whoever changes it later.

Until «La polla» (UX-563) only its reader and the owner read it, and changing it took anything of up to 80 characters. Other readers read it now, so it is one that says no
address, page or phone number, holds nothing that is not seen nor a letter that passes for another, and does not pass for PrediGol's own. What the owner writes for
somebody in the console is not judged here, and neither is the owner's own name.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Final

RESERVED: Final = frozenset({
    "admin", "administrador", "administrator", "soporte", "support", "ayuda", "help", "predigol", "predigolai",
    "root", "owner", "dueno", "moderador", "moderator", "staff", "equipo", "team", "oficial", "official", "sistema",
    "system", "bot", "ia", "ai", "null", "undefined", "picks", "pronosticos", "tipster", "servicio", "service",
})
"""Names nobody can take (compared without case, accents, spaces, dots or hyphens): they would pass for the house. Nor one that says «PrediGol» anywhere."""

SHAPE: Final = re.compile(r"\w[\w .'\u2019\-]{1,22}[\w.]")
ELSEWHERE: Final = re.compile(
    r"https?:|www\.|@|\b[\w-]+\.(?:com|co|net|org|io|me|app|bet|info|xyz|link|ly|site|online|club|shop|gg|tv)\b|(?:\d[\s.()-]{0,2}){9,}", re.IGNORECASE)
"""An address, a mobile or a page in a name others will read."""
FIGURES: Final = tuple(str.maketrans("0134579", x) for x in ("oieastg", "oleastg"))
"""The figures that are written for a letter: «Pred1g0l», «Predigo1»."""
OWN_LETTERS: Final = "ßæœøłđıÆŒØŁĐ"
"""The Latin letters that are not one of the alphabet with a mark on it."""


def fold(text: str) -> str:
    """A name without case, accents, spaces, dots nor hyphens, to compare it."""
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[\s.\-_]", "", plain).casefold()


def of_the_house(name: str) -> bool:
    """Whether a name passes for PrediGol's own."""
    said = fold(name)
    return any(x in RESERVED or "predigol" in x for x in (said, *(said.translate(f) for f in FIGURES)))


def _latin(c: str) -> bool:
    return unicodedata.normalize("NFD", c)[0].isascii() or c in OWN_LETTERS or c == "\u2019"


def clean(raw: str) -> str | None:
    """The name as it is kept, or None for one a reader cannot take: 3 to 24 letters (of the Latin alphabet: the others hold letters that look the same) and figures,
    with spaces, dots, hyphens or apostrophes between them («Laura M.»)."""
    name = " ".join(unicodedata.normalize("NFC", raw).split())
    if SHAPE.fullmatch(name) is None or not all(_latin(c) for c in name) or ELSEWHERE.search(name) or of_the_house(name):
        return None
    return name


__all__ = ["ELSEWHERE", "RESERVED", "clean", "fold", "of_the_house"]
