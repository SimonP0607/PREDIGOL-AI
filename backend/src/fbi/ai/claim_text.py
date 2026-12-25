"""What the sentence of a web fact may say about where it comes from (IA-552, fifth axis «Noticias, investigación y fuentes», step 1). Pure:
no database, no clock, no setting, no model.

WHY. The web extractor of production (``fbi.ai.collectors``) reads the search results of a match numbered by the server (``R1`` .. ``Rn``)
and writes one sentence per fact. Measured in production on 24 Dec 2026 over the facts of 14 days a reader may be shown:

* 1,710 of the 10,641 summaries the news cards showed named a result by its number - «Según R4, Fuat Bavuk está en tratamiento»,
  «R2 indica que Tramoni está ausente», «contradice R1». The number is the server's own, of one call: no reader can resolve it, and the
  card already names the outlet and links to it. The English summaries inherited it (1,222 of 9,726: «According to R2, ...»).
* A tail about what the page does NOT say - «; el texto no precisa si se perderá el partido», «; no se indica el motivo», «, sin detallar
  la causa»: a note of the extractor about its own reading, not something that happened.

WHAT IT DOES. ``tidy`` gives the same sentence without the numbers and without those tails; ``tidy_en`` does it for an English summary
already stored. Nothing is ever added that the sentence did not say - the only words this module writes are «la fuente» and «otra(s)
fuente(s)» (``the source`` in English) - and nothing here decides what a fact is worth: its status is the server's (``fbi.ai.evidence``),
its source is the row's.

HOW, clause by clause (a clause ends at «;» or at the end of a sentence):

* A number that OPENS the sentence («Según R4, ...», «R2 indica que ...») is the extractor's way of attributing what it read (1,402 of the
  1,710): the attribution goes, the fact stays.
* A LATER clause that names a number is the extractor comparing results («; contradice R1, que lo sitúa como suplente», «. Además aparece
  en las listas de R1 y R2»): it goes whole. Whether two sources contradict each other is the server's to decide, by its rules, and the
  card says so with its status - not a sentence written inside one of them.
* So does the end of the first clause from a «, aunque / pese a que / lo que / según ...» that leads to a number.
* A number still left in the first clause is told by whose result it is - «la fuente» for the item's own, «otra fuente» for another.
  The item's own number is known when the sentence is written (``own``: in the extraction call). Read back from a stored row
  (``own=None``) the mapping no longer exists: a clause that names ONE result and compares nothing («aparece como lesionado en R1», «la
  tabla de R1 indica ...») is describing the page the item was read from, and that is «la fuente»; one that names two, or sets a result
  against something («contradice», «coincide con»), is not shown (``None``) - saying «la fuente» of what may be another outlet would put
  words in the wrong mouth. The card then is worded from its kind, player and team, as it is for a summary that does not read as Spanish.

IA-556 (25 Dec 2026: 38 of the 159 web facts written since IA-552 still named the text). What was left, read in production: a later
clause attributed to the text keeps what it says and loses the attribution («; según el artículo, se perderá el partido», «; el artículo
dice que se mantiene el núcleo titular»), as the first clause always did; «la previa» and «la noticia» are texts too; the notes «no
informa de bajas ni de alineación», «no contiene información sobre ...», «no fija fecha de publicación ...», «no hay estado de duda»
and «... citadas en el artículo» go; and a sentence that only says its page is for subscribers is not shown. Measured with this code
over the 14,469 web facts of 14 days: 126 summaries lose a note or an attribution and keep their fact, 3 are no longer shown.

WHAT IT NEVER DOES. It never touches a sentence that has nothing of this in it (it comes back to the letter). It never removes a hedge
about the FACT («no es una alineación confirmada», «puede cambiar», «no se confirma su ausencia»): only a clause about what the text
itself leaves unsaid. It never returns a sentence with a result number in it (each function ends on that check; a test holds it over
every case).
"""

from __future__ import annotations

import re
from typing import Final

ID: Final = r"(?:E:)?R[0-9]{1,2}"
"""A search result as the extraction call numbers it (``fbi.ai.collectors``: ``R1`` .. ``Rn``); «E:R4» is the same number written as a
reference of the readers' narrative."""
RESULT: Final = re.compile(rf"(?<![A-Za-z0-9]){ID}(?![A-Za-z0-9])")
_NUMBER: Final = re.compile(r"R[0-9]{1,2}")

SOURCE: Final = "la fuente"
OTHER: Final = "otra fuente"
OTHERS: Final = "otras fuentes"
SOURCE_EN: Final = "the source"

