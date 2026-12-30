"""Whether a piece of news on who plays is told as a fact or as what somebody expects, by its own words (IA-642).

THE OWNER'S RULE (fifth axis, 24 Dec 2026): «No confundas rumor con confirmación». The certainty of who plays comes from the sources: two outlets
that tell it, or an official one, confirm it (``fbi.ai.evidence``). But three outlets that EXPECT a man to start do not confirm that he starts, and a
club's site that says a man «podría volver» does not confirm that he is back. Read one by one on 30 Dec 2026, the news beside the real picks said
«Van Dijk debería volver al equipo… (confirmada)» and «Ceri Holland, probable baja (confirmada)». The reader of the news says how each page states
what it tells (IA-555, ``news_reader.ceiling``); the one of who plays does not, so its own sentence is read here.

ONLY WHAT IS HEDGED OF THE FACT ITSELF. «Reece James sigue de baja y se espera su regreso en enero» tells an absence as a fact: what is expected is the
date he comes back, and it stays confirmed. That a man IS a doubt is a fact too: a doubt is never lowered. And only ever lower: a sentence never makes
anything surer. Pure: no database, no clock.
"""

from __future__ import annotations

import re
from typing import Final

_HEDGE: Final = r"(?:podr[ií]an?|posiblemente|probablemente|quiz[aá]s?|tal vez|se espera que|esperan? que|se prev[eé] que|est[aá]n? previsto que)"
_SKIP: Final = r"(?:(?!\by\b|\bpero\b|\baunque\b|\bpor lo que\b)[^.;,]){0,60}?"
"""What may stand between the hedge and what it hedges: the rest of its own clause and nothing beyond it."""

_ABSENT: Final = (r"(?:se (?:pierda|perder[aá]|perder|perder[ií]a)|perderse|falte|faltar[aá]?|(?:sea|ser|ser[aá]) (?:una )?(?:baja|ausencia)|cause baja|"
                  r"(?:siga|seguir|seguir[aá]|contin[uú]e|quede|quedar|quedar[aá]|quedarse|permanezca|est[eé]|estar|estar[aá])\b(?: \w+){0,3}? (?:fuera|ausentes?|de baja|sin|descartad[oa]s?|en la enfermer[ií]a)|"
                  r"no (?:llegue|llegar[aá]?|est[eé]|estar[aá]?|juegue|jugar[aá]?|participe|pueda|podr[aá]|regrese|vuelva|forme|sea|cuente|contar[aá])|volver[aá]? a (?:quedar|estar) fuera)")
_OUT: Final = re.compile(
    rf"\b(?:{_HEDGE} {_SKIP}\b{_ABSENT}\b"
    r"|no se (?:espera|prev[eé]) que (?:(?!\by\b)[^.;,]){0,40}?\b(?:est[eé]|juegue|sea|llegue|participe|forme|pueda|aparezca|figure|regrese|vuelva)\b"
    r"|no (?:espera|esperan) que (?:(?!\by\b)[^.;,]){0,40}?\b(?:est[eé]|juegue|llegue|participe|regrese|vuelva)\b"
    r"|(?:es |parece )?(?:muy )?poco probable\b|improbable\b"
    r"|(?:estar|quedar|ser|faltar)[ií]an? (?:\w+ ){0,2}?(?:fuera|ausentes?|de baja|baja|descartad[oa]s?)\b|faltar[ií]an?\b"
    r"|no (?:deber[ií]an?|jugar[ií]an?|estar[ií]an?|llegar[ií]an?|podr[ií]an?)\b"
    r"|(?:posibles?|probables?) (?:bajas?|ausencias?)\b|(?:bajas?|ausencias?) (?:posibles?|probables?)\b"
    r"|apunta a (?:perderse|ser baja|no )|(?:es|sigue siendo|figura como) (?:\w+ ){0,3}?duda\b|no confirma (?:su (?:baja|ausencia)|si (?:jugar|estar|podr))"
    r"|sin confirmar(?:se)?\b|no (?:est[aá] )?confirmad[oa]\b)", re.I)

_BACK: Final = (r"(?:vuelv[ae]n?|volver[aá]?n?|regres[ae]n?|regresar[aá]?n?|reaparezca|reaparecer|est[eé]n?|estar[aá]?n?|juegue|jugar[aá]?|pueda|llegue|llegar|sea|ser[aá]?|"
                r"forme|formar|entre|entrar|parta|partir|inicie|iniciar|empiece|empezar|comience|comenzar|arranque|abra|abrir|debut[ae]r?|reemplace|sustituya|ocupe|ocupar|mantenga|repita|tenga|acompa[ñn]e|"
                r"complete|completar|recupere|contar|utilizad[oa]|titular|(?:sustituir|reemplazar|ocupar|iniciar|comenzar|empezar|entrar|actuar|saldr|formar|repetir|mantendr|partir)[aá]n?)")
