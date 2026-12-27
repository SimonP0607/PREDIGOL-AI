"""IA-589 (UX, 24-dic-2026): an absence is told once. A stored chronicle said who is out in the paragraph of his side - «Andre Onana y Mohamed Salah no
vestirán la camiseta por estar de permiso» - and again among the risks, with another certainty: «Un rumor sin confirmar señala que Andre Onana y
Mohamed Salah han abandonado la concentración».

``told_once`` leaves out, when a chronicle is served, a sentence of the risks that says of a player nothing but what the paragraph of a side has said of
him already: that he is out, or a doubt. Both languages lose the same sentence (they have the same ones, in the same order). What is stored does not
change, and neither does what the checks read. It stays when it names anybody else, when it tells that he may be back (that is news of him, and a risk
of its own), when it tells anything of the results or is about the line-ups, and when the code wrote it; the paragraph stays too, unless nothing is
left of it. Read on production on 27-dic-2026, the 1.013 chronicles of fourteen days: nine in a hundred told somebody's absence again. Pure."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

VERSION: Final = "told-once-v1"
SIDES: Final = frozenset({"home", "away"})
OUT: Final = re.compile(
    r"\b(?:bajas?|ausentes?|ausencias?|lesion\w*|sancion\w*|suspendid\w*|suspension\w*|permiso|dudas?|incert\w+|inciert\w+|descartad\w+|se pierden?|"
    r"se perdera\w*|fuera|convoca\w+|disponib\w+|no (?:cuentan?|viajan?|juegan?|jugaran?|podran?|podra|estaran?|estan?|vestiran?|participaran?|sera))\b")
"""The words of who plays and who does not, in a folded Spanish sentence."""
BACK: Final = re.compile(r"\b(?:volver\w*|vuelv\w+|regres\w+|retorn\w+|reaparec\w+|recuper\w+|mejor\w+|optimis\w+|apt[oa]s?|entren\w+)\b")
"""The words of a player who may be back: a risk of its own, whatever was told of him."""
ELSE: Final = re.compile(r"\b(?:alineaci\w+|onces?|formaci\w+|sin ganar|sin perder|ha(?:n)? (?:perdido|ganado|empatado)|derrotas?|empates?|victorias?|"
                         r"racha|goles?|puntos?|tabla|descenso|ascenso)\b")
"""The words of anything else a risk may tell beside: the line-ups, the results, the table."""
_WORD: Final = re.compile(r"[^\W\d_][\w'\u2019-]*", re.UNICODE)
_ACCORDING: Final = re.compile(r"\b[Ss]egún (?:(?:el|la|los|las|un|una|www\.\S+|[^\W\d_a-zà-ÿ][\w.'\u2019-]*|y|e|de|del|do|da)(?:\s+|(?=[,;.])))+")
"""«según The Northern Echo», «según Farioli y Record»: who says it, never of whom it is said."""
_SCORES: Final = re.compile(r"(?:suma|sumo|lleva|llevan|ha marcado|marco|marca|anoto|anota|acumula|firma|es el maximo|con \d+ goles)\b")
_OPENERS: Final = frozenset(
    ["a", "al", "ambas", "ambos", "ante", "aun", "aunque", "como", "con", "contra", "de", "del", "desde", "dos", "el", "en", "entre", "es", "esta", "este", "estos", "hay", "hoy", "informes", "la", "las", "lo", "los", "ni", "no", "otra", "otras", "otro", "otros", "para", "pese", "por", "segun", "si", "sigue", "siguen", "sin", "sobre", "su", "sus", "tambien", "tampoco", "tras", "tres", "un", "una", "unas", "uno", "unos", "varias", "varios", "ya"])
"""The words a sentence opens with, capital and all, that name nobody."""


_LINKS: Final = frozenset(["de", "da", "dos", "do", "del", "van", "der", "den", "von", "el", "al", "la", "di", "bin", "ben"])
"""The small words inside a name."""


def _fold(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn").replace("\u2019", "'")


@dataclass(frozen=True)
class Name:
    """A name as a sentence writes it: «C. Norgaard», «Andre Onana», «Zubimendi», «Virgil van Dijk»."""

    words: tuple[str, ...]
    initial: str | None
    end: int

    @property
    def first(self) -> str | None:
        """The letter of his first name, when the sentence gives one."""
        return self.initial or (self.words[0][0] if len(self.words) > 1 else None)

    def same(self, other: Name) -> bool:
        """Whether both may be the same man: a surname in common, and no two different first letters."""
        return ((self.words[-1] in other.words or other.words[-1] in self.words)
                and (self.first is None or other.first is None or self.first == other.first))


def names(text: str) -> list[Name]:
    """The names of a sentence: its words with a capital, the ones that go together as one - never the word that only opens it."""
    found: list[Name] = []
    words: list[str] = []
    initial: str | None = None
    end, last, opens = 0, 0, True

    def close() -> None:
        nonlocal words, initial
        if words:
            found.append(Name(tuple(words), initial, end))
        words, initial = [], None

    for m in _WORD.finditer(text):
        word, gap = _fold(m.group(0)), text[last:m.start()]
        letter = m.group(0)[0].isupper() and len(m.group(0)) == 1 and text[m.end():m.end() + 1] == "."
        together = gap == " " if words else initial is not None and gap in (". ", ".")
        if letter:
            close()
            initial = word
        elif m.group(0)[0].isupper() and (together or not opens or word not in _OPENERS):
            if not together:
                close()
            words.append(word)
            end = m.end()
        elif not (words and gap == " " and word in _LINKS):
            close()
        last = m.end()
        opens = not letter and text[last:last + 2] in (". ", "? ", "! ")
    close()
    return found


def _sentences(section: Any) -> list[Mapping[str, Any]]:
    return [s for s in (section.get("sentences") or []) if isinstance(s, Mapping)] if isinstance(section, Mapping) else []


def again(es: Sequence[Any], known: Sequence[str] = ()) -> frozenset[int]:
    """The places, in the risks of a Spanish chronicle, of the sentences that only tell again who is out. ``known``: the names of the match that are
    no player (its two sides, its competition, the outlets it cites)."""
    others = [{_fold(w) for w in _WORD.findall(x)} for x in known]

    def players(text: str) -> list[Name]:
        return [n for n in names(text) if not any(set(n.words) <= other for other in others)]

    told: list[Name] = []
    for section in es:
        if isinstance(section, Mapping) and section.get("key") in SIDES:
            for s in _sentences(section):
                text = _ACCORDING.sub(" ", str(s.get("text") or ""))
                if OUT.search(_fold(text)):
                    told += [n for n in players(text) if _SCORES.match(_fold(text[n.end:]).lstrip(" ,")) is None]
    out: set[int] = set()
    for section in es:
        if isinstance(section, Mapping) and section.get("key") == "risks":
            for i, s in enumerate(_sentences(section)):
                text = _ACCORDING.sub(" ", str(s.get("text") or ""))
                named, folded = players(text), _fold(text)
                if s.get("by") is None and named and all(any(n.same(x) for x in told) for n in named) and OUT.search(folded) \
                        and not BACK.search(folded) and not ELSE.search(folded):
                    out.add(i)
    return frozenset(out)


def told_once(es: Sequence[Any], en: Sequence[Any], known: Sequence[str] = ()) -> tuple[list[Any], list[Any]]:
    """The two languages of a chronicle without those sentences; as they were when the two do not have the same risks."""
    gone = again(es, known)
    risks = [next((x for x in body if isinstance(x, Mapping) and x.get("key") == "risks"), None) for body in (es, en)]
    if not gone or risks[0] is None or risks[1] is None or len(_sentences(risks[0])) != len(_sentences(risks[1])):
        return list(es), list(en)

    def without(body: Sequence[Any]) -> list[Any]:
        kept: list[Any] = []
        for x in body:
            if isinstance(x, Mapping) and x.get("key") == "risks":
                left = [s for i, s in enumerate(_sentences(x)) if i not in gone]
                if left:
                    kept.append({**x, "sentences": left})
            else:
                kept.append(x)
        return kept
    return without(es), without(en)


__all__ = ["VERSION", "Name", "again", "names", "told_once"]