_SAYS: Final = (r"(?:indica|informa|reporta|se[ñn]ala|dice|afirma|recoge|apunta|confirma|menciona|asegura|anuncia|comunica|publica|detalla|"
                r"explica|cuenta|sostiene|adelanta|avanza|a[ñn]ade|precisa|destaca|revela)")
_SAYS_EN: Final = (r"(?:indicates|reports|says|states|notes|confirms|mentions|adds|writes|claims|explains|announces|reveals|suggests|"
                   r"shows|specifies|highlights)")
_NOTE: Final = r"(?:\s*\([^()]{0,90}\))?"
"""A note in brackets right after the number: «R1 (cyprusnewsdigest.com, 19 dic 2026)»."""

_LEAD_BY: Final = re.compile(rf"^(?:seg[uú]n|de acuerdo con|conforme a)\s+(?:el resultado\s+|la fuente\s+)?({ID}){_NOTE}\s*,\s*", re.I)
_LEAD_SAYS: Final = re.compile(rf"^(?:(?:el|la)\s+(?:resultado|fuente)\s+)?({ID}){_NOTE}\s+{_SAYS}\s+que\s+", re.I)
_LEAD_SUBJECT: Final = re.compile(rf"^(?:(?:el|la)\s+(?:resultado|fuente)\s+)?({ID}){_NOTE}\s+(?=\S)", re.I)
_BARE_NOTE: Final = re.compile(rf"\s*\(\s*{ID}\s*\)")
_NOTE_OPENS: Final = re.compile(rf"\(\s*{ID}\s*[,;:]\s*")
_NOTE_WITH: Final = re.compile(rf"\s*\([^()]*(?<![A-Za-z0-9]){ID}(?![A-Za-z0-9])[^()]*\)")
_RUN: Final = re.compile(rf"(?<![A-Za-z0-9]){ID}(?:\s*(?:,|y|e|o|ni)\s*{ID})*(?![A-Za-z0-9])")
_GOVERNS: Final = frozenset({
    "según", "segun", "en", "de", "con", "a", "por", "entre", "sobre", "ante", "contra", "desde", "que", "y", "e", "o", "ni", "pero", "aunque",
    "mientras", "pues", "porque", "cuando", "donde", "como", "contradice", "contradicen", "desmiente", "desmienten", "respalda", "respaldan",
    "corrige", "corrigen", "confirma", "confirman", "repite", "repiten"})
"""The word before a number that makes the number a source in the sentence («en R1», «la base de datos de R1»). After any other word - a
name, a noun: «el club Dynamo R4» - the number is a label stuck to what was already named, and it goes."""
_NEEDS_A: Final = frozenset({"contradice", "contradicen", "desmiente", "desmienten", "respalda", "respaldan", "corrige", "corrigen"})
_TURN: Final = re.compile(r",\s*(?:lo que|aunque|pese a que|a pesar de que|pero|mientras que|si bien|as[ií] que|ya que|seg[uú]n|en contraste con|"
                          r"a diferencia de|al contrario que|frente a)\s+", re.I)
"""Where the first clause turns to something else: «..., aunque R1 lo da como sancionado», «..., según el mismo texto que R1»."""
_COMPARES: Final = re.compile(r"\b(?:contradic\w*|contrast\w*|desmient\w*|desmint\w*|difier\w*|coincid\w*|a diferencia|al contrario|frente a|"
                              r"respecto a|mismo texto que|igual que|lo mismo que)\b", re.I)
"""Words that set one result against another. A clause with one of them may be naming a result that is not the item's own."""

_END: Final = re.compile(r"(;\s*|(?<=[a-záéíóúñü0-9)»\"']{2})[.!?]\s+(?=[A-ZÁÉÍÓÚÑ¿¡]))")
"""The end of a clause: «;», or the end of a sentence - never the full stop of an initial («T. Bloxham») or of a short abbreviation."""

_TEXT: Final = (r"(?:el|la|este|esta|dicho|dicha)\s+(?:texto|fuente|art[ií]culo|nota|p[aá]gina|publicaci[oó]n|informe|reporte|resultado|fragmento|"
                r"previa|noticia)")
_LEAVES_OUT: Final = (r"(?:indica|especifica|precisa|aclara|detalla|concreta|menciona|dice|informa|se[ñn]ala|aporta|ofrece|muestra|da|contiene|"
                      r"incluye|trae|recoge)")
_WHO_PLAYS: Final = (r"(?:bajas|lesiones|lesionados|sanciones|sancionados|suspensiones|disponibilidad|alineaci[oó]n|alineaciones|once|"
                     r"convocatoria|ausencias)")
