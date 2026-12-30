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

IA-593 (27 Dec 2026: what UX and this session read of the news of 171 matches as a reader does). Three things more, for a fact that tells
something of a player or a team but not whether he plays (``info``), and one for all of them:

* ``tidy(..., info=True)`` takes out of it the notes about who plays that the page does not have: «; no dice nada sobre su disponibilidad», «, sin marca de
  baja en el texto», «, sin confirmar su alineación». For any other fact those words are a hedge about the fact itself, and they stay.
* ``tells_nothing``: the sentences of an ``info`` that are no news - the line-up of an earlier match, who the coach of a team is, a player the page only
  mentions, that there is no information, a day and an hour the page of the match already has.
* ``naming``: a sentence that points at the player without naming him («WhoScored lo marca como duda») names him.
* ``plainly``: the words the extractor left in English («una preview», «un XI probable», «(hamstring)») in Spanish.
* ``unsourced``: a fact two outlets agree on, or an official one, does not open with the name of one of them («Sports Mole indica que ...»): the card
  lists them all. A fact only one outlet tells keeps it: who says it is part of what is known.

IA-596 (27 Dec 2026: the chronicles of 14 days read by hand). ``only_spoke``: a statement that tells that somebody spoke, and of what, and not what he said
(«Nathan Jones habló en la previa del duelo de Boxing Day ante el Southampton»), is no news either: 12 of the 402 of six days, read one by one.

WHAT IT NEVER DOES. It never touches a sentence that has nothing of this in it (it comes back to the letter). It never removes a hedge
about the FACT («no es una alineación confirmada», «puede cambiar», «no se confirma su ausencia»): only a clause about what the text
itself leaves unsaid. It never returns a sentence with a result number in it (each function ends on that check; a test holds it over
every case).
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from typing import Final

from fbi.core import one_language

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
                r"vista\s+previa|previa|noticia|preview|cr[oó]nica|transcripci[oó]n|extracto|ficha)"
                r"(?:\s+(?:que\s+(?:hemos\s+recibido|recibimos|tenemos)|recibid[oa]|disponible|extra[ií]d[oa]|recuperad[oa]|visible|le[ií]d[oa]|cortad[oa]|truncad[oa]|citad[oa])\b)?")
"""IA-631: and the text we were given is that text too («el texto que recibimos no indica quiénes son titulares»)."""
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
_WITHOUT_SAYING: Final = re.compile(
    rf",\s*sin\s+(?:detallar|precisar|indicar|especificar|concretar|aclarar|mencionar)\b[^;.]*"
    rf"|\s+sin\s+(?:detallar|precisar|indicar|especificar|concretar|mencionar)\s+(?:los\s+|sus\s+|m[aá]s\s+)?(?:nombres?|detalles|jugadores|datos)\b[^;.,]*"
    rf"|,\s*sin\s+que\s+{_TEXT}\s+(?:lo\s+)?(?:diga|indique|precise|aclare|especifique|detalle|mencione)\b[^;.,]*"                        # IA-631
    rf"|,\s*(?:pero|aunque|y)\s+{_TEXT}\s+no\s+(?:l[oa]s?\s+)?(?:dice|menciona|informa|se[ñn]ala|aporta|indica|precisa|aclara|especifica|detalla|concreta|nombra)\b[^;.]*",
    re.I)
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
_TAIL_BY_TEXT: Final = re.compile(
    rf",?\s+seg[uú]n\s+(?:{_TEXT}|una?\s+(?:texto|art[ií]culo|nota|p[aá]gina|publicaci[oó]n|informe|noticia|cr[oó]nica))(?:\s+(?:que\s+no|sobre)\s+[^.;,]*)?(?=\s*[.;,]|\s*$)", re.I)
"""IA-631: also «, según un artículo» and «, según un artículo que no confirma su disponibilidad»: which one is the card's source."""
_ARTICLE_OF: Final = re.compile(r"(?<=\bseg[uú]n )(?:el|un|la|una)\s+(?:art[ií]culo|nota|cr[oó]nica|informe)\s+de\s+(?=(?:The\s+)?[A-Z\u00c0-\u00de])")
"""IA-631: «según el artículo de Play Non League» is «según Play Non League»."""
_AND_TEXT_SAYS: Final = re.compile(rf"(?<=,\s)(y|pero|aunque)\s+{_TEXT}\s+{_SAYS}\s+que\s+", re.I)
"""IA-631: «, y el texto dice que sentarlo en el centro del campo será una prioridad»: it says it, and that is all."""
_CITED_IN_TEXT: Final = re.compile(rf"\s+citad[oa]s?\s+en\s+{_TEXT}(?=\s*[.;,]|\s*$)", re.I)
"""IA-556: «Stroud está entre las bajas de Hull citadas en el artículo» - where the absences are cited is the card's source."""
_READ: Final = (r"(?:el|la|este|esta|dicho|dicha)\s+(?:texto|fuente|fragmento|extracto|transcripci[oó]n)"
                r"(?:\s+(?:que\s+(?:hemos\s+recibido|recibimos|tenemos)|recibid[oa]|disponible|extra[ií]d[oa]|recuperad[oa]|visible|le[ií]d[oa]|citad[oa])\b)?")
"""What was read, and nothing else a reader may know by that name («habló en la previa»)."""
_IN_TEXT: Final = re.compile(
    rf"\s+en\s+{_READ}(?=\s*[.;,)]|\s*$)|\s*\((?:nombre\s+)?(?:escrito\s+as[ií]|tal\s+como\s+aparece|sin\s+apellido(?:\s+completo)?)(?:\s+en\s+{_READ})?\)", re.I)
"""...and a note on how the text writes a name: «(nombre escrito así en la fuente)»."""
_CUT_SHORT: Final = re.compile(
    rf"(?:{_TEXT}|el\s+resto\s+del?\s+(?:la\s+)?(?:texto|fragmento|extracto|art[ií]culo|nota))\s+(?:est[aá]|se|queda)\s+(?:parcialmente\s+)?(?:cort(?:ad[oa]|a)|truncad[oa]|recortad[oa])"
    rf"(?:\s+antes\s+de[^;.,]*)?(?:\s+y\s+|(?=\s*[.;,]|\s*$))", re.I)
_IS_NOT: Final = r"\bno\s+(?:aparecen?|constan?|figuran?|quedan?\s+\w+|se\s+(?:muestran?|incluyen?|detallan?|precisan?|indican?))\b"
_NOT_THERE: Final = re.compile(
    rf"(?:,\s*(?:cuy[oa]s?|aunque|pero|y)\s[^;.,()]*?|^(?:[^\s;.,()]+\s+){{0,7}}?){_IS_NOT}[^;.()]*?\ben\s+{_READ}[^;.()]*"
    rf"|\s*\([^()]*{_IS_NOT}[^()]*\ben\s+{_READ}[^()]*\)", re.I)
