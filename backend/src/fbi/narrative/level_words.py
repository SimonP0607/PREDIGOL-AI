"""How sure a piece of news is, in a reader's words (IA-596). Pure.

A piece of news reaches the writer of a chronicle with its level, and PROBABLE is PrediGol's own word for one outlet that says it and nobody official who
does. The writer attributes it («según Il Secolo XIX»), as it is asked to, and one chronicle in seven then told the level as well, as if the word said
something of the news: «Tutino sería titular en ataque, aunque la información es probable», «según una información probable», «un dato solo probable»
(26 and 27 Dec 2026, read by hand: 24 chronicles of 168; 214 sentences of 21 days in English). A piece of news is not probable: a match, a result, a
line-up may be. So, before a sentence is checked:

* the clause that only says the level goes away when the rest of the sentence already says who tells it («Según Il Secolo XIX, Tutino sería titular en
  ataque»);
* where nobody is named, the level is said as a reader understands it: «una información sin confirmar», «no está confirmada»;
* «un informe probable de la BBC» is «un informe de la BBC»: with its outlet beside it, the outlet is what is told.

A player who is a probable starter, a probable line-up and a return that is only probable are left as they are: there the word is the news. No fact, no
name and no number of a sentence changes, and a sentence that would end up without saying where it comes from is left as it was written.

``in_spanish``: the words of another language the writer copied from a report into a Spanish sentence («el onze probable», «una preview», «entre los
diffidati», «para esta gara»), each with the Spanish one."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable
from typing import Final

Named = Callable[[str], bool]
"""Whether a sentence says who tells it, the word «probable» apart (``fbi.narrative.job``: ``ATTRIBUTION``)."""

# ── Spanish ──
_ONE: Final = r"(?:informaci[oó]n|noticia|dato|informe|reporte|versi[oó]n|fuente)"
_MANY: Final = r"(?:informaciones|noticias|datos|informes|reportes|versiones|fuentes)"
_SO: Final = r"(?:solo |s[oó]lo |solamente |a[uú]n |todav[ií]a |tambi[eé]n )*"
_IS: Final = r"(?:es|son|sigue siendo|siguen siendo)"
_NOT: Final = (r"(?:,? (?:y|pero|ni) (?:a[uú]n |todav[ií]a )?(?:no )?(?:est[aá]n? )?(?:del todo )?confirmad[oa]s?|,? (?:y |pero )?no (?:confirmad[oa]s?|oficial(?:es)?)"
              r"|,? (?:y |pero )?sin confirmar(?! \w+ ))")
_END: Final = r"(?=[.;,]|$)"
_THE: Final = r"(?:la|las|el|los|esa|esta|ese|este|esos|esas|estos|estas|sus?)"
_CLAUSE_ES: Final = re.compile(
    rf"[,;] (?:"
    rf"(?:(?:aunque|pero|y|si bien) )?{_THE} (?:{_ONE}|{_MANY})(?: (?:de|sobre) (?:sus?|la|el|los|las) \w+)? {_SO}{_IS} {_SO}probables?"  # aunque la información es probable
    rf"|(?:(?:aunque|pero|y|si bien) )?(?:algo que |lo que )?(?:{_SO}{_IS} |se trata {_SO}de ){_SO}(?:una? )?(?:{_ONE}|{_MANY}) {_SO}probables?"  # (pero) es una información probable
    rf"|(?:aunque|pero|si bien|algo que) {_SO}{_IS} {_SO}probables?"  # pero es solo probable, algo que solo es probable
    rf"|(?:en )?(?:una? )?(?:{_ONE}|{_MANY}) {_SO}probables?"  # un dato probable, en una información probable
    rf"|seg[uú]n (?:una? )?(?:{_ONE}|{_MANY}) {_SO}probables?"  # …, según una información probable
    rf")(?:{_NOT})?{_END}", re.I)
_SAYS_SO_ES: Final = re.compile(
    rf"\b([Ss]eg[uú]n [^,;]{{2,80}}, )(?:una?|otr[oa]) {_ONE} {_SO}probable (?:indica|se[ñn]ala|dice|apunta|informa|a[ñn]ade|sostiene)(?: a| de)? que ")
_WHOSE_ES: Final = re.compile(rf"\b({_ONE}|{_MANY}) {_SO}probables? (?=de (?:la |el |los |las )?[A-ZÀ-Ý]|de (?:varios|distintos|otros) medios)", re.I)
_NOUN_ES: Final = re.compile(rf"\b({_ONE}|{_MANY})(?: que {_SO}{_IS})? {_SO}probables?\b({_NOT})?", re.I)
_VERB_ES: Final = re.compile(rf"\b(?P<head>(?P<noun>{_ONE}|{_MANY})\b(?: (?!no\b|que\b)[\w.\-]+){{0,10}}? )(?P<too>tambi[eé]n )?{_SO}{_IS} {_SO}probables?\b(?:{_NOT}(?: por el club)?)?", re.I)
_UNSURE_ES: Final = re.compile(r"\b(?:sin confirma\w+|no confirmad\w+|no (?:est[aá]n?|ha sido|han sido) (?:del todo )?confirmad\w+|no (?:lo |la |los |las )?ha confirmado|rumor\w*)\b", re.I)

# ── English ──
_SO_EN: Final = r"(?:only |still |just |also )*"
_ITEM: Final = r"(?:reports?|information|news|sources?|items?|previews?)"
_NOT_EN: Final = (r"(?:,? (?:and|but) (?:is |are )?(?:still |yet )?(?:not (?:yet |officially )?confirmed|unconfirmed)|,? not (?:yet |officially )?confirmed"
                  r"| rather than (?:confirmed|official)| only)")
_CLAUSE_EN: Final = re.compile(
    rf"[,;] (?:"
    rf"(?:(?:although|though|but|and|while) )?(?:(?:the|this|that|these|those|its|his|their) (?:{_ITEM}|status) |this |that |these |those |it )(?:is|are|remains?) {_SO_EN}(?:an? )?{_SO_EN}probable(?: {_ITEM})?"
    rf"|which (?:is|are) {_SO_EN}(?:an? )?{_SO_EN}probable(?: {_ITEM})?"
    rf"|(?:(?:in|with) )?(?:an? )?{_SO_EN}probable {_ITEM}"
    rf"|(?:according to|per) (?:an? )?probable {_ITEM}"
    rf")(?:{_NOT_EN}(?: by [^.;,]+)?)?{_END}", re.I)
_SAYS_SO_EN: Final = re.compile(rf"\b(According to [^,;]{{2,80}}, )(?:an?|another) {_SO_EN}probable report (?:indicates|says|states|suggests)(?: that)? ")
_WHOSE_EN: Final = re.compile(rf"\bprobable (?=(?:[A-Z][\w']+ )+{_ITEM}\b|{_ITEM} (?:from|by) (?:the )?[A-Z]|{_ITEM} from (?:several|various|different) )")
_NOUN_EN: Final = re.compile(rf"(?:\b(?P<a>[Aa]) )?\b(?P<p>[Pp])robable (?={_ITEM}\b)")
_VERB_EN: Final = re.compile(rf"\b(?P<head>{_ITEM}\b(?: (?!not\b|that\b|which\b)[\w.'\-]+){{0,10}}? (?:is|are)) {_SO_EN}probable\b(?! (?:to|that)\b)(?:{_NOT_EN})?", re.I)
_UNSURE_EN: Final = re.compile(r"\b(?:unconfirmed|not (?:been )?(?:yet |fully |officially )?confirmed|rumou?rs?)\b", re.I)


def _plain(word: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", word.lower()) if unicodedata.category(c) != "Mn")


def _ending(noun: str) -> str:
    """The ending of what is said of a noun of ``_ONE`` / ``_MANY``: «confirmad(a)», «confirmad(os)»."""
    n = _plain(noun)
    return ("a" if n.startswith(("informacion", "noticia", "version", "fuente")) else "o") + ("s" if n.endswith("s") else "")


def _closed(text: str, was: str) -> str:
    out = " ".join(text.split())
    return out + "." if was.rstrip().endswith(".") and not out.endswith((".", "…")) else out


def _spanish(text: str, named: Named) -> str:
    out = _SAYS_SO_ES.sub(r"\1", text)
    cut = _closed(_CLAUSE_ES.sub("", out), text)
    if cut != out and named(cut):
        out = cut
    out = _WHOSE_ES.sub(r"\1 ", out)
    unsure = _UNSURE_ES.search(_NOUN_ES.sub(" ", _VERB_ES.sub(" ", out))) is not None

    def noun(m: re.Match[str]) -> str:
        word = "información" if _plain(m.group(1)) == "fuente" else "informaciones" if _plain(m.group(1)) == "fuentes" else m.group(1)
        return f"{word} publicad{_ending(word)}" if unsure else f"{word} sin confirmar"

    def verb(m: re.Match[str]) -> str:
        end = _ending(m.group("noun"))
        return f"{m.group('head')}{'tampoco' if m.group('too') else 'no'} {'están' if end.endswith('s') else 'está'} confirmad{end}"

    return _NOUN_ES.sub(noun, _VERB_ES.sub(verb, out))


def _english(text: str, named: Named) -> str:
    out = _SAYS_SO_EN.sub(r"\1", text)
    cut = _closed(_CLAUSE_EN.sub("", out), text)
    if cut != out and named(cut):
        out = cut
    out = _WHOSE_EN.sub("", out)
    unsure = _UNSURE_EN.search(_VERB_EN.sub(" ", out)) is not None

    def noun(m: re.Match[str]) -> str:
        word = "published" if unsure else "unconfirmed"
        a = m.group("a")
        said = word if m.group("p") == "p" or a else word.capitalize()
        return (f"{a}{'' if unsure else 'n'} " if a else "") + said + " "

    return _NOUN_EN.sub(noun, _VERB_EN.sub(r"\g<head> not confirmed", out))


def level_told(text: str, lang: str, named: Named) -> str:
    """A sentence with the level of its news told as a reader understands it (module docstring); the same one when it says nothing of it, or when it would
    lose who tells the news."""
    if "robable" not in text:
        return text
    out = (_spanish if lang == "es" else _english)(text, named)
    return out if named(out) or not named(text) else text


_FOREIGN: Final[tuple[tuple[re.Pattern[str], str], ...]] = tuple((re.compile(p), said) for p, said in (
    (r"\bonze\b", "once"), (r"\bde fora\b", "fuera"), (r"\besta gara\b", "este partido"),
    (r"\b([Uu]na|[Ll]a|[Ee]sta|[Ss]u) preview\b", r"\1 previa"), (r"\b([Ee]l|[Uu]n|[Cc]omo|[Dd]el|[Aa]l|[Ss]u) XI\b", r"\1 once"),
    (r"\bdiffidato\b", "apercibido de sanción"), (r"\bdiffidati\b", "apercibidos de sanción")))


def in_spanish(text: str) -> str:
    """A Spanish sentence without the few words of another language the writer copies from a report."""
    for rx, said in _FOREIGN:
        text = rx.sub(said, text)
    return text


__all__ = ["Named", "in_spanish", "level_told"]