"""IA-556: what the reader of who plays looks for in a page. «No informa de bajas» is its note that the page had none of it."""
_UNSAID: Final = re.compile(
    rf"(?:\b{_TEXT}\s+no\s+(?:se\s+)?{_LEAVES_OUT}\b"                                               # «el texto no precisa si ...»
    rf"|\bno\s+se\s+(?:indica|especifica|precisa|aclara|detalla|concreta|menciona|dice)\b"          # «no se indica el motivo»
    rf"|^(?:pero\s+|aunque\s+|y\s+)?no\s+(?:indica|especifica|precisa|aclara|detalla|concreta)\b"  # «no indica su disponibilidad»
    rf"|^(?:pero\s+|aunque\s+|y\s+)?no\s+hay\s+(?:fecha|datos|informaci[oó]n|m[aá]s\s+detalles|detalles|nombres|estado\s+de\s+duda)\b"
    rf"|^(?:pero\s+|aunque\s+|y\s+)?no\s+fija\s+(?:una\s+|la\s+)?fecha\b"                           # IA-556: «no fija fecha de publicación ...»
    rf"|^(?:pero\s+|aunque\s+|y\s+)?no\s+(?:contiene|incluye|trae)\s+(?:informaci[oó]n|datos|detalles|nombres|noticias|novedades)\b"
    rf"|^(?:pero\s+|aunque\s+|y\s+)?no\s+informa\s+(?:de|sobre)\s+(?:la\s+|las\s+|los\s+|el\s+|su\s+)?{_WHO_PLAYS}\b"
    rf"|\b{_TEXT}\s+est[aá]\s+cortad[oa]\b"
    rf"|^(?:la|esta|dicha)\s+contradicci[oó]n\b)", re.I)
"""A clause about what the text leaves unsaid, or about the extractor's own comparing. The verbs are the ones of a reading («precisa»,
«detalla»), never the ones of a hedge about the fact («confirma», «espera», «descarta»): «no se confirma su ausencia» stays."""
_ONLY_UNSAID: Final = re.compile(
    rf"^(?:{_TEXT}\s+no\s+(?:se\s+)?{_LEAVES_OUT}\b|no\s+se\s+(?:indica|especifica|precisa|aclara|detalla|concreta|menciona)\b)", re.I)
"""A sentence that OPENS by what the text does not say tells nothing that happened."""
_WITHOUT_SAYING: Final = re.compile(r",\s*sin\s+(?:detallar|precisar|indicar|especificar|concretar|aclarar|mencionar)\b[^;.]*", re.I)
_BUT_UNSAID: Final = re.compile(r"(?:,\s*|(?<=\))\s+)pero\s+no\s+(?:indica|precisa|aclara|especifica|detalla|concreta|contiene|incluye|trae)\b[^;.]*",
                                re.I)
"""IA-556: also «... pero no contiene información sobre bajas ni alineaciones», and after a bracket: only a text «contains» or «brings»."""
_BUT_TEXT_UNSAID: Final = re.compile(
    r",\s*(?:pero|aunque|y)\s+no\s+(?:dice|menciona|informa|se[ñn]ala|aporta|indica|precisa|aclara|especifica|detalla|concreta)\b[^;.]*", re.I)
"""Only after «El texto dice que ...»: there the one who «no dice» is the text."""
_TEXT_UNSAID: Final = re.compile(r"^(?:pero\s+|aunque\s+|y\s+)?no\s+(?:dice|menciona|informa|se[ñn]ala|aporta)\b", re.I)
"""...and so is the one of a later clause: «El artículo dice que el equipo tiene entrenador nuevo; no informa de bajas»."""
_LEAD_TEXT: Final = re.compile(rf"^seg[uú]n\s+{_TEXT}\s*,\s*", re.I)
_LEAD_TEXT_SAYS: Final = re.compile(rf"^{_TEXT}\s+{_SAYS}\s+que\s+", re.I)
_TAIL_BY_TEXT: Final = re.compile(rf",?\s+seg[uú]n\s+{_TEXT}(?=\s*[.;,]|\s*$)", re.I)
_CITED_IN_TEXT: Final = re.compile(rf"\s+citad[oa]s?\s+en\s+{_TEXT}(?=\s*[.;,]|\s*$)", re.I)
"""IA-556: «Stroud está entre las bajas de Hull citadas en el artículo» - where the absences are cited is the card's source."""
_PAYWALL: Final = re.compile(r"\b(?:reservad[oa]s?|restringid[oa]s?|disponibles?)\s+(?:solo\s+)?(?:a|para)\s+(?:los\s+)?suscriptores\b", re.I)
"""IA-556: «El informe de lesiones de ... está reservado a suscriptores, por lo que no hay nombres disponibles» tells nothing that
happened: the page could not be read."""