"""IA-631: «; los nombres completos no aparecen en el texto disponible», «, cuyo detalle no aparece en el texto»."""
_DATED: Final = r"(?:\s+del?\s+\d[\w./]*(?:\s+de\s+[a-z]+(?:\s+de\s+\d{4})?)?)?"
_TEXT_HEDGES: Final = re.compile(rf"(?:\b{_TEXT}{_DATED}\s+|^(?P<but>(?:pero|aunque|y)\s+)?)no\s+confirma\s+(?P<what>si\s+|(?=(?:las|los|sus)\s))?", re.I)
"""IA-631: a hedge about the fact stays, said of the fact and not of the text: «el texto no confirma si jugará» is «no se sabe si jugará», and «la fuente
no confirma su baja», «no se confirma su baja». What a coach or a club does not confirm is told as it was."""
_TEXT_NAMED: Final = re.compile(_TEXT, re.I)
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

_ABOUT_PLAYING: Final = (r"(?:(?:la|su|las|los|el|sus|ning[uú]n[a]?|un|una|de)\s+)*(?:(?:concret[oa]s?|actual(?:es)?|nuev[oa]s?|f[ií]sic[oa]s?)\s+)*"
                         r"(?:disponibilidad|disponibles?|estado|situaci[oó]n|alineaci[oó]n(?:es)?|once|titular(?:es|idad)?|convocatoria|convocad[oa]s?|participaci[oó]n|"
                         r"presencia|bajas?|lesi[oó]n(?:es)?|lesionad[oa]s?|sanci[oó]n(?:es)?|sancionad[oa]s?|suspensi[oó]n(?:es)?|ausencias?|ausentes?|"
                         r"jugador(?:es)?|nombres?|datos?|detalles?)")
_LEAD_IN: Final = r"^(?:(?:pero|aunque|y|as[ií]\s+que|por\s+lo\s+que|esto|eso|este\s+dato|es\s+anterior\s+y)\s+)*"
_INFO_CLAUSE: Final = re.compile(
    rf"(?:{_LEAD_IN}no\s+(?:es|constituye|son)\s+(?:(?:un|una)\s+)?(?:datos?|informaci[oó]n)\s+(?:de|sobre)\b"             # «no es un dato de disponibilidad»
    rf"|{_LEAD_IN}no\s+(?:dice|informa|habla|aporta|da|ofrece|menciona|nombra|identifica|indica|concreta|confirma)\s+(?:(?:nada|datos?)\s+)?(?:(?:sobre|de|a|si|que)\s+)?"
    rf"(?:{_ABOUT_PLAYING}|nadie|est[aá]|juega|jugar[aá]|vaya)\b"                                                         # «no dice nada sobre su disponibilidad»
    rf"|{_LEAD_IN}no\s+se\s+(?:indican?|mencionan?|nombran?|identifican?|informa|aportan?|dan?|dice|confirma|sabe)\s+(?:(?:nada|datos?)\s+)?(?:(?:sobre|de|a|si|que)\s+)?"
    rf"(?:{_ABOUT_PLAYING}|nadie|est[aá]|juegue|jugar[aá]|vaya)\b"                                                        # «no se nombran jugadores lesionados»
    rf"|{_LEAD_IN}no\s+(?:consta|hay\s+(?:ning[uú]n\s+)?(?:datos?|informaci[oó]n|menci[oó]n|constancia))\b"               # «no consta su disponibilidad»
    rf"|{_LEAD_IN}{_ABOUT_PLAYING}\b[^;.]*\b(?:desconocid[oa]|no\s+(?:queda|est[aá])\s+(?:aclarad|clar|confirmad)[oa]|no\s+aparece\s+en)\b"  # «su estado ... es desconocido»
    rf"|\b{_TEXT}\s+(?:no\s+(?:lo\s+|la\s+|se\s+)?confirma|est[aá]\s+(?:parcialmente\s+)?(?:cortad|truncad|recortad)[oa]|es\s+contradictori[oa])\b"
    rf"|^(?:la|esta)\s+(?:lista|p[aá]gina)\s+est[aá]\s+(?:parcialmente\s+)?(?:cortad|truncad|recortad)[oa]\b"
    rf"|^ignorar$)", re.I)
"""IA-593: a later clause of an ``info`` that only tells what the page does not say of who plays."""
_INFO_TAIL: Final = re.compile(
    rf"(?:,\s*|\s+)sin\s+(?:(?:que\s+{_TEXT}\s+)?confirm(?:ar|e|aci[oó]n)(?:\s+(?:oficial|que|si|de))*\s*(?:{_ABOUT_PLAYING}|sea|est[eé]|vaya|juegue|jugar[aá])?"
    rf"|nombrar(?:l[oa]s?)?|identificar(?:l[oa]s?)?|dar(?:\s+m[aá]s)?|marca\s+de|datos?\s+(?:sobre|de)|informaci[oó]n\s+(?:sobre|de)|estado|tipo\s+de|"
    rf"nombres?\s+(?:indicad|asociad)[oa]s?|indicar(?:l[oa]s?)?)\b[^;.,]*", re.I)
"""...and the end of its first clause: «, sin marca de baja en el texto», «, sin confirmar su alineación para el partido del 26 de diciembre»."""
_INFO_BUT: Final = re.compile(
    rf",\s*(?:pero|aunque|y|as[ií]\s+que|por\s+lo\s+que)\s+(?:{_TEXT}\s+)?(?:(?:esto|eso)\s+)?(?:(?:indica|dice)\s+que\s+)?(?:no\s+(?:se\s+)?(?:consta|indican?|dicen?|informan?|nombran?|menciona[n]?|identifican?|"
    rf"aportan?|da[n]?|detallan?|confirman?|hay\s+(?:datos?|informaci[oó]n))\b|{_ABOUT_PLAYING}\b[^;.,]*\bdesconocid[oa])[^;.]*", re.I)
"""«..., pero no consta si estará disponible para el partido del 26 de diciembre»."""
_INFO_NOTE: Final = re.compile(
    r"\s*\((?:partido\s+(?:anterior|pasado)|no\s+informa)[^()]*\)|(?<!aparece)(?<!figura)\s+con\s+(?:motivo|estado)\s+(?:'?inconnu'?\s*)?(?:\()?desconocido\)?", re.I)