_IN: Final = re.compile(
    rf"\b(?:{_HEDGE} {_SKIP}\b{_BACK}\b"
    r"|deber[ií]an? {_SKIP}\b{_BACK}\b"
    r"|(?:(?:una?|la|el|su) )?(?:once|alineaci[oó]n|equipo|11|xi) (?:titular )?(?:probable|posible|previst[oa]|esperad[oa]|proyectad[oa]|estimad[oa])\b"
    r"|(?:posible|probable) (?:once|alineaci[oó]n|titular|titularidad|regreso|vuelta)\b"
    r"|(?:titular(?:es)?|en el once) (?:previst[oa]s?|probables?|posibles?|esperad[oa]s?)\b"
    r"|(?:previst[oa]s?|esperad[oa]s?) (?:como|en el) (?:titular|once|porter|arquer)"
    r"|(?:jugar|reemplazar|saldr|ser|formar|iniciar|estar|volver|regresar|entrar|ocupar|actuar|arrancar|abrir|mantendr|acompa[ñn]ar)[ií]an?\b"
    r"|candidat[oa] (?:\w+ ){0,2}?(?:a|para)\b|m[aá]s probable\b|se perfila\b|apunta a\b|opci[oó]n (?:de|para)\b|cerca de (?:volver|regresar|su regreso|estar)\b|muy cerca\b"
    r"|(?:previsi[oó]n|predicci[oó]n|pron[oó]stico)\b|prev[eé] que\b|proyecta\b|todo indica\b|sin confirmar(?:se)?\b|no (?:est[aá] )?confirmad[oa]\b)".replace("{_SKIP}", _SKIP).replace("{_BACK}", _BACK), re.I)


_LASTS: Final = re.compile(
    r"^[^.;]{0,40}?\b(?:hasta|como (?:pronto|m[ií]nimo)|(?:alrededor de|unas?|varias|durante|cerca de|por|entre|m[aá]s de|al menos|otras?|\d+ a)\b[^.;,]{0,25}\b(?:d[ií]as|semanas?|mes(?:es)?|tiempo|temporada)"
    r"|un par de (?:d[ií]as|semanas|meses)|poco tiempo|mucho tiempo)\b", re.I)
"""«no se espera que vuelva hasta febrero», «estará de baja unas cinco semanas»: what is expected is how long, and that he misses this match is told as a fact."""
_IS_OUT: Final = re.compile(
    r"\b(?:(?:est[aá]|sigue|seguir[aá]|contin[uú]a|queda|quedar[aá]|figura|permanece|estar[aá]) (?:\w+ ){0,2}?(?:fuera|de baja|descartad[oa]|ausente|suspendid[oa]|sancionad[oa]|en la enfermer[ií]a|como baja)"
    r"|no (?:estar[aá]|jugar[aá]|podr[aá]|est[aá] (?:disponible|listo|apto)|puede jugar|viaja|entra)|se (?:pierde|perder[aá])|es (?:\w+ ){0,2}?baja|ser[aá] baja|causa baja|baja (?:segura|confirmada)|fuera del partido"
    r"|suspendid[oa]|sancionad[oa]|cumple (?:su |una |la )?(?:sanci[oó]n|suspensi[oó]n))\b", re.I)
_IS_BACK: Final = re.compile(
    r"\b(?:est(?:[aá]|ar[aá]) (?:de nuevo )?(?:disponible|apto|listo|recuperad[oa]|de vuelta|en la (?:lista|convocatoria))|declarado apto|recuperad[oa] (?:de|y)|se ha recuperado|se recuper[oó]"
    r"|ha (?:vuelto|regresado)|volvi[oó]|regres[oó]|(?:vuelve|regresa) (?:a|al|de|del|tras)\b|ya entrena|cumpli[oó] (?:su |la |una )?(?:sanci[oó]n|suspensi[oó]n))\b", re.I)


_GUESSED: Final = re.compile(r"\bseg[uú]n (?:una|la|su) (?:predicci[oó]n|previsi[oó]n|alineaci[oó]n (?:prevista|probable|esperada|no confirmada))\b|\brumor de alineaci[oó]n\b", re.I)
_BANNED: Final = re.compile(r"\b(?:suspendid|sancionad|sanci[oó]n|suspensi[oó]n|expuls)", re.I)
"""Who misses a match by somebody's predicted line-up is that somebody's guess, unless what keeps him out is a ban: that is in the rules, not in the prediction."""


def _told_apart(text: str, hedge: re.Match[str], fact: re.Pattern[str]) -> bool:
    """Whether another clause of the sentence tells it as a fact: «sigue de baja y se espera que se pierda el partido»."""
    return bool(fact.search(text[: hedge.start()]) or fact.search(text[hedge.end():]))


def expected(claim: str | None, assertion: str | None) -> bool:
    """Whether the sentence of a fact on who plays tells what it says of HIM as something expected: that he misses the match (``out``), or that he is back or starts
    (``available``, ``starts``). False for anything else: a doubt is a fact, and a sentence of another kind is not read here."""
    if not claim:
        return False
    text = " ".join(claim.split())
    if assertion == "out":
        if _GUESSED.search(text) and not _BANNED.search(text):
            return True
        found = _OUT.search(text)
        return found is not None and not _LASTS.match(text[found.end():]) and not _LASTS.match(text[found.start():]) and not _told_apart(text, found, _IS_OUT)
    if assertion == "available":
        found = _IN.search(text)
        return found is not None and not _told_apart(text, found, _IS_BACK)
    return assertion == "starts" and _IN.search(text) is not None


__all__ = ["expected"]