_LEAD_BY_EN: Final = re.compile(rf"^(?:according to|per)\s+({ID}){_NOTE}\s*,\s*", re.I)
_LEAD_SAYS_EN: Final = re.compile(rf"^({ID}){_NOTE}\s+{_SAYS_EN}\s+that\s+", re.I)
_LEAD_SUBJECT_EN: Final = re.compile(rf"^({ID}){_NOTE}\s+(?=\S)", re.I)
_UNSAID_EN: Final = re.compile(
    r"(?:\bthe\s+(?:text|source|article|page|report|piece)\s+(?:does|did)\s+not\s+(?:say|state|specify|indicate|mention|give|detail|clarify)\b"
    r"|\b(?:is|are|was|were)\s+not\s+(?:stated|specified|indicated|given|mentioned)\b"
    r"|^no\s+(?:date|reason|details?|further\s+details?|timeline)\s+(?:is|are|was|were)\s+(?:given|stated|specified|indicated|mentioned)\b)", re.I)

MIN_WORDS: Final = 3
"""A sentence left with fewer words than this said nothing but the number or the tail: it is not shown."""
_WORD: Final = re.compile(r"[^\W\d_]+")


def names_result(text: str | None) -> bool:
    """Whether a text names a search result by its number (pure)."""
    return bool(text) and RESULT.search(text or "") is not None


def _number(token: str) -> str:
    found = _NUMBER.search(token)
    return found.group(0).upper() if found else token.upper()


def _capital(text: str) -> str:
    return text[:1].upper() + text[1:] if text else text


def _whose(token: str, own: str | None) -> str:
    """«la fuente» for the item's own result (or for the one that opens the sentence, when nobody knows which is the item's), «otra
    fuente» for another."""
    return SOURCE if own is None or _number(token) == _number(own) else OTHER


def _lead(text: str, own: str | None) -> str:
    """The sentence without the number that opens it."""
    m = _LEAD_BY.match(text)
    if m:
        rest = text[m.end():]
        return _capital(rest) if _whose(m.group(1), own) == SOURCE else f"Según {OTHER}, {rest}"
    m = _LEAD_SAYS.match(text)
    if m and _whose(m.group(1), own) == SOURCE:
        return _capital(text[m.end():])
    m = _LEAD_SUBJECT.match(text)
    if m:
        return f"{_capital(_whose(m.group(1), own))} {text[m.end():]}"
    return text


def _clauses(text: str) -> list[tuple[str, str]]:
    """The clauses of a sentence, each with the mark that ends it («; » or «. »)."""
    pieces = _END.split(text)
    return [(pieces[i].strip(), ("; " if pieces[i + 1].startswith(";") else " ") if i + 1 < len(pieces) else "")
            for i in range(0, len(pieces), 2)]


def _before_the_turn(clause: str) -> str:
    """The first clause up to the turn that leads to a number («..., aunque R1 lo da como sancionado»), for as long as what is left still
    says something; the clause as it is otherwise."""
    while True:
        numbers = list(RESULT.finditer(clause))
        turns = [t for t in _TURN.finditer(clause) if numbers and t.start() < numbers[-1].start()]
        if not turns or len(_WORD.findall(clause[:turns[-1].start()])) < MIN_WORDS:
            return clause
        clause = clause[:turns[-1].start()]


def _the_only(clause: str) -> str | None:
    """The one result a clause names, when it names one alone and sets it against nothing: the page the item was read from."""
    numbers = {_number(n) for n in RESULT.findall(clause)}
    return next(iter(numbers)) if len(numbers) == 1 and not _COMPARES.search(clause) else None


def _inside(clause: str, own: str) -> str:
    """Every number left in the first clause told by whose result it is - only when the item's own number is known."""
    def phrase(m: re.Match[str]) -> str:
        before = clause[:m.start()].rstrip()
        word = _WORD.search(before[::-1])
        prev = word.group(0)[::-1].lower() if word and word.start() == 0 else ""
        opens = not before or before[-1] in ",;:(¿¡"
        if not opens and prev not in _GOVERNS:
            return ""  # a label stuck to a name already written: «el club Dynamo R4»
        numbers = {_number(n) for n in _NUMBER.findall(m.group(0))}
        mine = _number(own) in numbers
        said = SOURCE if numbers == {_number(own)} else f"{SOURCE} y {OTHERS}" if mine else OTHER if len(numbers) == 1 else OTHERS
        return f"a {said}" if prev in _NEEDS_A else said
    return _RUN.sub(phrase, clause)