_FACT_OF_PLAYING: Final = re.compile(
    r"\b(?:lesi[oó]n|lesionad|molestia|golpe|enfermedad|enferm[oa]|gripe|fractura|rotura|esguince|operad|cirug|sanci|suspen|expuls|tarjeta|baja\b|duda\b|recuper|"
    r"vuelve|volver|regres|entren|cedid|cesi[oó]n|fich|debut|convoc|descart|rotaci|reserv|minutos|aplaz|cambi|renov|contrat|renunci|destitu|despid|"
    r"nombrad|interino|nuev[oa]|dej[oó]|dejar|rescind|incorpor|refuerz|titular\s+tras)", re.I)
"""What makes a sentence a piece of news about who plays or about the squad, whatever else it says."""
_OLD_ELEVEN: Final = re.compile(
    r"\b(?:[uú]ltim[oa]s?\s+(?:once|alineaci[oó]n(?:es)?|11|xi)\b|alineaci[oó]n\s+(?:previa\s+(?:de|del|ante)|inicial\s+del\s+partido\s+(?:perdido|ganado|empatado|anterior|previo))\b)", re.I)
_REPEATS: Final = re.compile(r"\b(?:repet|repit|mantendr|mantien)", re.I)
_WHO_IS_COACH: Final = re.compile(
    r"^[^,;.]{3,60}?\s+(?:es|aparece\s+(?:citado\s+)?como|figura\s+como)\s+(?:el\s+|la\s+)?(?:actual\s+)?(?:co-?)?(?:director(?:a)?\s+)?(?:t[eé]cnic[oa]|entrenador(?:a)?|manager)\s+(?:de|del)\b",
    re.I)
_ONLY_MENTIONED: Final = re.compile(
    r"^[^,;]{2,70}?(?:\s*\([^()]*\))?\s+(?:(?:lo|la|los|las)\s+)?(?:menciona|mencionan|describe|cita|destaca|(?<!la )lista|presenta|se[ñn]ala|es\s+mencionad[oa])\b", re.I)
_KEY_PLAYER: Final = re.compile(
    r"\b(?:como\s+(?:(?:el|la|un|una)\s+)?(?:(?:jugador|elemento|pieza|hombre)(?:es|s)?\s+(?:a\s+seguir|clave|destacad[oa]|importante)|opci[oó]n|principal|destino|referencia|"
    r"posible(?!\s+(?:titular|suplente|baja|alineaci|reemplazo|sustitut|relevo))|delantero|defensa|defensor|mediocampista|centrocampista|arquero|portero|internacional|goleador)"
    r"|entre\s+(?:los\s+jugadores|las\s+piezas|las\s+opciones))\b", re.I)
_ONLY_NAMED: Final = re.compile(
    rf"^(?:{_TEXT}|la\s+(?:lista|web))\s+(?:menciona|lista|cita|incluye)\s+a\s+(?-i:[A-ZÁÉÍÓÚÑÖÜÇ][\w'\u2019.-]*(?:\s+(?:de|van|von|der|den|la|el|al|dos|da|do|del|bin|ben)?\s*[A-ZÁÉÍÓÚÑÖÜÇ][\w'\u2019.-]*){{0,4}})\.?$", re.I)
"""«La ficha lista a Favour Fawunmi.»: what is left of a line that said nothing of him."""
_NO_DATA: Final = re.compile(
    r"(?:\bno\s+(?:hay|tiene|existe|consta|dispone\s+de|se\s+(?:dispone\s+de|encontr[oó]|encuentra))\s+(?:(?:m[aá]s|ning[uú]n[a]?)\s+)?(?:informaci[oó]n|datos?|menci[oó]n|noticias?)\b"
    r"|\bsin\s+(?:informaci[oó]n|datos)\s+(?:de|sobre)\s+(?:lesion|baja|sanci)"
    r"|\bno\s+hay\s+en\s+la\s+fuente\b|'No info'|\brequieren?\s+suscripci[oó]n|\bno\s+nombra\s+a\s+ning[uú]n\b|\ba[uú]n\s+no\s+ha\s+(?:anunciado|publicado|comunicado)\b)", re.I)
_WITH_WHAT: Final = re.compile(_NO_DATA.pattern + r"[^;.,]*", re.I)
"""...with what there is nothing of: «no hay datos de lesionados ni sancionados para Sukhothai FC» names nobody hurt."""
_WHEN_IT_IS: Final = re.compile(
    r"\b(?:se\s+(?:juega|jugar[aá]|disputa|disputar[aá]|mide|enfrenta)|visita|recibe|comienza|empieza|arranca|tiene\s+lugar)\b[^;.]*"
    r"\b(?:a\s+las?\s+\d|\d{1,2}[:.h]\d{2}|\d{1,2}\s+(?:horas|h)\b)", re.I)

_NAMES_NOBODY: Final = re.compile(
    r"\bno\s+(?:muestra|incluye|contiene|ofrece|da|aporta|detalla|trae|menciona)\b[^;.]{0,60}?\b(?:nombres?|detalles|datos|bajas?|alineaci[oó]n|alineaciones)\b", re.I)
_A_LIST_OF_NOBODY: Final = re.compile(
    r"\b(?:anunci[oó]|public[oó]|comunic[oó]|difundi[oó]|present[oó]|dio\s+a\s+conocer|ha\s+(?:anunciado|publicado|comunicado|convocado)|convoc[oó]|publica|anuncia)\s+"
    r"(?:a\s+\d+\s+(?:jugadores|futbolistas)|(?:una|un|la|su|el)\s+(?:posible\s+|probable\s+)?(?:lista|convocatoria|n[oó]mina|alineaci[oó]n|once|11|xi)\b)(?![^;.]*(?::|\b(?:con|incluy\w+|entre\s+ell[oa]s|sin|novedad\w*|"
    r"regres\w+|vuelv\w+|debut\w*|sorpresa|baja)\b))", re.I)
"""IA-631: «El técnico anunció una lista oficial de jugadores de Ghazl El Mehalla para el partido»: that there is a list, and nobody of it."""
_LISTS_NAMES: Final = re.compile(r"\([^()]*[A-Z\u00c0-\u00de][^()]*[,;][^()]*[,;][^()]*\)")
"""...unless it writes them: «publica un XI probable de Ratchaburi (Pathomakkakul; Curran, Khemdee, ...)»."""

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


