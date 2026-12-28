"""The women's and the age-group sides, inside a sentence, by the name the pages give them (IA-613; UX-550 did it with the names of the pages).

The provider marks them «Arsenal W» and «Chelsea U21». Since the owner's yes of 27 December 2026 a page writes «Arsenal Femenino» and «Chelsea Sub-21»,
and the chronicle below still said «Manchester United W llega invicto en 10 partidos». As with the words of football (``said_here``), the sentence is
told so on its way out: nothing stored changes, nor the checks that read it.

A chronicle names more sides than the two that play, and its writer tells some in Spanish («al Bayern Múnich W»): so it is the mark that is read, and only
in a match whose own sides carry it - there, a «W» after a name is no word of the sentence. An initial is none either («ante W. Renard», «Según W. Faes»)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final

VERSION: Final = "side-names-v1"

_WOMEN: Final = re.compile(r" W(?: U\d{2})?$")
_AGE: Final = re.compile(r" U\d{2}$")
_NO_NAME: Final = ("A|Al|Ante|Aunque|Con|Contra|Cuando|De|Del|Desde|El|En|Entre|Hasta|La|Las|Los|Mientras|Ni|O|Para|Pero|Por|Que|Según|Si|Sin|Sobre|Tras|Un|Una|Y|"
                   "According|After|Against|Also|And|As|At|Before|But|By|For|From|If|In|On|Since|The|To|When|While|With|Without")
_MARK: Final = re.compile(rf"\b(?!(?:{_NO_NAME}) W)([A-ZÁÉÍÓÚÜÑÇÖØÅ0-9][\w.'\u2019&/-]*) W(?=U?\b)(?!\w)")
_U: Final = re.compile(r"(?<=[\w.)]) U(\d{2})\b")


@dataclass(frozen=True, slots=True)
class Marks:
    """The marks the two sides of a match carry."""

    women: bool = False
    age: bool = False
    national: bool = False

    def __bool__(self) -> bool:
        return self.women or self.age


def marks(*names: str | None, national: bool = False) -> Marks:
    """Those of a match, by the provider's names of its two sides."""
    known = [n.strip() for n in names if n]
    return Marks(any(_WOMEN.search(n) for n in known), any(_AGE.search(n) for n in known), national)


def told(text: str, of: Marks, *, spanish: bool = True) -> str:
    """The sentence with its sides by their names: «Arsenal Femenino», «Chelsea Sub-21»; a country's women, «México Femenina»; in English, «Arsenal
    Women», and «Chelsea U21» as it is (pure)."""
    if of.women:
        text = _MARK.sub(rf"\1 {('Femenina' if of.national else 'Femenino') if spanish else 'Women'}", text)
    if of.age and spanish:
        text = _U.sub(r" Sub-\1", text)
    return text


__all__ = ["VERSION", "Marks", "marks", "told"]
