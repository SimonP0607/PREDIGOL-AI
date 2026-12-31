"""What a coach's statement says of who plays, so that the official squad answers only what it answers (IA-657).

WHY. Since 30 Dec 2026 (IA-655) a statement about who plays left the news of its match once the official squads were in: «es imposible saber si van Dijk estará disponible»,
with the line-up on the next tab. The rule asked for ONE WORD of who plays, and took with it what the squad does not answer. Of the 392 statements of the 105 matches of
27 to 30 Dec 2026 whose squads were in, it left out 186, and among them: «Pochettino afirma que Marcus Rashford puede ser decisivo para salvar al Manchester United del
descenso, y descarta que el jugador deje el club en enero», «la polémica por la sanción a Balogun perjudicó a Estados Unidos en el Mundial 2026», «Samu aparece con frecuencia
en los titulares», and that Marco Palestra will be out for several weeks, which is as true with the squad as without it. And it let through «no sabe con certeza su
situación para el partido contra el Villa», of two men the squad had already left out.

WHAT. Four answers, in this order:

* ``out``      somebody is out, told as certain: «estará fuera varias semanas», «no jugará». It stays, unless the squad has the man in it.
* ``pending``  it was still to be seen: a doubt, a test, a last-minute decision, what he hopes. The squad has answered it.
* ``back``     somebody can play again, told as certain. It stays when the squad has him, and only then.
* None         it is not about who plays today, whatever words it uses.

Who the man is, ``fbi.ai.absence_word.answered`` knows: here there are only words. Written over the Spanish of our own reader of the news (``fbi.ai.news_reader``), which is who
writes them. Pure."""

from __future__ import annotations

import re
from typing import Final, Literal

Said = Literal["out", "pending", "back"]

_OUT: Final = re.compile(
    r"\b(?:estar[aá]n? (?:\w+ ){0,3}(?:fuera|ausentes?|de baja)|fuera (?:durante|unas|varias|varios|hasta|al menos|otros|de los terrenos|del partido|un tiempo|de la nómina)|"
    r"se perder[aá]n?|pierde a|no (?:est[aá]n?|estar[aá]n?) (?:\w+ ){0,2}disponibles?|no estar[aá]n? en condiciones|"
    r"no (?:jugar[aá]n?|volver[aá]n?|contar[aá]n?|llegar[aá]n?)|indisponibles?|no ser[aá]n? arriesgados?|(?:ha sido|se ha sometido a|se someter[aá] a|necesitar[aá]) (?:otra |una )?opera\w+|"
    r"no ha podido entrenar|le tendr[aá] fuera|no podr[aá]n? (?:jugar|contar con|estar)|(?:todav[ií]a|a[uú]n) no (?:se han? reincorporado|est[aá]n? (?:con el grupo|recuperad))|"
    r"no esper(?:a|an) que (?:\w+\W+){0,12}?(?:regres|vuelv|est[eé]))", re.I)
_PENDING: Final = re.compile(
    r"\b(?:imposible (?:saber|asegurar|prever|decir)|dif[ií]cil (?:saber|prever|decidir)|no (?:se |lo )?sab(?:e|en|[ií]a) (?:con certeza|si|qui[eé]n|con qui[eé]n)|no tiene ni idea|"
    r"no puede anunciar|sin estar claro|no est[aá] clar[oa]|inciert[oa]|en el aire|(?:es|son|como|en|una?) dudas?|dudas?,|no descart\w*|"
    r"podr[ií]an? (?:no )?(?:estar|jugar|volver|entrenar|ser (?:titular|convocad|el titular)|formar|recuperar|perderse|rotar|descansar|partir|empezar|regresar|entrar|llegar|dejarlo)|"
    r"pueda (?:perderse|estar|jugar|recuperarse)|si ve que|quiz[aá]s? (?!febrero)|tal vez|probablemente|deber[ií]an? (?:estar|volver|jugar|mantener|empezar|recuperar)|"
    r"esper\w+ (?:que|tener|recuperar|contar|volver|poder|realizar)|con la esperanza de|confiado en que|confi[oó] en (?:que|tener|recuperar)|"
    r"evalu(?:ar[aá]?n?|ando|ad[oa]s?|arl[oa]s?)|valorar[aá]n?|valorando su once|decidir[aá]?n?|decisi[oó]n final|la decisi[oó]n sobre|con una decisi[oó]n|[uú]ltima hora|"
    r"pr[oó]xim[oa]s (?:\d+ )?(?:horas|d[ií]as)|se ver[aá]|ver[aá]n? (?:c[oó]mo|si)|ver c[oó]mo|sabr[aá]n? m[aá]s|no hab[ií]a novedades|comprobar\w*|a la espera|hay que esperar|"
    r"habr[aá] que esperar|hab[ií]a que esperar|deben? esperar|deber[aá]n? esperar|esperan el|revisar su estado|cerca de (?:estar|volver|formar|ser)|list[oa] para (?:debutar|empezar|jugar)|"
    r"estuviera list[oa]|estar[aá]n? list[oa]s? para|si (?:puede|podr[aá]|est[aá]|estar[aá]) (?:jugar|en condiciones|disponible)|puede jugar|rotar su once|mismo once|en el once|"
    r"preparad[oa] para su primera titularidad|anunci[oó] la (?:lista|convocatoria))", re.I)
_BACK: Final = re.compile(
    r"\b(?:disponibles?|recuperad[oa]s?|apt[oa]s?|vuelve a (?:convocar|entrenar|la convocatoria|los entrenamientos)|ha vuelto a|volver[aá] a (?:la convocatoria|estar)|"
    r"regresa (?:a|al|ya)|el regreso de|de vuelta|reincorpor\w*|recupera a)\b", re.I)
_OF_PLAYERS: Final = re.compile(
    r"\b(?:(?:in)?disponib\w*|bajas?|dudas?|lesi[oó]n\w*|lesionad\w*|ausen\w*|convoca\w*|alineaci\w*|titular\w*|suplen\w*|banquillo|enferm\w*|gripe|fiebre|virus|recuper\w*|reaparec\w*|"
    r"reincorpor\w*|sanci[oó]n|sancionad\w*|suspen\w*|descart\w*|molesti\w*|evaluad\w*|cont(?:ar|ar[aá]|amos) con|cuenta con|(?:poder|podr[aá]n?|podr[ií]an?) jugar|no jugar\w*|"
    r"entrenamientos?|entren(?:a|an|ó|aron|ado|ados|ar)|forma f[ií]sica|problemas? f[ií]sicos?|en condiciones|pruebas? (?:de aptitud )?f[ií]sicas?|dolor(?:es)?|gravedad|"
    r"(?:en|sobre) el once|(?:su|mismo) once|cambia de (?:portero|arquero)|fuera|opera(?:ci[oó]n|d[oa])|regres\w*|volver\w*|vuelv\w*|vuelta|list[oa]s?|apt[oa]s?|su situaci[oó]n)\b", re.I)
"""Without one of these, a statement is not about who plays, however much it hopes: «espera un partido difícil»."""


def of(claim: str) -> Said | None:
    """What a statement says of who plays (see the module)."""
    if _OF_PLAYERS.search(claim) is None:
        return None
    if _OUT.search(claim):
        return "out"
    if _PENDING.search(claim):
        return "pending"
    return "back" if _BACK.search(claim) else None
