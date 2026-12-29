"""How a word is joined to what comes before it in Spanish, as it is said (IA-637): «Botafogo e Inter», «Millonarios u Once Caldas». The sentences the code writes put
names where nobody reads them before they are shown, half of the leagues have an Inter, an Independiente or an Osasuna, and a model forgets it too. Pure: text."""

from __future__ import annotations

import re
from typing import Final

_I: Final = r"(?:[iíIÍİ]|[hH][iíIÍ])(?![aeouáéóúAEOUÁÉÓÚ])"
"""The sound of an i that is not the start of another vowel: not «Iago», «Ionikos» nor «hierro», before which «y» stays."""
_O: Final = r"[hH]?[oOóÓ]"
_STARTS_I: Final = re.compile(rf"[\"'«(\s]*{_I}")
_STARTS_O: Final = re.compile(rf"[\"'«(\s]*{_O}")
_AND: Final = re.compile(rf"\by (?=[\"'«(]?{_I})")
_OR: Final = re.compile(rf"\bo (?=[\"'«(]?{_O})")


def y(following: str) -> str:
    """«y», or «e» before what begins with the sound of an i."""
    return "e" if _STARTS_I.match(following) else "y"


def o(following: str) -> str:
    """«o», or «u» before what begins with the sound of an o."""
    return "u" if _STARTS_O.match(following) else "o"


def both(first: str, second: str) -> str:
    """The two, joined: «Getafe e Ittihad»."""
    return f"{first} {y(second)} {second}"


def told(text: str) -> str:
    """A whole sentence in Spanish with its joins as they are said."""
    return _OR.sub("u ", _AND.sub("e ", text))