def _said_of_the_fact(clause: str, *, own_subject: bool = False, hedge: bool = True) -> str:
    """A clause that does not talk of the text it comes from (IA-631): what the text has not, or that it is cut short, goes; a hedge about the fact is said of
    the fact (``_TEXT_HEDGES``; ``own_subject``: the first clause, where «no confirma» has the subject of its sentence)."""
    clause = _IN_TEXT.sub("", _NOT_THERE.sub("", _CUT_SHORT.sub("", clause)))
    if not hedge:
        return clause

    def said(m: re.Match[str]) -> str:
        if own_subject and m["but"] is None and _TEXT_NAMED.match(m.group(0)) is None:
            return m.group(0)
        what = m["what"]
        return f"{m['but'] or ''}{'no se confirman ' if what == '' else 'no se sabe si ' if what else 'no se confirma '}"

    return _TEXT_HEDGES.sub(said, clause)


def _info_first(clause: str) -> str:
    """The first clause of an ``info`` without its notes about who plays that the page does not have, for as long as it still says something."""
    for note in (_INFO_NOTE, _INFO_BUT, _INFO_TAIL):
        left = note.sub("", clause).strip(" ,;:")
        if len(_WORD.findall(left)) >= MIN_WORDS:
            clause = left
    return clause


def tidy(claim: str | None, *, own: str | None = None, info: bool = False) -> str | None:
    """The sentence of a web fact without the numbers of the search results and without what the text «does not say», or None when what
    is left may not be shown (see the module's docstring). ``own`` is the number of the result the item came from, when it is known;
    ``info``: the fact does not say whether anybody plays (its assertion), so a note of that kind is about the page and not about the fact."""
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
    first = _CUT_SHORT.sub("", first)
    if by_the_text:  # the one who «no confirma» there is the text, too
        first = re.sub(r"(,\s*(?:pero|aunque|y)\s+)no\s+confirma\s+(si\s+)?", lambda m: f"{m[1]}{'no se sabe si ' if m[2] else 'no se confirma '}", _BUT_TEXT_UNSAID.sub("", first))
    first = _CITED_IN_TEXT.sub("", _TAIL_BY_TEXT.sub("", _BUT_UNSAID.sub("", _WITHOUT_SAYING.sub("", first))))
    first = _said_of_the_fact(_AND_TEXT_SAYS.sub(r"\1 ", _ARTICLE_OF.sub("", first)), own_subject=True)
    if _ONLY_UNSAID.match(first) or _PAYWALL.search(first):
        return None
    if info:
        first = _info_first(first)
    out = first.strip()
    for clause, next_mark in clauses[1:]:
        unsaid = _UNSAID.search(clause) is not None  # judged as it was written: what goes below never makes a clause of the text one of the fact
        clause = _said_of_the_fact(_CITED_IN_TEXT.sub("", _TAIL_BY_TEXT.sub("", _WITHOUT_SAYING.sub("", _CUT_SHORT.sub("", clause)))), hedge=False)
        if info:
            clause = "" if _INFO_CLAUSE.search(clause) else _info_first(clause)
        if clause and not unsaid and not RESULT.search(clause) and not _UNSAID.search(clause) and not (by_the_text and _TEXT_UNSAID.match(clause)):
            # IA-556: a later clause attributed to the text itself («; según el artículo, se perderá el partido», «; el artículo dice que
            # se mantiene el núcleo titular») keeps what it says and loses the attribution, as the first one always did
            clause = _said_of_the_fact(_LEAD_TEXT_SAYS.sub("", _LEAD_TEXT.sub("", clause, count=1), count=1))
            out = f"{out.rstrip(' .;')}{'; ' if mark.startswith(';') else '. '}{clause if mark.startswith(';') else _capital(clause)}"
        mark = next_mark
    if out.rstrip(" .") == written.rstrip(" .") and not RESULT.search(written):
        return written  # nothing to take out: the sentence as it was written, to the letter
    return _finish(_capital(out))


def tells_nothing(claim: str, kind: str) -> bool:
    """Whether the sentence of an ``info`` - a fact that does not say whether anybody plays - is no news at all for a reader (pure): see the
    module's docstring. Judged as it was written, before ``tidy``. A sentence with an injury, a card, a signing or a return in it always is one."""
    text = " ".join(claim.split())
    if _OLD_ELEVEN.search(text) and not _REPEATS.search(text):
        return True
    left = tidy(text, info=True)
    if left is None or _ONLY_NAMED.match(left):
        return True
    first = _clauses(left)[0][0]
    if (_A_LIST_OF_NOBODY.search(first) and not _LISTS_NAMES.search(text)) or _NAMES_NOBODY.search(first):
        return True
    if _NO_DATA.search(first) and not _FACT_OF_PLAYING.search(_WITH_WHAT.sub("", first)):
        return True
    if _FACT_OF_PLAYING.search(text):
        return False
    if _WHO_IS_COACH.match(text) or (_ONLY_MENTIONED.match(text) and _KEY_PLAYER.search(text)):
        return True
    return kind not in ("lineup", "injury", "suspension", "doubtful") and _WHEN_IT_IS.search(text) is not None


_MISSING: Final = r"(?:baja|ausen|indispon|lesi|sanci|suspen|problema|descartad|no disponib)"
_OF_IT: Final = r"(?:(?:nuev\w+|m[aá]s|otr\w+|ning[uú]n\w*|importantes?|graves?|serios?|(?:problemas?|reportes?|informes?|noticias?|casos?) (?:de|por)) ){0,2}"
_NOBODY_MISSES: Final = re.compile(
    rf"\b(?:no (?:se )?(?:han? )?(?:tienen?|hay|cuentan? con|constan?|figuran?|(?:present|report|registr|confirm|encontr|verific|inform)\w*)\b[^.;,]{{0,60}}?\b{_MISSING}"
    rf"|sin {_OF_IT}{_MISSING}|ning[uú]n\w* (?:\w+ ){{0,3}}?{_MISSING}"
    r"|ning[uú]n (?:jugador|futbolista)[^.;]{0,30}?\b(?:lesionad|sancionad|suspendid|baja|fuera|ausent)"
    r"|(?:plantilla|n[oó]mina|equipo|plantel) (?:al )?complet[oa]"
    r"|todos (?:los|sus) (?:jugadores|futbolistas)[^.;]{0,30}?\b(?:disponib|list[oa]s|apt[oa]s|san[oa]s|a (?:su )?disposici))", re.I)
_OF_AN_INJURY, _OF_A_CARD = re.compile(r"\b(?:lesi|sano|f[ií]sic)", re.I), re.compile(r"\b(?:sanci|suspen|tarjeta)", re.I)


