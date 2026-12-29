"""A sentence for a Spanish reader, in Spanish and in nothing else (IA-640). Pure.

PrediGol's readers go through pages in many languages and answer in Spanish, and now and then a word stays as the outlet wrote it. Read in December 2026:

* the chronicles of the 13th to the 27th, 15,592 different sentences of 1,060 matches: fifty with a word of another language («la coscia», «una entorse», «sus
  expected goals») and one written whole in English; on the 28th, one more told a coach's words half in Portuguese («avisou que seria traiçoeiro valorizar o
  momento»), as its piece of news did. In the 7,643 sentences of the English half, none;
* the news of 15 days, 12,316 different sentences on their cards: some two in a hundred («Mehmet es sakat», «está squalificato», «con blessure au genou»), and
  a player told in his own alphabet with his name beside it («حامد الغامدي (Hamed Al-Ghamdi) está ausente»).

So, for the cards and for the chronicle alike:

* ``in_spanish``: the words that came, each with the Spanish one and its article made right («en la coscia» → «en el muslo»); a name in the letters a reader can
  read; and what is said twice, once («está suspendido (gesperrt)»);
* ``half_told``: what is left. With a name in another alphabet, with two words or more of another language, or cut half-way («antes empató… ganó 3-0 fuera de casa»:
  seven of the chronicles' and seven of the cards', every one of them cut or correcting itself), the sentence is not shown: the chronicle goes without it and the card
  is worded from its kind, its player and its team.

No name, no number and no fact of a sentence changes.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Final

from fbi.core import spanish

Said = str | Callable[[re.Match[str]], str]


def _words(text: str) -> frozenset[str]:
    return frozenset(text.split())


# ── which words are of another language ──

TOO_MANY: Final = 2
"""The words of another language with which a sentence is not in Spanish: one alone is a slip a reader understands, or the name of an outlet."""
_ALSO_SPANISH: Final = _words("""
    le les van mas sera sur des di he has son era no uno me te se si nada tan os da pas del per final contra este esta esa une ne fra met hora das as sin bar gol
    fan deve via plus mister match on in out quinto sido indique ve au""")
"""Words of ``spanish.OTHER`` that Spanish writes too, or that come in the name of a club, a person or an outlet."""
_OF_NAMES: Final = _words("da do dos das de del dello della di du van von der den ter ten la le el al y e i et of the and na is to")
"""The small words inside a name: «Bola na Rede», «Omonia 29is Maiou», «Le Pays du Valois», «Corriere dello Sport»."""
_MORE: Final = _words("""
    more than they when while into over under home away win wins lost side season boss striker squad both also said says told without between before latest defeat was
    valorizar dele dela deles delas eles elas você pelos pelas nas foram então depois ontem hoje amanhã quem onde sulla sulle questo questa quando
    perché dopo prima già più così però stato stata avant après sans mais aussi blessé blessés choix devrait waarschijnlijk vermoedelijk
    poate folosit meciul antrenor antrenorul jucătorul edildi sevk tedbirli eksik yok""")
"""And the ones that list does not have, of the languages the reports come in."""
_PAST_OF_PORTUGUESE: Final = re.compile(r"[a-zà-ÿ]{3,}ou")
"""«avisou», «lesionou»: no Spanish word ends so."""
_LETTER: Final = "[\u0370-\u1dff\u2e80-\ua4ff\uac00-\ud7ff\uf900-\ufaff\ufb1d-\ufdff\ufe70-\ufeff\uff66-\uffdc]"
"""A letter of an alphabet that is not ours: Greek, Cyrillic, Arabic, Thai, Japanese..."""
_IN_ANOTHER_ALPHABET: Final = re.compile(_LETTER)
_CUT: Final = re.compile(r"\.\.\.|…")


def _of_another(word: str) -> bool:
    if word in _OF_NAMES:
        return False
    return (word in spanish.OTHER and word not in _ALSO_SPANISH) or word in _MORE or _PAST_OF_PORTUGUESE.fullmatch(word) is not None \
        or any(c not in spanish.LETTERS for c in word)


def other_language(text: str) -> tuple[str, ...]:
    """The words of another language a Spanish sentence has, each once, in their order: the ones in lower case, since a name is of no language, and without the
    addresses of the outlets."""
    return tuple(dict.fromkeys(w for w in spanish.WORD.findall(spanish.SITE.sub(" ", text)) if len(w) > 1 and w == w.lower() and _of_another(w)))


def half_told(text: str) -> str | None:
    """Why a Spanish sentence is not shown (module docstring), or None when it can be."""
    if _CUT.search(text) is not None:
        return "is cut, or corrects itself, half-way (…)"
    if _IN_ANOTHER_ALPHABET.search(text) is not None:
        return "tells a name in another alphabet"
    left = other_language(text)
    return f"is not told in Spanish: {', '.join(left)}" if len(left) >= TOO_MANY else None


# ── the words that came, and the Spanish one ──

_QUOTE: Final = "['\"\u2018\u2019\u201c\u201d\u00ab\u00bb]"
_RUN: Final = rf"{_LETTER}+(?:[\s'\u2019.\u00b7\u30fb-]+{_LETTER}+)*"
_NAMES: Final[tuple[tuple[re.Pattern[str], str], ...]] = (
    (re.compile(rf"{_QUOTE}?{_RUN}{_QUOTE}?\s*\((?P<name>[A-ZÀ-Þ][^()]*)\)"), r"\g<name>"),  # «حامد الغامدي (Hamed Al-Ghamdi)»
    (re.compile(rf"\s*\([^()]*{_LETTER}[^()]*\)"), ""),  # «Ali Hussein (علي حسين)», «Pablo Sabbag (escrito 파블로 사바그)»
    (re.compile(rf";\s*(?:(?:pero|aunque)\s+)?(?:el|la|lo|se)\s[^;]*?(?:escrib|escrit|aparece|figura)[^;]*{_LETTER}[^;]*?(?=;|\.?$)"), ""))  # «; el texto lo escribe como…»

_ARTICLES: Final[dict[str, tuple[str, str]]] = {
    "el": ("el", "la"), "la": ("el", "la"), "il": ("el", "la"), "le": ("el", "la"), "del": ("del", "de la"), "de la": ("del", "de la"), "della": ("del", "de la"),
    "al": ("al", "a la"), "a la": ("al", "a la"), "alla": ("al", "a la"), "nella": ("en el", "en la"), "un": ("un", "una"), "una": ("un", "una")}
"""The article before the word, as it is written: the one of a masculine and the one of a feminine."""
_BEFORE: Final = r"(?:\b(?P<art>(?i:de la|della|del|a la|alla|al|nella|el|la|il|le|una|un)) )?"
_NOUNS: Final[tuple[tuple[str, str, bool], ...]] = (
    ("coscia|cuisse|coxa", "muslo", False), ("ginocchio|genou|joelho|knee", "rodilla", True), ("caviglia|cheville|tornozelo|ankle", "tobillo", False),
    ("polpaccio|mollet|panturrilha", "pantorrilla", True), ("inguine|virilha|groin", "ingle", True), ("spalla|épaule|ombro", "hombro", False),
    ("entorse|distorsione", "esguince", False), ("trauma contusivo|knock", "golpe", False), ("pugno", "puñetazo", False), ("dubbio|dúvida", "duda", True),
    ("gara|partita", "partido", False), ("ballottaggio", "duelo por el puesto", False), ("preview|anteprima", "previa", True), ("comunicato", "comunicado", False),
    ("convocatória", "convocatoria", True), ("déplacement", "viaje", False), ("centrocampo", "mediocampo", False), (r"blessure|sakatl\u0131k", "lesión", True),
    (r"manager(?! (?:general|deportiv|de f[uú]tbol))", "técnico", False))
"""(as the outlet writes it, the Spanish word, whether it is a feminine). In lower case alone: «Football Manager» and «La Partita» are names."""
_HURT: Final[tuple[tuple[str, str], ...]] = (
    ("à la cheville", "de tobillo"), ("au genou", "de rodilla"), ("au pied", "en el pie"), ("à la jambe", "en la pierna"), ("à la cuisse", "en el muslo"),
    ("à l['\u2019]aine", "en la ingle"), ("aux côtes", "en las costillas"), ("à l['\u2019]épaule", "de hombro"), ("au mollet", "en la pantorrilla"), ("musculaire", "muscular"))
"""«blessure au genou» and the others."""
_ECHO: Final = "|".join((
    "unfit", "sidelined", "promoted", "scans", "cup-tied", "wound/knock", "jumper'?s? knee", "home end", "None reported", "No absences reported", "estado 'Inactive'",
    "angeschlagen", "gesperrt", "gelb-rot", "Sehnen[^()]{0,30}", "[Ss]prunggelenk", "malattia", "squalificat[oa]", "choix", "aux soins", "gêne", "reprise", "qualifié",
    "blessure[^()]{0,25}", r"bağ sakatl\u0131ğ\u0131", "Bildirilmiş eksik yok"))
"""What comes between brackets after its own Spanish words: «está suspendido (gesperrt)»."""
_SAID: Final = r"(?P<said>[^'\"\u2018\u2019\u201c\u201d\u00ab\u00bb()]{3,40})"


def _noun(said: str, feminine: bool) -> Callable[[re.Match[str]], str]:
    def put(m: re.Match[str]) -> str:
        art = m.group("art")
        if art is None:
            return said
        right = _ARTICLES[art.lower()][feminine]
        return f"{right.capitalize() if art[0].isupper() else right} {said}"
    return put


def _unread(m: re.Match[str]) -> str:
    """«tiene la nómina completa ("Đầy đủ đội hình")»: what the page writes, after the same in Spanish."""
    return "" if other_language(m.group("said")) else m.group(0)


def _translated(m: re.Match[str]) -> str:
    """«'va juca mâine' (jugará mañana)»: the Spanish between the brackets, when what is quoted is of another language."""
    return m.group("es") if other_language(m.group("said")) else m.group(0)


_TABLE: Final[tuple[tuple[str, Said], ...]] = (
    # what is said twice, once
    (rf"\s*\({_QUOTE}?(?:{_ECHO}){_QUOTE}?\)", ""),
    (rf"\s*\({_QUOTE}{_SAID}{_QUOTE}\)", _unread),
    (rf"{_QUOTE}{_SAID}{_QUOTE} \((?P<es>[a-záéíóúñ][^()]*)\)", _translated),
    (r"\b(?:blessure[^()]{0,20}|sakatl\u0131k|cezal\u0131|izinli|sakat|squalificato) \((?P<es>(?:lesi[oó]n|sancionad|apartad|lesionad)[^()]*)\)", r"\g<es>"),
    # who is out, who is in doubt
    *((rf"\bblessure {where}", f"lesión {said}") for where, said in _HURT),
    (r"\bes sakat\b", "está lesionado"), (r"\blesionados o sakat\b", "lesionados"), (r"\bsakat\b", "lesionado"), (r"\bsakatlar\b", "lesionados"),
    (r"\bcezal\u0131\b", "sancionado"), (r"\bizinli\b", "con permiso"),
    (r"\bsqualificato\b", "sancionado"), (r"\bsqualificati\b", "sancionados"), (r"\bdiffidato\b", "apercibido de sanción"), (r"\bdiffidati\b", "apercibidos de sanción"),
    (rf"{_QUOTE}Nessun assente comunicato{_QUOTE}", "ningún ausente"), (r"\bassente\b", "ausente"), (r"\bassenti\b", "ausentes"), (r"\bGiudice Sportivo\b", "juez deportivo"),
    (rf"\bcomo {_QUOTE}Da valutare{_QUOTE}", "como duda"), (rf"{_QUOTE}Da valutare{_QUOTE}", "por evaluar"), (r"\ben forte dubbio\b", "en seria duda"),
    (rf"\bfigura como {_QUOTE}Rientro alla (\d{{1,2}}){_QUOTE}", r"su regreso se espera en la fecha \1"), (r"\bentre los infortunados\b", "entre los lesionados"),
    (r"\bblessé de longue date\b", "lesionado de larga duración"), (r"\bblessé\b", "lesionado"), (r"\bblessés\b", "lesionados"),
    (r"\bblessures y suspensions\b", "lesiones y sanciones"), (r"\b(l[oa]s? dan?) por forfait\b", r"\1 como baja"),
    (r"\(krank\)", "(enfermo)"), (rf"{_QUOTE}Out - injured{_QUOTE}", "lesionado"), (r"\bproblemas medicales\b", "problemas médicos"),
    (r"\bjumper'?s knee\b", "tendinitis rotuliana"), (r" \(knock\)", ""), (r"\ben estado day-to-day\b", "que se evalúa día a día"), (r"\bday-to-day\b", "día a día"),
    (r"\b(control|test|examen) de fitness\b", r"\1 físico"), (r"\bprueba de fitness\b", "prueba física"), (r"\bproblemas de fitness\b", "problemas físicos"),
    (r"\bpor fitness\b", "por su estado físico"),
    # who plays, and the match
    (r"\bonze\b", "once"), (r"\b[Ll]os XI\b", "los onces"), (r"\b([Ee]l|[Uu]n|[Cc]omo|[Dd]el|[Aa]l|[Ss]u) XI\b", r"\1 once"), (r"\bde fora\b", "fuera"),
    (r"\b(?:con un|en(?: un)?) ballottaggio\b", "en duelo por el puesto"), (r"\bquasi certamente\b", "casi con seguridad"), (r"\bdevrait\b", "debería"),
    (r"\b([Ee]st)a (?:gara|partita)\b", r"\1e partido"), (r"\ba ridosso (?:della (?:partita|gara)|del (?:match|partido))\b", "poco antes del partido"),
    (r"\blatest match\b", "último partido"), (r"\bexpected goals\b", "goles esperados"),
    *((rf"{_BEFORE}\b(?:{p})\b(?!-)", _noun(said, feminine)) for p, said, feminine in _NOUNS))
_WORDS: Final = tuple((re.compile(p), said) for p, said in _TABLE)


def in_spanish(text: str) -> str:
    """A Spanish sentence without the words of another language copied from a report (module docstring)."""
    for rx, said in (*(_NAMES if _IN_ANOTHER_ALPHABET.search(text) is not None else ()), *_WORDS):
        text = rx.sub(said, text)
    return text


__all__ = ["TOO_MANY", "half_told", "in_spanish", "other_language"]