def _finish(text: str) -> str | None:
    text = re.sub(r"\s+([,;:.])", r"\1", re.sub(r"\(\s*\)", "", text))
    text = re.sub(r"[,;:]\s*(?=[,;:.])", "", " ".join(text.split())).strip(" ,;:")
    if len(_WORD.findall(text)) < MIN_WORDS or RESULT.search(text):
        return None
    return text if text[-1] in ".!?…»\"')" else text + "."


def tidy(claim: str | None, *, own: str | None = None) -> str | None:
    """The sentence of a web fact without the numbers of the search results and without what the text «does not say», or None when what
    is left may not be shown (see the module's docstring). ``own`` is the number of the result the item came from, when it is known."""
    written = " ".join((claim or "").split())
    if not written:
        return None
    text = _NOTE_WITH.sub("", _NOTE_OPENS.sub("(", _BARE_NOTE.sub("", written))).strip()
    text = _lead(text, own)
    clauses = _clauses(text)
    first, mark = clauses[0]
    first = _before_the_turn(first)
    if RESULT.search(first):
        whose = own or _the_only(first)
        if whose is None:
            return None  # numbers inside the fact itself, and nobody knows which result is the item's own
        first = _inside(first, whose)
    by_the_text = _LEAD_TEXT_SAYS.match(first) is not None
    first = _LEAD_TEXT_SAYS.sub("", _LEAD_TEXT.sub("", first, count=1), count=1)
    if by_the_text:
        first = _BUT_TEXT_UNSAID.sub("", first)
    first = _CITED_IN_TEXT.sub("", _TAIL_BY_TEXT.sub("", _BUT_UNSAID.sub("", _WITHOUT_SAYING.sub("", first))))
    if _ONLY_UNSAID.match(first) or _PAYWALL.search(first):
        return None
    out = first.strip()
    for clause, next_mark in clauses[1:]:
        clause = _CITED_IN_TEXT.sub("", _TAIL_BY_TEXT.sub("", _WITHOUT_SAYING.sub("", clause)))
        if clause and not RESULT.search(clause) and not _UNSAID.search(clause) and not (by_the_text and _TEXT_UNSAID.match(clause)):
            # IA-556: a later clause attributed to the text itself («; según el artículo, se perderá el partido», «; el artículo dice que
            # se mantiene el núcleo titular») keeps what it says and loses the attribution, as the first one always did
            clause = _LEAD_TEXT_SAYS.sub("", _LEAD_TEXT.sub("", clause, count=1), count=1)
            out = f"{out.rstrip(' .;')}{'; ' if mark.startswith(';') else '. '}{clause}"
        mark = next_mark
    if out.rstrip(" .") == written.rstrip(" .") and not RESULT.search(written):
        return written  # nothing to take out: the sentence as it was written, to the letter
    return _finish(_capital(out))


def tidy_en(text: str | None) -> str | None:
    """An English summary already stored, without the numbers of the search results: the number that opens it goes (it is the item's own
    source, which the card names), a later clause that names one goes whole, and a summary that names one inside the fact itself is not
    shown. Pure."""
    written = " ".join((text or "").split())
    if not written:
        return None
    out = _NOTE_WITH.sub("", _NOTE_OPENS.sub("(", _BARE_NOTE.sub("", written))).strip()
    m = _LEAD_BY_EN.match(out) or _LEAD_SAYS_EN.match(out)
    if m:
        out = _capital(out[m.end():])
    else:
        m = _LEAD_SUBJECT_EN.match(out)
        if m:
            out = f"{_capital(SOURCE_EN)} {out[m.end():]}"
    clauses = _clauses(out)
    first, mark = clauses[0]
    if RESULT.search(first):
        return None
    for clause, next_mark in clauses[1:]:
        if clause and not RESULT.search(clause) and not _UNSAID_EN.search(clause):
            first = f"{first.rstrip(' .;')}{'; ' if mark.startswith(';') else '. '}{clause}"
        mark = next_mark
    if first.rstrip(" .") == written.rstrip(" .") and not RESULT.search(written):
        return written
    return _finish(_capital(first))


__all__ = ["MIN_WORDS", "OTHER", "OTHERS", "RESULT", "SOURCE", "SOURCE_EN", "names_result", "tidy", "tidy_en"]