_WHOLE_SQUAD: Final = re.compile(r"\b(?:plantilla|n[oó]mina|equipo|plantel) (?:al )?complet[oa]", re.I)
_A_MAN_SAYS: Final = re.compile(
    r"\b(?:entrenador|t[eé]cnico|m[eé]dico|capit[aá]n)\b[^.;]{0,60}?\b(?:dijo|dice|afirm|asegur|confirm|declar|explic|inform|cuenta|tiene)\w*"
    r"|^Seg[uú]n (?:el |su )?(?:entrenador|t[eé]cnico|m[eé]dico|capit[aá]n)\b"
    r"|^(?:Seg[uú]n )?(?!El |La |Los |Las |Un |Una )[A-Z\u00c0-\u00de][\w'\u2019.-]+ (?:[A-Z\u00c0-\u00de][\w'\u2019.-]+ )?(?:dijo|dice|afirm\w+|asegur\w+|confirm\w+|declar\w+|explic\w+)\b")


def a_man_says(claim: str) -> bool:
    """Whether a sentence is what somebody of the team said, and not what a page counts («Neil Harris afirma que ...», «El técnico de Borneo no tiene ...»)."""
    return _A_MAN_SAYS.search(" ".join(claim.split())) is not None


def whole_squad(claim: str) -> bool:
    """Whether a sentence says that a team has everybody («tiene la nómina completa»), whoever its reader took for the player."""
    return _WHOLE_SQUAD.search(claim) is not None


def nobody_misses(claim: str) -> frozenset[str]:
    """What a sentence says nobody of a team misses the match by (pure; IA-627): ``injured``, ``suspended`` or both («sin lesiones ni sanciones», «tiene su nómina
    completa»); empty when it says nothing of the kind («tiene muchas lesiones, sin nombrar a los lesionados»)."""
    text = " ".join(claim.split())
    if _NOBODY_MISSES.search(text) is None:
        return frozenset()
    injury, card = _OF_AN_INJURY.search(text) is not None, _OF_A_CARD.search(text) is not None
    return frozenset({"injured", "suspended"} if injury == card else {"injured"} if injury else {"suspended"})


_TOLD_BY_ITSELF: Final = re.compile(
    r"\b(?:seg[uú]n|suenan?|rumor(?:es)?|posibles?|supuest\w+|al parecer|(?:indic|inform|se[ñn]al|apunt|public|cuent|asegur|afirm|confirm|anunci|declar|explic|destac|report|"
    r"sostien|sosten|recog|pronostic|estim|esper|advirti|advierte|coment|revel|menciona)\w*|dijo|dice|dicen|cree|creen|prev[eé]n?|habl[oó]|cit[oó])\b", re.I)
_CONDITIONAL: Final = re.compile(r"\b(?!mar[ií]a\b|port|bat|gal|alegr|punt|categ|may|min)[a-záéíóúñü]+(?:[aei]r|[bdr]r)ían?\b")
_TOLD_BY_ITSELF_EN: Final = re.compile(
    r"\b(?:according to|reported(?:ly)?|reports?|rumou?r\w*|linked|possible|allegedly|sa(?:id|ys?)|tells?|told|claims?|claimed|could|may|might|would|believe[sd]?|expect\w*|"
    r"hope[sd]?|indicat\w+|confirm\w*|announc\w+|explain\w*|admit\w*|insist\w*|suggest\w*|list(?:s|ed))\b", re.I)
_A_POST: Final = {"youtube": ("un video de YouTube", "a YouTube video"), "x": ("una publicación en X", "a post on X"), "twitter": ("una publicación en X", "a post on X"),
                  "facebook": ("una publicación en Facebook", "a Facebook post"), "instagram": ("una publicación en Instagram", "an Instagram post"),
                  "reddit": ("una publicación en Reddit", "a Reddit post"), "tiktok": ("un video de TikTok", "a TikTok video")}
_FIRST_SENTENCE: Final = re.compile(r"(.*?[^\s.]{4,})\.(?=\s+[A-Z\u00c0-\u00de¿¡«]|\s*$)", re.S)
"""Up to the first full stop that ends a sentence: not the one of «St. Pauli»."""


def as_somebody_tells(text: str, outlet: str, *, english: bool = False) -> str:
    """A rumour's sentence with who tells it, unless it says it by itself (pure; IA-627): «Necaxa incorporó a Salvador Reyes ..., según En Juego Deportes.»
    Under the word «Rumor» stood a sentence written as a fact in 122 of 174. At the end of its first sentence, which is the title of its card."""
    if (_TOLD_BY_ITSELF_EN.search(text) if english else _TOLD_BY_ITSELF.search(text) or _CONDITIONAL.search(text)) is not None:
        return text
    who = _A_POST.get(outlet.lower(), (outlet, outlet))[1 if english else 0]
    first = _FIRST_SENTENCE.match(text)
    head, rest = (first.group(1), text[first.end():]) if first else (text.rstrip(" ."), "")
    return f"{head}, {'according to' if english else 'según'} {who}.{rest}"


_SPOKE: Final = re.compile(r"\b(?:habl(?:[oó]|a|ar[aá]) (?:en|antes|sobre|del partido|de cara|con los medios|ante los medios)|ofreci[oó] (?:una|su) rueda de prensa|compareci[oó]|"
                           r"concedi[oó] una entrevista|atendi[oó] a (?:los medios|la prensa)|dio novedades|hizo balance|repas[oó])\b", re.I)
_SAID_WHAT: Final = re.compile(
    r"[«\"“:]|\b(?:dijo|dice|dicho|afirm|explic|asegur|se[ñn]al|advirt|advier|reconoc|confirm|elogi|declar|coment[oó]|indic[oó]|anunci|destac|pid|ped[ií]|quier|quer|esper|"
    r"consider|lament|admit|revel|mostr|muestra|rechaz|record|recuerd|defend|defien|critic|cree|calific|agradec|descart|prev[eé]|alert|insist|expres|subray|neg[oó]|"
    r"resta|aspira|busca|exig|promet|conf[ií])\w*", re.I)


def only_spoke(claim: str) -> bool:
    """Whether a statement tells that somebody spoke and not what he said (pure; the module's docstring, IA-596)."""
    return _SPOKE.search(claim) is not None and _SAID_WHAT.search(claim) is None


