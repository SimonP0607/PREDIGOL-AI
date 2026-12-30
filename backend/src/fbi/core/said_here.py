"""The words of football as they are said in Colombia (IA-588; UX-507 did the same with the words of the pages).

The owner's yes of 26 December 2026: «las palabras de PrediGol, como se dicen en Colombia». What the code writes says them already. But a chronicle is
written by a model, a news item is told from an outlet of Madrid or of Buenos Aires, and what was stored last week is not written again: a page would say
«arquero» in its title and «portero» in the paragraph below. So every Spanish sentence a reader is shown goes through ``said_here`` on its way out: one
table, the same one for what was written yesterday and what is written tomorrow, and nothing stored changes - neither the text, nor the checks that read
it, nor the hash of a story.

    portero -> arquero · paradas -> atajadas · tiros a puerta -> tiros al arco · portería a cero -> arco en cero · encajar -> recibir ·
    plantilla -> nómina · entrenador, manager -> técnico · banquillo -> banca · prórroga -> tiempo extra · jornada -> fecha · fuera de juego -> fuera de lugar ·
    centrocampista -> mediocampista · vestuario -> camerino

And a draw is a draw (IA-652): «la derrota de 0-0 ante el Brentford», of a news item of Ipswich - Chelsea (30 Dec 2026), is «el empate 0-0», as the chronicle around it
says. Only a word right beside its score, and not when the sentence speaks of penalties, of extra time or of the aggregate, where somebody does lose a 1-1.

Three of them change their gender with their word, and the article before goes with it («en la prórroga» -> «en el tiempo extra», «del banquillo» -> «de la
banca»). Two are said only of what they are in football: «encajar» of goals («encaja en el esquema» stays), «parada» of a goalkeeper («la parada de
selecciones» stays); and «a puerta cerrada» is no shot. A name is never touched: a word that opens with a capital inside a sentence is somebody's or
somewhere's («Portero» of a surname, «La Jornada» of a newspaper)."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Final

VERSION: Final = "said-here-v1"

_NUMBERS: Final = (r"(?:\d+(?:[.,]\d+)?|un|una|uno|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieciséis|diecisiete|"
                   r"dieciocho|diecinueve|veinte)")
_HOW_MANY: Final = (r"(?:(?:al menos|solo|sólo|apenas|más de|menos de|casi|unos|hasta|también|además|ya|un total de|un promedio de|una media de|el|los|sus?|"
                    r"otros?|varios|muchos|pocos|demasiados|tantos|menos|más)\s+)*")
_GOALS: Final = rf"{_HOW_MANY}(?:{_NUMBERS}|gol(?:es)?|tantos?)\b"
_IN_MATCHES: Final = rf"en\s+{_HOW_MANY}{_NUMBERS}\b"

_RECEIVE: Final[dict[str, str]] = {
    "encajar": "recibir", "encaja": "recibe", "encajan": "reciben", "encajó": "recibió", "encajaron": "recibieron", "encajando": "recibiendo",
    "encajaba": "recibía", "encajaban": "recibían", "encajará": "recibirá", "encajarán": "recibirán", "encajaría": "recibiría", "encajarían": "recibirían",
    "encaje": "reciba", "encajen": "reciban", "encajado": "recibido", "encajada": "recibida", "encajados": "recibidos", "encajadas": "recibidas"}

Swap = str | Callable[[re.Match[str]], str]


def _the_other_gender(word: str, *, plural: str, to_masculine: bool) -> Callable[[re.Match[str]], str]:
    """The word whose gender is the other one, with the article, the preposition or the demonstrative that stands before it."""
    masculine = {"la": "el", "las": "los", "una": "un", "unas": "unos", "esta": "este", "esa": "ese", "aquella": "aquel", "otra": "otro", "la misma": "el mismo",
                 "de la": "del", "a la": "al", "la primera": "el primer", "la segunda": "el segundo", "primera": "primer", "segunda": "segundo", "ninguna": "ningún", "toda la": "todo el", "propia": "propio",
                 "nueva": "nuevo", "cada": "cada", "su": "su", "sus": "sus"}
    feminine = {"el": "la", "los": "las", "un": "una", "unos": "unas", "este": "esta", "ese": "esa", "aquel": "aquella", "otro": "otra", "el mismo": "la misma",
                "del": "de la", "al": "a la", "nuevo": "nueva", "propio": "propia", "ningún": "ninguna", "todo el": "toda la", "cada": "cada", "su": "su",
                "sus": "sus"}
    table = masculine if to_masculine else feminine

    def swap(m: re.Match[str]) -> str:
        before, many = m.group("before"), m.group("word").lower().endswith("s")
        said = plural if many else word
        if not before:
            return said
        lead = " ".join(before.split())
        own = table.get(lead.lower(), lead)
        return f"{own[:1].upper() + own[1:] if lead[:1].isupper() else own} {said}"
    return swap


_FEMININE_LEAD: Final = r"(?:(?P<before>de la|a la|toda la|la misma|la primera|la segunda|las?|unas?|esta|esa|aquella|otra|primera|segunda|ninguna|propia|nueva)\s+)?"
_MASCULINE_LEAD: Final = r"(?:(?P<before>del|al|todo el|el mismo|el|los|un|unos|este|ese|aquel|otro|propio|nuevo|ningún)\s+)?"


def _receive(m: re.Match[str]) -> str:
    return _RECEIVE[m.group("verb").lower()]


_DRAWN: Final = r"\s+(?:de\s+|por\s+|con\s+)?(?P<score>(?P<n>\d{1,2})\s?[-\u2013]\s?(?P=n))\b(?![^.]*(?:penal|penalti|tanda|global|extra|prórroga))"
_TO_DRAW: Final = _the_other_gender("empate", plural="empates", to_masculine=True)


_VERB: Final = rf"\b(?P<verb>{'|'.join(sorted(_RECEIVE, key=len, reverse=True))})"


_SWAPS: Final[tuple[tuple[re.Pattern[str], Swap], ...]] = tuple((re.compile(p, re.I), s) for p, s in (
    # the goalkeeper and his goal
    (r"\bentrenador(?P<f>a?) de porteros\b", lambda m: f"preparador{m.group('f')} de arqueros"),
    (r"\bporteros\b", "arqueros"), (r"\bporteras\b", "arqueras"), (r"\bportero\b", "arquero"), (r"\bportera\b", "arquera"),
    (r"\ba portería\b(?! a cero)", "al arco"), (r"\ben portería\b", "en el arco"),
    (_FEMININE_LEAD + r"(?P<word>porterías?)\b", _the_other_gender("arco", plural="arcos", to_masculine=True)),
    (r"\b(?P<goal>arcos?) a cero\b", lambda m: f"{m.group('goal')} en cero"),
    (r"\ba puerta\b(?!\s+cerrada)", "al arco"),
    (rf"\b(?P<many>{_NUMBERS}|gran(?:des)?|varias|muchas|más|sus|buenas?|dobles?)\s+paradas?\b(?!\s+(?:de selecciones|internacional|por))",
     lambda m: f"{m.group('many')} {'atajadas' if m.group(0).lower().endswith('s') else 'atajada'}"),
    (r"\bparadas?(?=\s+(?:del?\s+(?:su\s+|la\s+|el\s+)?(?:arquer[oa]|penaltis?|penales?)|por partido)\b)",
     lambda m: "atajadas" if m.group(0).lower().endswith("s") else "atajada"),
    # the goals against
    (r"\b(?P<sin>sin|no) encajar(?:\s+(?:goles|gol alguno|ningún gol|tantos))?\b", lambda m: f"{m.group('sin')} recibir goles"),
    (rf"{_VERB}(?=\s+{_GOALS})", _receive),
    (rf"{_VERB}(?=\s+{_IN_MATCHES})", lambda m: f"{_receive(m)} goles"),
    (r"\b(?P<goals>gol(?:es)?|tantos?)(?P<so>(?:\s+(?:\w+\s+){0,2}))?\s*(?P<verb>encajad[oa]s?)\b",
     lambda m: f"{m.group('goals')}{m.group('so') or ' '}{_RECEIVE[m.group('verb').lower()]}"),
    (r"\b(?P<have>ha|han|había|habían|hayan?|lleva|llevan)\s+(?P<verb>encajad[oa]s?)\b", lambda m: f"{m.group('have')} {_RECEIVE[m.group('verb').lower()]}"),
    # the squad, the coach and the bench
    (r"\bplantillas\b", "nóminas"), (r"\bplantilla\b", "nómina"),
    (r"\bexentrenadores\b", "extécnicos"), (r"\bexentrenador\b", "extécnico"), (r"\bexentrenadora\b", "extécnica"),
    (r"\bentrenadores\b", "técnicos"), (r"(?<!general )\bm[aá]nagers\b(?! general)", "técnicos"), (r"(?<!general )\bm[aá]nager\b(?! general)", "técnico"),
    (r"\bentrenadoras\b", "técnicas"), (r"\bentrenadora\b", "técnica"), (r"\bentrenador\b", "técnico"),
    (_MASCULINE_LEAD + r"(?P<word>banquillos?)\b", _the_other_gender("banca", plural="bancas", to_masculine=False)),
    (r"\bvestuarios\b", "camerinos"), (r"\bvestuario\b", "camerino"),
    # a draw told as a defeat or a win
    (_FEMININE_LEAD + r"(?P<word>derrota|victoria)" + _DRAWN, lambda m: f"{_TO_DRAW(m)} {m.group('score')}"),
    (r"\btriunfo" + _DRAWN, lambda m: f"empate {m.group('score')}"),
    # the match and the calendar
    (_FEMININE_LEAD + r"(?P<word>prórrogas?)\b", _the_other_gender("tiempo extra", plural="tiempos extra", to_masculine=True)),
    (r"\bdel jornada\b", "de la fecha"), (r"\bjornadas\b", "fechas"), (r"\bjornada\b", "fecha"),
    (r"\bfueras de juego\b", "fueras de lugar"), (r"\bfuera de juego\b", "fuera de lugar"),
    (r"\bcentrocampistas\b", "mediocampistas"), (r"\bcentrocampista\b", "mediocampista"),
))
_ROUND: Final = re.compile(r"\bJornada(?=\s+\d)")
_ANY: Final = re.compile(r"porter|a puerta|parada|encaj|plantilla|entrenador|m[aá]nager|banquillo|vestuario|prórroga|jornada|de juego|centrocampista|"
                         r"(?:derrota|victoria|triunfo)\s+(?:\w+\s+)?\d", re.I)
"""What a sentence must have to be looked at: most have none, and are given back as they came."""


def _opens_a_sentence(text: str, at: int) -> bool:
    before = text[:at].rstrip()
    return not before or before[-1] in ".!?:«“\"¿¡(—-•\n"


def said_here(text: str) -> str:
    """A Spanish sentence with the words of football of Colombia; the same one when it has none of the others."""
    if not text or _ANY.search(text) is None:
        return text
    text = _ROUND.sub("Fecha", text)  # «para la Jornada 1»: a round with its number is nobody's name
    for pattern, swap in _SWAPS:
        def put(m: re.Match[str], swap: Swap = swap) -> str:
            was, opens = m.group(0), _opens_a_sentence(m.string, m.start())
            if not opens and any(w[:1].isupper() for w in was.split()):
                return was  # a name: «La Jornada», «Portero»
            now = swap if isinstance(swap, str) else swap(m)
            return now[:1].upper() + now[1:] if was[:1].isupper() else now
        text = pattern.sub(put, text)
    return text


__all__ = ["VERSION", "said_here"]