_NAME: Final = r"(?-i:[A-Z\u00c0-\u00de\u0160\u017d][\w'\u2019.-]*(?:\s+(?:de|van|von|der|den|la|el|al|dos|da|do|del|bin|ben)?\s*[A-Z\u00c0-\u00de\u0160\u017d][\w'\u2019.-]*){0,4})"
_MONTH: Final = r"(?:ene|jan|feb|mar|abr|apr|may|jun|jul|ago|aug|sep|set|oct|nov|dic|dec)[a-z]*\.?"
_DATE: Final = (rf"(?:\d{{1,2}}\s*(?:de\s+)?{_MONTH}(?:\s+(?:del?\s+)?20\d\d)?|{_MONTH}\s+\d{{1,2}}(?:,?\s+20\d\d)?"
                r"|\d{1,2}(?:/\d{1,2}/|-\d{1,2}-|\.\d{1,2}\.)(?:20)?\d\d|\d\d/\d\d|20\d\d-\d\d-\d\d)"
                r"(?:\s*,?\s*(?:a\s+las\s+)?\d{1,2}[:.]\d{2}(?:\s*(?:h|horas|CET|UTC|GMT|BST))?)?")
"""A day as the extractor writes it, or its English: «23 dic 2026», «24 dic.», «26/12/2026 06:25 GMT», «2026-12-27», «December 23, 2026». Never a score
or a formation: «(2-1)», «(4-3-3)»."""
_OF_THE_PAGE: Final = (r"(?:publicad[oa]s?|actualizad[oa]s?|datos|noticia|fechad[oa]|(?:con\s+|a\s+)?fecha|published|updated)"
                       r"(?:\s+(?:del?|el|al|la|on))*\s+")
_PAGE_DATE: Final = re.compile(rf"\s*\((?P<page>{_OF_THE_PAGE})?{_DATE}\)", re.I)
_OF_A_MATCH: Final = re.compile(r"\b(?:partido|once|XI|alineaci[oó]n|jornada|derrota|victoria|empate|d[ií]a|[uú]ltim[oa]|anterior|contra|ante|frente|vs|match|day|"
                                r"against)\b", re.I)
LEAD_LENGTH: Final = 60
"""The letters before a day in brackets that stands beside who speaks: «Según el entrenador del Pattani (24 dic 2026), ...»."""
_PAGE_DATE_TAIL: Final = re.compile(
    r"(?:\s*[;,]\s*(?:y\s+)?|\s+y\s+|\s+)(?:(?:con\s+|la\s+)?fecha\s+de\s+publicaci[oó]n\s+(?:es\s+|:\s*)?(?:el\s+|del?\s+)?"
    rf"|(?:fue\s+)?(?:publicad[oa]|actualizad[oa])\s+(?:el\s+|a\s+)?){_DATE}(?:\s*,(?=\s+[a-z]))?", re.I)
"""«...; la fecha de publicación es 2026-12-27», «El informe, publicado el 26/12/2026, incluye a...»: with its two commas."""
_NO_PAGE_DATE: Final = re.compile(
    r"\s*(?:[;,]\s*|\()(?:pero\s+|aunque\s+|y\s+)?"
    r"(?:no\s+(?:consta|tiene|contiene|hay|aparece|figura|indica|incluye|trae)\s+(?:una\s+|la\s+|su\s+)?|sin\s+)"
    r"fecha\s+(?:exacta\s+|precisa\s+|clara\s+)?(?:de\s+)?(?:publicaci[oó]n|actualizaci[oó]n)\b[^;.()]*\)?"
    r"|\s*[;,]\s*(?:pero\s+|aunque\s+|y\s+)?la\s+fecha\s+(?:de\s+(?:la|el|su)\s+\w+\s+)?no\s+(?:est[aá]|queda|se)\s+"
    r"(?:precisad|indicad|aclarad|precisa|indica|aclara)\w*\b[^;]*", re.I)
"""«...; no tiene fecha de publicación precisa en el texto». A date somebody comes back on is a fact and stays («sin fecha de regreso»)."""
_AS_WRITTEN: Final = re.compile(r"\s*\(escrit[oa]s?\s+(?:como\s+)?['\"\u2018\u201c\u00ab][^()]*\)", re.I)
"""«Jonathan Khemdee (escrito 'โจนาธาร เข็มดี') está ausente»."""
_ABBREVIATED: Final = re.compile(r"\s*[;,]\s*(?:pero\s+|aunque\s+)?(?:el|su)\s+(?:nombre|apellido)\s+(?:aparece|figura|est[aá]|viene)\s+(?:abreviado|escrito)[^;]*(?=$|;)", re.I)
"""«H. Pugh figura como lesionado; el nombre aparece abreviado en la fuente»."""
_TEXT_SAYS_TOO: Final = re.compile(rf"(?P<mark>;\s+)(?:pero\s+|y\s+)?(?:{_TEXT}|(?:el|la)\s+mism[oa]\s+(?:texto|fuente|art[ií]culo|nota|p[aá]gina|informe))\s+"
                                   r"(?:tambi[eé]n\s+)?(?:dice|indica|a[ñn]ade|se[ñn]ala|apunta)\s+que\s+", re.I)
"""«...; el mismo texto indica que podría volver a la convocatoria» -> «...; podría volver a la convocatoria»."""
_POSITION: Final = re.compile(r"\s*\((?:GK|GKP|DEF|MID|FWD|ATT|FW|MF|DF)\)")
"""«Nathan Tshikuna (MID)»: the column of a table."""
_STATES: Final = {"out": "baja", "unavailable": "baja", "injured": "lesionado", "doubtful": "duda", "questionable": "duda"}


def _state(group: str) -> str:
    return rf"['\"\u2018\u201c\u00ab]?(?P<{group}>{'|'.join(_STATES)})(?:\s*\(\s*\d{{1,3}}\s*%\s*\))?['\"\u2019\u201d\u00bb]?"


_TABLE_SAYS: Final = re.compile(rf"\b(?:aparece|figura|est[aá])\s+(?:marcad[oa]|listad[oa])\s+como\s+{_state('state')}|"
                                rf"\ben\s+la\s+categor[ií]a\s+(?:de\s+)?{_state('group')}", re.I)
_TABLE_REPEATS: Final = re.compile(r"\s*(?:,\s*)?(?:y\s+)?(?:(?:marcad|listad)[oa]\s+como|(?:con\s+(?:el\s+)?|(?<=y\s))estado(?:\s+de)?)\s+"
                                   rf"{_state('state')}", re.I)
_SAYS_HOW_HE_IS: Final = re.compile(r"\b(?:bajas?|dudas?|dudoso|lesionad[oa]|fuera|ausentes?|no\s+disponible|descartad[oa]|no\s+juega|no\s+jugar[aá])\b", re.I)
"""The word a table uses for somebody: «aparece marcado como 'Out (0%)'» is «figura como baja»; «es baja por lesión, con estado 'Out (0%)'» has said it,
and «figura con lesión de isquiotibial y estado Questionable (50%)» has not: «..., en duda»."""
_NO_DETAIL: Final = re.compile(
    r",?\s+(?:pero\s+|aunque\s+)?sin\s+(?:(?:m[aá]s\s+)?detalles?(?:\s+ni\s+fecha)?(?:\s+de\s+la\s+noticia)?|"
    r"tipo\s+de\s+lesi[oó]n(?:\s+(?:indicado|especificado))?|motivo\s+(?:indicado|especificado)|indicar\s+(?:su\s+disponibilidad(?:\s+exacta)?|el\s+motivo))"
    r"(?=\s*[.;]|\s*$)", re.I)
"""«..., sin más detalle», «..., aunque sin tipo de lesión indicado»: what the page leaves out."""
_EXPECTED: Final = re.compile(rf"\bque\s+(?P<who>{_NAME})\s+se\s+espera\s+que\s+", re.I)
"""«The Mirror indica que Meslier se espera que se quede fuera» -> «... indica que se espera que Meslier se quede fuera»."""
_TEXT_LISTS: Final = re.compile(
    rf"^{_TEXT}(?:\s+de\s+la\s+(?:fuente|p[aá]gina))?\s+(?:lista|marca|da|sit[uú]a|incluye|coloca|se[ñn]ala)\s+a\s+"
    rf"(?P<who>{_NAME})(?P<note>\s*\([^()]{{1,60}}\))?\s+(?P<rest>(?:como|entre|en|con)\s+.+)$", re.I)
_AND_SAYS: Final = re.compile(r"\s+[ye]\s+(?:dice|indica|a[ñn]ade|se[ñn]ala|apunta|menciona)\s+que\s+", re.I)


def _page_date(m: re.Match[str]) -> str:
    """A day in brackets goes when the bracket says it is the page's, or when it stands beside who speaks, at the head of its sentence - not beside a
    match: «no está disponible el día de Navidad (26 de diciembre)», «el once del último partido (20/12/2026)»."""
    lead = re.split(r"[.;:]\s", m.string[:m.start()])[-1]
    return "" if m.group("page") or (len(lead) <= LEAD_LENGTH and _OF_A_MATCH.search(lead) is None) else m.group(0)


def _in_a_word(m: re.Match[str]) -> str:
    state = _STATES[m.group("state").lower()]
    return ", en duda" if state == "duda" else f", {state}" if state == "lesionado" else ", de baja"


def undated(text: str | None) -> str | None:
    """The sentence of a web fact without what it tells of its page and not of the fact (IA-601): the day the page came out - its card says it -, that it
    has none, how it writes a name in another alphabet, the word its table uses for somebody who is out; and with the player, not «el texto», as who the
    sentence is about («El texto lista a Darius Lipsiuc como lesionado»). What is left must still say something: otherwise it comes back as it was. Pure."""
    if not text:
        return text
    out = _PAGE_DATE.sub(_page_date, text)
    for page in (_NO_PAGE_DATE, _PAGE_DATE_TAIL, _AS_WRITTEN, _POSITION, _ABBREVIATED):
        out = page.sub("", out)
    out = _TEXT_SAYS_TOO.sub(lambda m: m.group("mark"), out)
    out = _TABLE_SAYS.sub(lambda m: ("figura como " if m.group("state") else "como ") + _STATES[(m.group("state") or m.group("group")).lower()], out)
    out = _NO_DETAIL.sub("", _TABLE_REPEATS.sub("" if _SAYS_HOW_HE_IS.search(_TABLE_REPEATS.sub("", out)) else _in_a_word, out))
    out = _EXPECTED.sub(lambda m: f"que se espera que {m.group('who')} ", out)
    lists = _TEXT_LISTS.match(out)
    if lists:
        out = f"{lists.group('who')}{lists.group('note') or ''} figura {_AND_SAYS.sub(' y ', lists.group('rest'))}"
    return text if out == text else _finish(_capital(out)) or text


_SMALL: Final = frozenset(
    "ante antes aun aunque cada como con contra cual cuando del desde donde dos ella ellos entre era eran esa ese eso esta estan estar estara este esto "  # noqa: SIM905
    "estos fue fueron han hasta hay las les los mas mientras muy nada otra otro otros para pero por porque puede pueden que quien ser sera sin sobre solo "
    "son sus tambien tan tiene tienen toda todo todos tras una unas uno unos dijo dice explico afirmo aseguro senalo comento declaro indico reconoco "
    "reconocio anadio admitio confirmo destaco conto considera segun partido partidos equipo club jugador jugadores entrenador tecnico".split())
"""The words two sentences share without telling the same."""
_NAMED: Final = re.compile(r"(?<![\w'\u2019-])[A-Z\u00c0-\u00de\u0160\u017d][\w'\u2019-]+")
SAME_SHARE: Final = 0.6
"""Read by hand over the 366 pairs of news of one side in the matches of 25 to 30 Dec 2026: from here up they told the same thing."""


def _plain(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)).lower()


def names_in(text: str) -> set[str]:
    """The names a sentence says, by word and without accents: its capitalised words but the one that opens it. Pure."""
    return {_plain(n) for n in _NAMED.findall(text[1:])}


def says_the_same(a: str, b: str) -> bool:
    """Whether two sentences tell one thing in other words (pure; IA-601): six in ten of the words that say something, of the shorter, are in the longer,
    and one of the two names nobody the other does not («saldrá cedido» of two different men is not one thing)."""
    x, y = ({w[:6] for w in re.findall(r"[a-z0-9]{3,}", _plain(t)) if w not in _SMALL} for t in (a, b))
    if min(len(x), len(y)) < 4 or len(x & y) < SAME_SHARE * min(len(x), len(y)):
        return False
    whole = [{_plain(n) for n in _NAMED.findall(t)} for t in (a, b)]
    return names_in(a) <= whole[1] or names_in(b) <= whole[0]


_POINTS: Final = re.compile(r"^(?P<who>[^,;]{2,40}?)\s+(?:lo|la)\s+(?P<does>marca|lista|da|se[ñn]ala|incluye|sit[uú]a|coloca|considera|pone|tiene|cita|menciona|deja|ve)\s+(?P<rest>(?:como|en|entre|por)\s+.+)$",
                            re.I)


def naming(text: str | None, player: str | None) -> str | None:
    """The sentence with the player's name when it only points at him - «WhoScored lo marca como duda.» -> «WhoScored marca a Craig Halkett como
    duda.» - and as it is otherwise. Pure."""
    who = " ".join((player or "").split())
    if not text or not who or "," in who or len(who) > 40:
        return text
    m = _POINTS.match(text)
    return f"{m.group('who')} {m.group('does')} a {who} {m.group('rest')}" if m else text


_PARTS: Final[dict[str, str]] = {
    "hamstring": "isquiotibiales", "calf": "pantorrilla", "knee": "rodilla", "thigh": "muslo", "ankle": "tobillo", "groin": "ingle", "shoulder": "hombro",
    "back": "espalda", "foot": "pie", "hip": "cadera", "head": "cabeza", "illness": "enfermedad", "ill": "enfermedad", "concussion": "conmoción", "acl": "ligamento cruzado",
    "achilles": "tendón de Aquiles", "muscle": "lesión muscular", "knock": "golpe", "wrist": "muñeca", "hand": "mano", "rib": "costilla", "ribs": "costillas",
    "quad": "cuádriceps", "leg": "pierna", "arm": "brazo", "shin": "espinilla", "toe": "dedo del pie", "elbow": "codo", "neck": "cuello", "suspended": "suspendido", "suspension": "sanción"}
"""What an outlet in English writes in brackets after a name, in Spanish."""
_BRACKET: Final = re.compile(rf"\s*\((?:{'|'.join([*_PARTS, 'match fitness', 'fitness', 'injured', 'out', 'doubtful', 'absentees'])})(?:\s+injury)?\)", re.I)
_WORDS: Final[tuple[tuple[re.Pattern[str], str], ...]] = tuple((re.compile(p), s) for p, s in (
    (r"\b(?:[Dd]el|[Dd]e la) preview\b", "de la previa"), (r"\b(?:[Aa]l|[Aa] la) preview\b", "a la previa"), (r"\b(?:El|La) preview\b", "La previa"),
    (r"\b(?:el|la) preview\b", "la previa"), (r"\bUna? preview\b", "Una previa"), (r"\buna? preview\b", "una previa"), (r"\bpreview\b", "previa"),
    (r"\b[Dd]e la XI\b", "del once"), (r"\bla XI\b", "el once"), (r"\bLa XI\b", "El once"), (r"\buna XI\b", "un once"),
    (r"(?<=[a-záéíóúñ] )(?:XI|11) (?=probable|titular|previst|esperad|predich|posible|conocid|inicial)", "once "), (r"\b((?:[Uu]n|[Ee]l|[Ss]u|[Úú]ltimo|mejor|del|al|posible)) XI\b", r"\1 once"),
    (r"\b(previa [^.;,]{3,60}?) publicado\b", r"\1 publicada"), (r"\bliveticker\b", "minuto a minuto"), (r"\b(el|su) squad\b", r"\1 grupo"), (r"\bline-?up\b", "alineación"),
    (r"\bdiffidat[oi]\b", "a una amarilla de la suspensión"), (r"\bestá forfait\b", "es baja"), (r"\bestá baja(?=\s+(?:por|para|desde|hasta|con)\b|\s*[.,;]|$)", "es baja"),
    (r"\btienen? una duda para (?=el |este |la )", "es duda para "), (r"\bun forfait\b", "una baja"), (r"\bforfait\b", "baja"),
    (r"['«\"]?\b(?:Einsatz )?fraglich\b['»\"]?", "duda")))


def plainly(text: str | None) -> str | None:
    """The sentence with the words an extractor leaves in English said in Spanish; one in brackets goes when the sentence has said it already. Pure."""
    if not text:
        return text

    def part(m: re.Match[str]) -> str:
        said = _PARTS.get(m.group(0).strip(" ()").lower().removesuffix(" injury"))
        if said is None or said.lower()[:6] in text[:m.start()].lower():
            return ""
        return f" ({said})"
    out = _BRACKET.sub(part, text)
    for word, ours in _WORDS:
        out = word.sub(ours, out)
    return one_language.in_spanish(out)  # IA-640: and the ones an outlet writes in any other language


_OUTLET: Final = re.compile(rf"^(?:seg[uú]n\s+(?P<by>[^,;()]{{2,40}}?){_NOTE}\s*,\s+|(?P<who>[^,;()]{{2,40}}?){_NOTE}\s+{_SAYS}\s+que\s+)(?=\S)", re.I)


def _letters(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower().removeprefix("www.").removeprefix("the "))


def unsourced(text: str | None, outlets: Iterable[str]) -> str | None:
    """The sentence without the name of the outlet that opens it, when it is one of ``outlets`` (as the web names them: «sportsmole.co.uk»). Pure."""
    m = _OUTLET.match(text or "")
    if not text or m is None:
        return text
    name = _letters(m.group("by") or m.group("who"))
    if len(name) < 2 or not any(_letters(o).startswith(name) for o in outlets):
        return text
    rest = text[m.end():]
    return _capital(rest) if len(_WORD.findall(rest)) >= MIN_WORDS else text


_ENDS_WITH_OUTLET: Final[tuple[re.Pattern[str], re.Pattern[str]]] = (
    re.compile(r"(?:\s*,)?\s+seg[uú]n\s+(?:(?:la|el|una|un)\s+(?:noticia|nota|art[ií]culo|informe|parte|p[aá]gina|web|sitio|medio|lista|alineaci[oó]n publicada)\s+(?:de|del|por|en)\s+|el\s+medio\s+)?"
               r"(?P<by>[^,;()]{3,40}?)\s*(?P<stop>\.?)$", re.I),
    re.compile(r"(?:\s*,)?\s+(?:according to|per)\s+(?P<by>[^,;()]{3,40}?)\s*(?P<stop>\.?)$", re.I))


def without_teller(text: str, outlet: str | None, *, english: bool = False) -> str:
    """IA-643: a sentence that is told with its outlet beside it, without naming that outlet once more: «seguirá de baja, según la noticia de BBC Sport (confirmada, BBC Sport)».
    One that names somebody else - another outlet, the coach - keeps him. Pure."""
    if not outlet:
        return text
    out = text if english else unsourced(text, [outlet]) or text
    m = _ENDS_WITH_OUTLET[1 if english else 0].search(out)
    if m is None:
        return out
    name = _letters(m.group("by"))
    if len(name) < 3 or not _letters(outlet).startswith(name) or len(_WORD.findall(out[:m.start()])) < 3:
        return out
    return f"{out[:m.start()]}{m.group('stop')}"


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


__all__ = ["MIN_WORDS", "OTHER", "OTHERS", "RESULT", "SOURCE", "SOURCE_EN", "a_man_says", "as_somebody_tells", "names_result", "naming", "nobody_misses", "only_spoke", "plainly", "tells_nothing", "tidy", "tidy_en", "unsourced",
           "whole_squad", "without_teller"]
